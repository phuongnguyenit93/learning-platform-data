# Theo dõi nguồn gốc artifact theo commit, pipeline và job

Một file build chỉ có tên như `application.tar.gz` chưa đủ để trả lời những câu hỏi quan trọng khi kiểm tra hoặc phát hành: file được tạo từ commit nào, pipeline nào đã chạy, job nào tạo ra nó và nội dung file có bị thay đổi sau khi build hay không. GitLab lưu metadata của job artifact và cung cấp các biến CI/CD để liên kết đầu ra với project, commit, pipeline và lần thực thi cụ thể. Ta có thể bổ sung một manifest nguồn gốc cùng checksum vào artifact để thông tin này đi theo file khi tải xuống hoặc chuyển sang môi trường khác.

Bài học thuộc chương **Artifact và báo cáo** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ xây dựng chuỗi truy vết từ mã nguồn tới artifact, sử dụng các biến predefined của GitLab, tạo manifest và SHA-256, truyền artifact giữa các job, tra cứu bằng job ID và lựa chọn thời hạn lưu phù hợp.

## 1. Nguồn gốc artifact gồm những thông tin nào?

Nguồn gốc (provenance) mô tả artifact được tạo ra từ đâu và qua bước xử lý nào. Với một pipeline GitLab, chuỗi truy vết cơ bản có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Project] --> B[Commit SHA]
    B --> C[Pipeline ID]
    C --> D[Build job ID]
    D --> E[Artifact archive]
    E --> F[Checksum và provenance manifest]
    E --> G[Test job]
    G --> H[Deploy job]
```

Mỗi mắt xích trả lời một câu hỏi:

- **Project:** artifact thuộc repository nào?
- **Commit:** mã nguồn chính xác nào được build?
- **Pipeline:** lần chạy CI/CD nào đã tạo đầu ra?
- **Job:** job nào thực hiện build và upload artifact?
- **Artifact:** file nào được lưu, dung lượng và thời hạn lưu ra sao?
- **Checksum:** nội dung file có khớp với bản đã ghi nhận hay không?
- **Các job tiếp theo:** test và deploy đã sử dụng đúng artifact từ job build nào?

Một commit có thể được build nhiều lần. Chẳng hạn, cùng commit `a1b2c3...` có thể chạy pipeline khi push, chạy lại thủ công hoặc chạy theo lịch. Vì vậy, chỉ lưu commit SHA chưa đủ để xác định một artifact cụ thể. Cần thêm pipeline ID và job ID.

## 2. Các biến GitLab dùng để truy vết

GitLab cung cấp predefined variables để job ghi nhận thông tin thực thi. Các biến dưới đây hữu ích cho manifest nguồn gốc:

| Biến | Ý nghĩa | Vai trò trong truy vết |
|---|---|---|
| `CI_PROJECT_ID` | ID duy nhất của project trên GitLab instance | Định danh project |
| `CI_PROJECT_PATH` | Đường dẫn namespace/project | Dễ đọc và nhận diện repository |
| `CI_PROJECT_URL` | URL của project | Liên kết về nơi chứa mã nguồn |
| `CI_COMMIT_SHA` | SHA đầy đủ của commit được build | Định danh chính xác source revision |
| `CI_COMMIT_SHORT_SHA` | Phần đầu rút gọn của commit SHA | Tên file hoặc nhãn hiển thị |
| `CI_COMMIT_REF_NAME` | Tên branch hoặc tag của pipeline | Ngữ cảnh ref tại thời điểm chạy |
| `CI_COMMIT_TAG` | Tên tag nếu pipeline được tạo từ tag | Nhận diện bản phát hành theo tag |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline, ví dụ push, schedule, web hoặc merge request | Giải thích vì sao pipeline được tạo |
| `CI_PIPELINE_ID` | ID pipeline duy nhất trên GitLab instance | Định danh một lần chạy |
| `CI_PIPELINE_IID` | Số thứ tự pipeline trong project | Số dễ đọc trong phạm vi project |
| `CI_PIPELINE_URL` | URL trang chi tiết pipeline | Mở toàn bộ luồng chạy |
| `CI_JOB_ID` | ID duy nhất của job | Định danh lần thực thi tạo artifact |
| `CI_JOB_NAME` | Tên job | Nhận diện công việc tạo artifact |
| `CI_JOB_URL` | URL trang chi tiết job | Mở log và metadata của producer |
| `CI_JOB_STARTED_AT` | Thời điểm job bắt đầu | Ghi nhận thời gian tạo |
| `CI_JOB_IMAGE` | Image chạy job, nếu job khai báo Docker image | Ghi nhận môi trường build |
| `CI_RUNNER_ID` | ID runner thực thi job | Ghi nhận builder |
| `CI_RUNNER_VERSION` | Phiên bản GitLab Runner | Hỗ trợ điều tra khác biệt môi trường |

Ba định danh không nên nhầm lẫn:

- `CI_COMMIT_SHA` xác định **source revision**.
- `CI_PIPELINE_ID` xác định **lần chạy pipeline**.
- `CI_JOB_ID` xác định **lần thực thi job cụ thể**.

`CI_PIPELINE_IID` chỉ duy nhất trong một project, còn `CI_PIPELINE_ID` duy nhất trên GitLab instance. Khi lưu hồ sơ hoặc tích hợp nhiều project, hãy ghi cả `CI_PROJECT_ID` và `CI_PIPELINE_ID`.

Tên branch hoặc tag có thể thay đổi theo thời gian; commit SHA là định danh ổn định hơn cho nội dung mã nguồn. Dùng SHA đầy đủ trong manifest. SHA rút gọn chỉ nên dùng để đặt tên archive hoặc hiển thị thuận tiện.

## 3. GitLab đã lưu metadata gì cho job artifact?

Khi job khai báo `artifacts:paths`, GitLab lưu archive artifact gắn với job đã upload. Trang chi tiết job hiển thị trạng thái, log, thông tin pipeline và khả năng tải artifact. Từ danh sách pipeline hoặc trang Artifacts của project, người có quyền có thể lần về job tạo ra archive.

Ví dụ tối thiểu:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 14 days
```

`artifacts:name` đặt tên archive tải xuống. Nó hỗ trợ CI/CD variables, nên có thể thêm pipeline ID và job ID để phân biệt các lần build cùng commit:

```yaml
artifacts:
  name: "app-$CI_COMMIT_SHORT_SHA-pipeline-$CI_PIPELINE_ID-job-$CI_JOB_ID"
  paths:
    - dist/
  expire_in: 30 days
```

Tên archive giúp người vận hành nhận diện nhanh, nhưng bản thân tên không phải bằng chứng về nguồn gốc. Manifest bên trong artifact và metadata job của GitLab mới tạo được liên kết rõ ràng giữa file và lần thực thi.

Một job có thể tạo nhiều loại artifact, ví dụ binary trong `artifacts:paths` và báo cáo JUnit trong `artifacts:reports`. Báo cáo có thể được GitLab hiển thị hoặc tổng hợp theo loại report. Nếu cần kiểm tra nguồn gốc của từng file, hãy ghi rõ job tạo báo cáo và pipeline tương ứng; không giả định tất cả report được đóng gói giống archive thông thường.

## 4. Tạo provenance manifest bên trong artifact

Manifest là file metadata đi kèm sản phẩm build, ví dụ `provenance.json`. Nó lưu các định danh project, commit, pipeline, job, builder và checksum. Khi artifact được tải xuống hoặc chuyển sang môi trường khác, manifest giúp người nhận biết file được tạo ra từ lần chạy nào.

Ví dụ cấu trúc:

```json
{
  "schema_version": 1,
  "project": {
    "id": "42",
    "path": "platform/payment-service",
    "url": "https://gitlab.example.com/platform/payment-service"
  },
  "source": {
    "commit_sha": "a1b2c3d4...",
    "ref_name": "main",
    "tag": null,
    "pipeline_source": "push"
  },
  "pipeline": {
    "id": "7812",
    "iid": "154",
    "url": "https://gitlab.example.com/platform/payment-service/-/pipelines/7812"
  },
  "producer": {
    "job_id": "9921",
    "job_name": "build_app",
    "job_url": "https://gitlab.example.com/platform/payment-service/-/jobs/9921",
    "image": "node:22-alpine",
    "runner_id": "7"
  },
  "artifact": {
    "file": "application.tar.gz",
    "sha256": "..."
  }
}
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Khi build thật, job phải lấy chúng từ predefined variables của chính lần chạy đó. Không tự gõ commit SHA hoặc pipeline ID vào file manifest, vì các giá trị cố định sẽ nhanh chóng sai khi pipeline chạy lại.

### Sinh manifest bằng Node.js

Nếu job đã dùng Node.js để build ứng dụng, có thể dùng module tích hợp sẵn `node:fs` và `node:crypto` để tạo JSON và tính SHA-256, không cần cài thêm thư viện:

```javascript
const fs = require('node:fs');
const crypto = require('node:crypto');

const artifactFile = 'application.tar.gz';
const sha256 = crypto
  .createHash('sha256')
  .update(fs.readFileSync(artifactFile))
  .digest('hex');

const env = (name) => process.env[name] || null;

const manifest = {
  schema_version: 1,
  project: {
    id: env('CI_PROJECT_ID'),
    path: env('CI_PROJECT_PATH'),
    url: env('CI_PROJECT_URL')
  },
  source: {
    commit_sha: env('CI_COMMIT_SHA'),
    short_sha: env('CI_COMMIT_SHORT_SHA'),
    ref_name: env('CI_COMMIT_REF_NAME'),
    tag: env('CI_COMMIT_TAG'),
    pipeline_source: env('CI_PIPELINE_SOURCE')
  },
  pipeline: {
    id: env('CI_PIPELINE_ID'),
    iid: env('CI_PIPELINE_IID'),
    url: env('CI_PIPELINE_URL')
  },
  producer: {
    job_id: env('CI_JOB_ID'),
    job_name: env('CI_JOB_NAME'),
    job_url: env('CI_JOB_URL'),
    started_at: env('CI_JOB_STARTED_AT'),
    image: env('CI_JOB_IMAGE'),
    runner_id: env('CI_RUNNER_ID'),
    runner_version: env('CI_RUNNER_VERSION')
  },
  artifact: {
    file: artifactFile,
    sha256
  }
};

fs.writeFileSync(
  'provenance.json',
  JSON.stringify(manifest, null, 2) + '\n'
);
```

Trong manifest, trường `tag` có thể là `null` khi pipeline không được tạo từ tag. Tương tự, một số thông tin builder có thể không có trong mọi executor. Giữ trường không khả dụng là `null` giúp cấu trúc JSON nhất quán và tránh tự suy đoán giá trị.

Checksum được tính trên chính file `application.tar.gz` sau khi đóng gói. Nếu file thay đổi dù chỉ một byte, SHA-256 tính lại sẽ khác. Manifest phải được tạo sau khi file artifact hoàn tất, để checksum phản ánh đúng nội dung sẽ upload.

## 5. Pipeline mẫu: build một lần, test và deploy cùng artifact

Ví dụ dưới đây tạo archive từ thư mục `dist/`, sinh manifest và checksum trong job build. Job test và deploy tải artifact từ đúng job `build_app` thông qua `needs:artifacts`.

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - tar -czf application.tar.gz dist/
    - node ci/write-provenance.js
    - sha256sum application.tar.gz > application.tar.gz.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA-pipeline-$CI_PIPELINE_ID-job-$CI_JOB_ID"
    paths:
      - application.tar.gz
      - application.tar.gz.sha256
      - provenance.json
    expire_in: 30 days

test_artifact:
  stage: test
  image: node:22-alpine
  needs:
    - job: build_app
      artifacts: true
  script:
    - node ci/verify-provenance.js
    - npm ci
    - npm test

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: build_app
      artifacts: true
    - job: test_artifact
      artifacts: false
  environment:
    name: staging
  script:
    - sha256sum -c application.tar.gz.sha256
    - ./ci/deploy.sh application.tar.gz provenance.json
```

Ví dụ cần có file `ci/write-provenance.js` theo mẫu ở phần trước và `ci/verify-provenance.js` ở phần tiếp theo. Trong job build, script Node.js tính SHA-256 của archive và ghi vào manifest; lệnh `sha256sum` tiếp theo tạo thêm file checksum riêng để công cụ bên ngoài kiểm tra thuận tiện. Hai giá trị phải được tính trên cùng file archive sau khi đóng gói.

Trong luồng này:

1. `build_app` tạo sản phẩm và ghi lại commit, pipeline, job cùng checksum.
2. GitLab upload archive và manifest như artifact của `build_app`.
3. `test_artifact` khai báo `needs` tới đúng job build và tải artifact đó.
4. `deploy_staging` tải cùng artifact từ `build_app`, đồng thời chờ `test_artifact` thành công.
5. Job deploy sử dụng file đã build; nó không build lại từ source.

Khi một job khai báo `needs`, hãy chỉ rõ job nguồn và `artifacts: true` nếu cần tải đầu ra. Job có `needs` không tự động tải mọi artifact từ tất cả stage trước. Với `artifacts: false`, job được dùng làm điều kiện phụ thuộc nhưng artifact của job đó không được tải.

Đây là cách giữ tính nhất quán giữa bản đã test và bản được deploy. Nếu deploy job chạy lại `npm run build`, đầu ra có thể khác do dependency, biến môi trường hoặc image đã thay đổi. Khi cần phát hành đúng bản đã được kiểm thử, hãy promote cùng artifact qua các môi trường.

## 6. Kiểm tra manifest và checksum ở job tiếp theo

Job downstream cần kiểm tra rằng artifact thực sự đến từ commit và pipeline mà nó đang xử lý. Có thể dùng script Node.js để xác minh:

```javascript
const fs = require('node:fs');
const crypto = require('node:crypto');

const manifest = JSON.parse(
  fs.readFileSync('provenance.json', 'utf8')
);

const fail = (message) => {
  console.error(message);
  process.exit(1);
};

if (manifest.source.commit_sha !== process.env.CI_COMMIT_SHA) {
  fail('Artifact được tạo từ commit khác pipeline hiện tại');
}

if (manifest.pipeline.id !== process.env.CI_PIPELINE_ID) {
  fail('Artifact thuộc pipeline khác');
}

const actualSha256 = crypto
  .createHash('sha256')
  .update(fs.readFileSync(manifest.artifact.file))
  .digest('hex');

if (actualSha256 !== manifest.artifact.sha256) {
  fail('Checksum artifact không khớp provenance manifest');
}

console.log('Commit, pipeline và checksum của artifact đã được xác minh');
```

Đặt mã này trong file `ci/verify-provenance.js` và gọi từ job test hoặc deploy. Nếu project có chủ đích kiểm thử artifact được tạo từ một pipeline upstream khác, không so sánh với `CI_PIPELINE_ID` của downstream một cách máy móc. Thay vào đó, hãy so sánh với pipeline/job ID upstream được truyền qua metadata hoặc trigger variables theo một hợp đồng rõ ràng.

Checksum xác nhận nội dung file có khớp với giá trị trong manifest. Nó không tự chứng minh manifest đáng tin cậy: nếu một người có thể thay cả file lẫn manifest, họ có thể tạo lại checksum tương ứng. Với yêu cầu bảo đảm nguồn gốc ở mức chuỗi cung ứng phần mềm, hãy bổ sung chữ ký hoặc provenance attestation được tạo và xác minh bằng một danh tính tin cậy. Manifest không chữ ký là dữ liệu truy vết hữu ích, không phải bằng chứng chống giả mạo.

## 7. Tra cứu artifact đúng lần chạy

GitLab hỗ trợ tải artifact qua giao diện và Job Artifacts API. Có hai kiểu truy vấn cần phân biệt:

- **Theo job ID:** tải artifact từ một lần thực thi cụ thể.
- **Theo branch/tag và tên job:** tải artifact từ pipeline thành công mới nhất phù hợp với ref đó.

Nếu cần điều tra hoặc tái hiện một lần phát hành cụ thể, hãy ưu tiên job ID đã ghi trong manifest. API tải archive theo job ID có dạng:

```text
GET /projects/:id/jobs/:job_id/artifacts
```

Có thể tải một file bên trong archive bằng endpoint:

```text
GET /projects/:id/jobs/:job_id/artifacts/*artifact_path
```

Ngược lại, endpoint theo ref:

```text
GET /projects/:id/jobs/artifacts/:ref_name/download?job=build_app
```

trả về artifact của job trong pipeline thành công mới nhất trên branch hoặc tag đó. Khi branch có một pipeline thành công mới hơn, cùng URL có thể trả về artifact khác. Vì vậy, URL theo ref thuận tiện cho nhu cầu “lấy bản mới nhất”, nhưng không phải định danh ổn định cho một bản build lịch sử.

Khi lưu hồ sơ phát hành, hãy ghi ít nhất project ID, pipeline ID, job ID, commit SHA và checksum. Những giá trị này giúp tìm đúng job producer và kiểm tra lại nội dung artifact, kể cả khi branch đã tiến thêm nhiều commit.

## 8. Phân biệt artifact, cache và package registry

Không nên dùng cache làm nơi lưu sản phẩm phát hành. Mỗi cơ chế phục vụ một mục tiêu:

| Cơ chế | Mục đích | Khả năng truy vết |
|---|---|---|
| Job artifacts | Lưu đầu ra của một job, chuyển giữa các job và giữ trong thời hạn cấu hình | Gắn với project, pipeline và job cụ thể |
| Cache | Tái sử dụng dependency hoặc dữ liệu trung gian để tăng tốc job | Có thể được thay thế hoặc làm mới; không phải bản ghi nguồn gốc đáng tin cậy |
| Package Registry | Lưu package có phiên bản để chia sẻ hoặc phát hành qua nhiều pipeline | Có thể dùng phiên bản bất biến và quản lý vòng đời phát hành |
| Container Registry | Lưu image container để triển khai | Dùng tag để tìm kiếm; digest để định danh nội dung image |

Ví dụ:

- `node_modules/` hoặc cache npm phù hợp với `cache`.
- `application.tar.gz` của một pipeline cụ thể phù hợp với job artifact.
- Package phiên bản `2.4.1` được nhiều project tải về phù hợp với Package Registry.
- Container image được triển khai theo digest phù hợp để xác định chính xác nội dung image.

Artifact job có thể hết hạn theo `expire_in`. Nếu cần giữ sản phẩm lâu dài, cung cấp cho project khác hoặc promote qua nhiều release channel, hãy xuất bản package hoặc image có phiên bản vào registry phù hợp và lưu manifest/checksum cùng metadata phát hành.

## 9. Thời hạn lưu, quyền tải và dữ liệu cần bảo vệ

`artifacts:expire_in` quy định khoảng thời gian GitLab giữ artifact trước khi hết hạn và được xóa theo cơ chế dọn dẹp. Nếu không khai báo, GitLab dùng cấu hình thời hạn mặc định của instance. Một số project còn bật cơ chế giữ artifact của pipeline mới nhất trên từng ref; vì vậy, không nên giả định mọi artifact sẽ bị xóa đúng cùng một thời điểm chỉ dựa trên `expire_in`.

Hãy chọn thời hạn theo mục đích:

- Artifact trung gian của test có thể giữ ngắn.
- Artifact cần cho các job downstream phải tồn tại đủ lâu để các job đó tải.
- Artifact dùng làm bằng chứng cho release cần được lưu theo chính sách lưu trữ và kiểm toán của tổ chức.
- Package phát hành lâu dài nên được lưu trong registry với version rõ ràng.

Artifact có thể chứa source map, file cấu hình, log, binary hoặc dữ liệu khác. Chỉ đưa vào `artifacts:paths` những file cần chia sẻ hoặc lưu lại. Không đưa `.env`, private key, token, file cấu hình có password hoặc thư mục làm việc chứa secret vào archive.

Nếu cần giới hạn ai được tải artifact qua giao diện hoặc API, xem xét `artifacts:access` và quyền thành viên project. Việc giới hạn quyền tải artifact phải được thiết kế cùng với quyền truy cập job log, pipeline và registry; không xem tên archive hoặc URL khó đoán là biện pháp bảo vệ.

## 10. Những lỗi thường gặp khi truy vết artifact

- **Chỉ lưu tên branch.** Branch có thể trỏ tới commit khác sau lần push tiếp theo; hãy ghi full commit SHA.
- **Chỉ lưu commit SHA.** Một commit có thể được build nhiều lần; cần thêm pipeline ID và job ID.
- **Dùng SHA rút gọn làm định danh duy nhất.** Short SHA hữu ích để hiển thị, nhưng manifest nên lưu SHA đầy đủ.
- **Dùng URL theo branch để tải lại artifact lịch sử.** Endpoint theo ref trả artifact từ pipeline thành công mới nhất; hãy dùng job ID để tải đúng lần thực thi.
- **Build lại trong deploy job.** Artifact được deploy có thể khác artifact đã test; hãy tải và promote đúng file từ build job.
- **Không đưa manifest vào archive.** Khi tải file ra ngoài GitLab, người nhận mất thông tin liên kết tới producer.
- **Tính checksum trước khi đóng gói.** Checksum phải được tạo sau khi file cuối cùng hoàn tất.
- **Để artifact hết hạn trước khi job sau tải.** Đặt `expire_in` đủ dài cho thời gian chạy pipeline và quy trình review.
- **Nhầm checksum với chữ ký.** Hash phát hiện thay đổi so với giá trị đã ghi nhận, nhưng không xác thực ai đã tạo manifest.
- **Lưu secret trong artifact.** Artifact có thể được tải bởi người có quyền; chỉ lưu đầu ra cần thiết và kiểm soát quyền truy cập.

Khi gặp câu hỏi “artifact này từ đâu ra?”, hãy lần theo manifest tới project, commit, pipeline và job; sau đó kiểm tra checksum. Nếu thiếu một trong các định danh, xem metadata job trên GitLab để bổ sung và cải thiện manifest ở lần build sau.

## 11. Bài thực hành: truy vết artifact từ build đến deploy

Thực hiện trong project thử nghiệm hoặc nhánh riêng. Dùng artifact không chứa dữ liệu nhạy cảm.

**Bước 1 — Tạo artifact.**

Tạo job build sinh file `application.tar.gz` từ đầu ra của ứng dụng. Lưu archive trong `artifacts:paths` và đặt tên có commit short SHA, pipeline ID, job ID.

**Bước 2 — Tạo provenance manifest.**

Dùng Node.js hoặc ngôn ngữ có sẵn trong image để ghi project ID/path, full commit SHA, ref, pipeline source, pipeline ID/IID/URL, job ID/name/URL, builder image và runner ID vào `provenance.json`.

**Bước 3 — Tính checksum.**

Tính SHA-256 của archive sau khi đóng gói và ghi vào manifest. Có thể tạo thêm file `.sha256` để công cụ bên ngoài xác minh thuận tiện.

**Bước 4 — Upload artifact.**

Khai báo archive, manifest và checksum trong `artifacts:paths`. Đặt `expire_in` phù hợp với thời gian cần cho test và review.

**Bước 5 — Tải artifact trong job test.**

Dùng `needs` với `artifacts: true` để tải đúng artifact từ build job. Xác minh commit SHA, pipeline ID và checksum trước khi chạy kiểm thử.

**Bước 6 — Dùng cùng artifact trong deploy.**

Tạo job deploy chờ build và test. Chỉ tải artifact từ build job, xác minh manifest rồi triển khai archive đó. Không build lại từ source trong deploy job.

**Bước 7 — Tra cứu trong GitLab.**

Mở trang pipeline, job build và phần artifact. Đối chiếu job ID, pipeline ID, commit SHA, tên archive và checksum trong manifest. Thử tải archive bằng job ID; so sánh với endpoint theo branch/tag và quan sát sự khác nhau khi có pipeline thành công mới hơn.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao commit SHA không đủ để phân biệt hai artifact build từ cùng commit?
2. `CI_PIPELINE_ID` và `CI_PIPELINE_IID` khác nhau ở phạm vi duy nhất như thế nào?
3. Vì sao phải lưu `CI_JOB_ID` của job tạo artifact?
4. Manifest và checksum cung cấp hai loại thông tin gì?
5. Khi nào nên tải artifact theo job ID thay vì theo branch/tag?
6. Vì sao deploy nên sử dụng đúng artifact đã qua test?
7. Khi nào nên chuyển từ job artifact sang Package Registry hoặc Container Registry?

## 12. Nguyên tắc thiết kế provenance

Một hồ sơ nguồn gốc hữu ích cần được tạo tự động tại nơi sản phẩm được build. Hãy ghi full commit SHA, project ID, pipeline ID, job ID, ref, pipeline source, builder image và đường dẫn về job/pipeline. Gắn checksum của file cuối cùng để người nhận có thể kiểm tra tính toàn vẹn.

Truyền artifact qua `needs:artifacts` để test và deploy dùng đúng đầu ra của producer. Khi cần truy xuất lịch sử, dùng job ID thay cho URL “latest” theo branch. Đặt thời hạn lưu theo vòng đời kiểm thử và phát hành; đưa sản phẩm lâu dài vào registry có version.

Nếu cần bằng chứng nguồn gốc chống giả mạo, bổ sung chữ ký hoặc attestation được xác minh bằng danh tính tin cậy. Một file JSON và checksum tự tạo giúp truy vết tốt hơn, nhưng không thay thế cơ chế ký và xác minh trong quy trình supply chain security.

## 13. Kết luận

Theo dõi nguồn gốc artifact cần liên kết sản phẩm với project, commit, pipeline và job đã tạo ra nó. GitLab cung cấp predefined variables và metadata job để hình thành liên kết này; `artifacts:name` giúp đặt tên archive dễ nhận diện, còn provenance manifest và SHA-256 giúp thông tin nguồn gốc đi cùng file khi tải xuống.

Hãy build một lần, ghi manifest và checksum sau khi sản phẩm hoàn tất, truyền artifact chính xác tới job test và deploy, rồi tra cứu lịch sử bằng job ID. Khi artifact cần tồn tại lâu dài hoặc được chia sẻ như một bản phát hành, hãy lưu trong registry phù hợp và giữ metadata provenance cùng phiên bản đó.

## Tài liệu tham khảo

- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Job Artifacts API](https://docs.gitlab.com/api/job_artifacts/)

