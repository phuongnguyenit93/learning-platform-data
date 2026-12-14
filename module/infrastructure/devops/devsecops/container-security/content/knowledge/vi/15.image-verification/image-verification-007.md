# Đọc provenance để đối chiếu mã nguồn, builder và đầu vào

> **Chương:** Xác thực image  
> **Bài học:** Đọc provenance để đối chiếu mã nguồn, builder và đầu vào  
> **Bối cảnh:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ build và phân phối image, quét lỗ hổng, SBOM, ký/xác minh image, tới chính sách Kubernetes và giám sát runtime. Bài này đi sâu vào **đọc và đánh giá bằng chứng xuất xứ của image (build provenance)** để biết một image cụ thể được tạo từ mã nguồn nào, bởi builder nào, với các tham số và phụ thuộc nào.

## 1. Vấn đề: image đã ký có chắc là image từ nguồn được duyệt?

Giả sử pipeline phát hành image:

```text
registry.example.invalid/team/orders-api:v2.7.3
```

Người vận hành đã quét lỗ hổng và xác minh được một chữ ký. Nhưng vẫn có các câu hỏi quan trọng:

- Image đang pull thực sự có digest nào? Tag `v2.7.3` có bị đổi sang manifest khác không?
- Image có được build từ **commit đã qua review** trên nhánh release được bảo vệ, hay từ commit do người gửi pull request kiểm soát?
- Ai vận hành builder? Có phải runner tách biệt và được tổ chức cho phép, hay một máy tự khai báo tên “trusted-builder”?
- Dockerfile, build target, build arguments, base image, toolchain và nguồn phụ thuộc nào đã tham gia quá trình build?
- Bằng chứng mô tả quá trình build có được **ký/xác thực** và gắn chặt với chính digest triển khai không?

Một chữ ký cho biết ai đó đã xác nhận dữ liệu được ký bằng một danh tính/khóa theo chính sách. **Chữ ký hợp lệ không tự chứng minh mã nguồn sạch, builder đáng tin hay dependency đúng ý muốn.** Để kiểm tra nguồn gốc, cần thêm *provenance attestation* và chính sách đọc/đối chiếu nội dung của nó.

**Mục tiêu sau bài học**

1. Phân biệt image digest, signature, provenance, SBOM, vulnerability scan và chứng thực khác.
2. Đọc được một **in-toto Statement / SLSA Build Provenance** với các trường `subject`, `predicateType`, `buildDefinition`, `runDetails`.
3. Đối chiếu **source commit**, repository, branch/ref và workflow với release record độc lập.
4. Đối chiếu **builder identity**, `buildType`, tham số build và `resolvedDependencies`; hiểu giới hạn của từng trường.
5. Tách được bước **xác minh mật mã và danh tính signer** khỏi bước **kiểm tra policy nguồn/builder/đầu vào**.
6. Thực hành đọc JSON provenance giả lập, kiểm tra bất biến và các tình huống thất bại; sau đó áp dụng luồng xác minh online khi đã có image và attestation thật.
7. Phác thảo một cổng kiểm chứng trước khi promote image hoặc triển khai vào Kubernetes.

**Điều kiện thực hành:** hiểu Git commit/ref, OCI image, tag/digest, CI pipeline và CLI cơ bản. Lab offline cần Bash + `jq`; lab với registry thật cần image có provenance attestation, công cụ xác minh tương thích và quyền truy cập registry. Tất cả tên domain `example.invalid` và hash trong ví dụ JSON là dữ liệu **giả lập**, không phải một bản chứng thực ký hợp lệ.

## 2. Bốn loại bằng chứng không được đánh đồng

| Thành phần | Trả lời câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **OCI image digest** | Chính xác manifest/index nào đang được tham chiếu? | Ai tạo ra và quy trình build ra sao |
| **Image signature** | Chữ ký của nội dung/digest có hợp lệ với khóa hoặc danh tính được tin cậy? | Source commit hay các dependencies được dùng |
| **Build provenance attestation** | Builder khai báo image này được tạo như thế nào, từ nguồn và đầu vào nào? | Mã không chứa lỗ hổng, hoặc mọi khai báo đều đáng tin khi builder bị chiếm |
| **SBOM** | Các package/thành phần nào được mô tả là có trong artifact? | Quy trình build, người vận hành builder hay bảo đảm không có package bị bỏ sót |
| **Vulnerability/secret scan** | Công cụ quét phát hiện gì theo phiên bản dữ liệu/quy tắc của nó? | Nguồn gốc đáng tin và không có rủi ro chưa được phát hiện |

Một image có thể có provenance hợp lệ nhưng sử dụng base image lỗi thời; cũng có thể quét CVE “0 critical” nhưng thiếu provenance. Kiểm soát DevSecOps vững chắc cần **nhiều lớp**: digest và nguồn gốc, quyền builder, SBOM, quét, xác thực chữ ký và policy triển khai.

## 3. Chuỗi tin cậy: từ nguồn mã tới image được triển khai

```mermaid
flowchart TD
    A["Git repository + commit được phê duyệt"] --> B["Pipeline / Build definition"]
    E["Base image + toolchain + dependencies"] --> B
    B --> C["Builder được cho phép"]
    C --> D["Image manifest/index @sha256"]
    C --> F["SLSA provenance Statement"]
    F --> G["Ký / đóng gói attestation (DSSE, Sigstore...)"]
    G --> R["Registry / attestation store"]
    D --> R
    R --> V["Verifier: chữ ký + signer + subject"]
    A --> P["Policy kỳ vọng từ release record"]
    E --> P
    C --> P
    V --> H["Đọc predicate và đối chiếu policy"]
    P --> H
    H -->|"PASS"| K["Cho promote/deploy theo digest"]
    H -->|"FAIL / UNKNOWN"| Q["Chặn hoặc đưa vào hàng kiểm duyệt"]
```

**Quy tắc:** release record, nguồn policy hoặc allowlist builder **phải độc lập với chính JSON provenance đang được kiểm tra**. Nếu lấy `expected_commit` từ provenance rồi so provenance với giá trị đó, phép kiểm tra luôn tự khớp mà không chứng minh được điều gì.

Ba lớp của một lần quyết định:

1. **Integrity/identity:** xác thực chữ ký, chứng chỉ/khóa, nguồn tin cậy, danh tính người ký và sự ràng buộc với artifact.
2. **Content/semantics:** đọc trường trong SLSA provenance đúng phiên bản; kiểm tra kiểu dữ liệu, nguồn commit, builder, inputs và các giới hạn bao phủ.
3. **Authorization/policy:** quyết định builder, workflow, branch, dependency nào được phép tạo image cho một môi trường cụ thể.

Không được coi kết quả **parse JSON thành công** là kết quả **xác minh provenance thành công**.

## 4. Các lớp dữ liệu thường gặp: OCI, DSSE, in-toto, SLSA

Một attestation không nhất thiết nằm trong một file `provenance.json` thuần:

```text
OCI registry
  └── image index/manifest + digest (artifact subject)
      └── attestation lưu theo cơ chế của registry/tool
          └── chữ ký + bằng chứng danh tính / bundle (nếu có)
              └── DSSE envelope (có thể ở dạng base64 payload)
                  └── in-toto Statement
                      ├── _type
                      ├── subject (image digest)
                      ├── predicateType (SLSA provenance version)
                      └── predicate
                          ├── buildDefinition
                          └── runDetails
```

**OCI:** lưu và phân phối manifest, image index, blob và artifact liên quan. Một tag có thể được đổi; digest gắn với nội dung cụ thể. Khi hỏi “image nào được chứng thực”, so với **digest manifest/index** thực sự mà hệ thống deploy sử dụng.

**DSSE (Dead Simple Signing Envelope):** định dạng ký payload có kiểu (`payloadType`) và chữ ký. Phần `payload` thường được mã hóa base64. Giải mã nó để xem nội dung **không đồng nghĩa** đã kiểm tra chữ ký. Dùng verifier có tin cậy để kiểm tra envelope/bundle trước, sau đó mới đưa Statement đã xác minh cho policy engine.

**in-toto Statement:** định dạng đóng gói một hoặc nhiều đối tượng được chứng thực (`subject`) cùng loại nhận định (`predicateType`) và nội dung (`predicate`).

**SLSA Build Provenance:** một loại predicate mô tả nguồn gốc của đầu ra build. Trong bài này dùng SLSA provenance v1 với `predicateType: https://slsa.dev/provenance/v1`. Một số pipeline cũ dùng predicate v0.2 và tên trường khác; **không parse nhầm** hai phiên bản.

**Chú ý:** không phải mọi công cụ lưu attestation bằng cùng cơ chế registry hoặc trả cùng định dạng JSON ra stdout. Phải ghi nhận phiên bản của `cosign`, `gh` và schema thực tế trước khi viết bộ lọc tự động.

## 5. Hướng dẫn đọc các trường SLSA provenance v1

Cấu trúc chính:

```text
Statement
├─ _type                         https://in-toto.io/Statement/v1
├─ subject[]                      các artifact đầu ra, mỗi đối tượng có digest
├─ predicateType                  https://slsa.dev/provenance/v1
└─ predicate
   ├─ buildDefinition
   │  ├─ buildType                cách hiểu giao diện build
   │  ├─ externalParameters       đầu vào caller cung cấp (không tự tin cậy)
   │  ├─ internalParameters       tham số do nền tảng builder thiết lập
   │  └─ resolvedDependencies[]  đầu vào đã được phân giải, nếu builder ghi nhận
   └─ runDetails
      ├─ builder.id               danh tính/mode của nền tảng builder
      ├─ metadata                 invocationId, startedOn, finishedOn, ...
      └─ byproducts               đầu ra phụ hoặc bằng chứng bổ sung (nếu có)
```

| Trường | Diễn giải cần thực hiện | Sai lầm phổ biến |
| --- | --- | --- |
| `subject[].name` | Tên đối tượng đầu ra được mô tả | So tên mà bỏ qua digest; tag mutable có thể đổi |
| `subject[].digest` | Digest mà chứng thực tuyên bố gắn với image | Không phân biệt digest index và manifest theo platform |
| `predicateType` | Loại/phiên bản tuyên bố | Dùng parser v0.2 cho dữ liệu v1 |
| `buildDefinition.buildType` | Giao diện build và ý nghĩa các tham số | Coi chuỗi URL là bảo đảm bảo mật dù không có tài liệu builder |
| `externalParameters` | Repository/ref, target, Dockerfile path, build args... *theo build type* | Tin mọi giá trị do người chạy build nhập mà không so với policy |
| `internalParameters` | Các tham số nền tảng tự đặt nếu có | Xem là chắc chắn đúng dù builder không đáng tin |
| `resolvedDependencies[]` | Source đã phân giải tới commit, base image, toolchain, input khác *nếu biết* | Coi mảng trống là bằng chứng không có dependency |
| `runDetails.builder.id` | Danh tính/biến thể nền tảng chịu trách nhiệm build theo spec | Nhầm với UID Linux, tên runner tự đặt hoặc certificate signer |
| `runDetails.metadata` | Thời gian, ID invocation và metadata phiên chạy nếu có | Coi timestamp trong JSON tự chứng minh thời điểm |
| `runDetails.byproducts` | Output phụ như log/report nếu builder ghi nhận | Nhầm với SBOM hoặc artifact bắt buộc luôn có |

### 5.1. `builder.id` có nghĩa gì?

Theo SLSA, `builder.id` nhằm chỉ **nền tảng build đáng tin ở mức một mode/cấu hình cụ thể**, bao gồm phạm vi bảo đảm và tính đầy đủ/độ chính xác của provenance. Nền tảng có mode “developer tự chạy” và “release được cách ly” nên dùng builder ID phân biệt nếu ranh giới an toàn khác nhau.

Giá trị có dạng URI không tự động chứng minh nền tảng tồn tại hoặc được vận hành an toàn. Chỉ tin khi:

- Provenance đã được **ký/xác minh** bởi danh tính gắn với builder được phê duyệt.
- Có tài liệu về builder ID, chủ sở hữu, mức độ cô lập, cách thu thập dữ liệu và kiểm soát nguồn mã.
- Chính sách allowlist builder ID đã được review; không nhận builder ID tùy ý do pipeline script hoặc người gửi PR tự chèn.
- Cùng một builder ID không được chia sẻ cho cả chế độ yếu và mạnh nếu điều đó làm sai bảo đảm.

**Signer identity** xác minh bằng khóa/chứng chỉ và **builder.id** trong payload là hai tín hiệu cần **ràng buộc với nhau** bằng policy. Nếu attacker có thể tự ký một JSON chứa builder ID “trusted”, việc so chuỗi builder ID không có ý nghĩa.

### 5.2. `externalParameters` và `resolvedDependencies` khác gì?

Ví dụ caller yêu cầu checkout nhánh `main`:

```text
externalParameters.ref = refs/heads/main
```

Đây là **ý định/đầu vào**. Nhánh có thể dịch chuyển giữa các lần chạy. Một dependency được phân giải tới Git commit cụ thể cho biết **phiên bản nguồn được builder ghi nhận**, ví dụ:

```text
resolvedDependencies[].uri = git+https://github.com/acme/orders-api@refs/heads/main
resolvedDependencies[].digest.gitCommit = 1111111111111111111111111111111111111111
```

Người kiểm chứng phải so commit này với **commit đã được phê duyệt trong release record**, không chỉ kiểm tra `ref == main`. Đồng thời kiểm tra build type xác định cách diễn giải trường source. Không có chuẩn bắt buộc mọi nhà cung cấp phải dùng cùng khóa JSON trong `externalParameters`.

Một dependency có thể là base image, compiler, SDK, Git submodule, script, package hoặc cache. **Việc thiếu tên dependency trong provenance không chứng minh nó không được dùng**; độ bao phủ phụ thuộc builder và build type. Khi doanh nghiệp yêu cầu tất cả base image pin digest, cần có chính sách kiểm tra dữ liệu tương ứng, có thể kết hợp SBOM, Dockerfile và build metadata khác.

## 6. JSON mẫu: một SLSA provenance Statement để học cách đọc

Dưới đây là **Statement giả lập, chưa có chữ ký**. Các hash là giá trị đào tạo; domain `example.invalid` không phải dịch vụ có thật. Cấu trúc dùng để luyện đối chiếu *trường dữ liệu*, không dùng làm bằng chứng phát hành.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/orders-api",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://build.example.invalid/buildtypes/oci-image-v1",
      "externalParameters": {
        "sourceRepository": "https://github.com/acme/orders-api",
        "sourceRef": "refs/heads/main",
        "dockerfile": "container/Dockerfile",
        "targetPlatform": "linux/amd64",
        "publishTo": "registry.example.invalid/team/orders-api"
      },
      "internalParameters": {
        "workerPool": "isolated-release"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/acme/orders-api@refs/heads/main",
          "digest": {
            "gitCommit": "1111111111111111111111111111111111111111"
          }
        },
        {
          "uri": "pkg:docker/alpine@3.21?arch=amd64",
          "digest": {
            "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
          }
        },
        {
          "uri": "https://build.example.invalid/toolchains/buildkit",
          "digest": {
            "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://build.example.invalid/builders/isolated-release-v1"
      },
      "metadata": {
        "invocationId": "orders-release-build-0042",
        "startedOn": "2026-12-14T03:00:00Z",
        "finishedOn": "2026-12-14T03:04:30Z"
      }
    }
  }
}
```

**Đọc từng lớp:**

1. `subject[0].digest.sha256` nhận diện image đầu ra được tuyên bố. Khi kiểm chứng thật, so với **digest độc lập** lấy từ registry và release/deployment, không lấy digest kỳ vọng từ JSON này.
2. `externalParameters.sourceRepository` và `sourceRef` cho biết pipeline yêu cầu dùng repo và branch nào. Không tự chứng minh commit đúng.
3. Dependency Git ghi lại commit `1111111111111111111111111111111111111111`. Cần so commit này với bản release được phê duyệt và xác định nó chứa Dockerfile/CI config đã review.
4. `buildType` cho biết cách hiểu các external parameters; ở đây là URI **tự tạo để minh họa**, không phải chứng thực BuildKit chính thức.
5. `builder.id` nêu mode “isolated-release-v1”, cần so với allowlist và signer identity; **danh xưng không tự làm builder đáng tin**.
6. Base image dependency ghi một digest cố định. Cần biết đó là digest **manifest cho đúng platform** hay digest index đa kiến trúc trước khi so.
7. `metadata` có ID và thời điểm để truy vết log/CI audit; thời gian này chỉ đáng tin trong phạm vi bảo đảm của builder.

**Điều chưa thể khẳng định:** người ký là ai, chữ ký hợp lệ hay không, builder có thực sự cô lập, Git commit tồn tại, dependencies có đầy đủ, hoặc image có an toàn. JSON mẫu **không chứa DSSE envelope hoặc Sigstore bundle**.

## 7. Cách đối chiếu ba câu hỏi của bài học

### 7.1. Mã nguồn: “Build từ đúng commit nào?”

Lấy nguồn kỳ vọng từ release record hoặc hệ thống phê duyệt độc lập: repository, commit SHA đầy đủ, ref và workflow được phép. Sau đó:

1. Xác minh provenance ký hợp lệ và gắn đúng subject digest.
2. Xác định **cách build type mã hóa nguồn** (trong `externalParameters` và `resolvedDependencies`).
3. Tìm Git dependency với URI repo đúng và `digest.gitCommit` khớp với SHA được phê duyệt.
4. Kiểm tra ref/workflow theo policy: build release từ `refs/heads/main` hoặc tag đã bảo vệ, không phải PR không tin cậy.
5. Nếu có submodules, checkout script hoặc mã sinh tự động, đánh giá thêm các dependency/inputs mà builder đã dùng.
6. So khớp CI invocation ID với nhật ký build được lưu tách biệt; khi cần, kiểm tra source tree tại commit đó có Dockerfile và pipeline definition tương ứng.

**Không đủ:** chỉ nhìn `sourceRepository`; chỉ nhìn tên tag; hoặc chỉ so branch `main` mà không pin commit. Branch là một con trỏ có thể thay đổi.

### 7.2. Builder: “Ai tạo image và bảo đảm gì?”

Kiểm tra ít nhất:

- Signer key/certificate identity và OIDC issuer (nếu keyless) có phải danh tính của workflow/build service đã phê duyệt.
- `runDetails.builder.id` có trùng **builder ID được allowlist** và phản ánh đúng mode build an toàn.
- `buildDefinition.buildType` có định nghĩa được quản lý, mô tả ý nghĩa external parameters và những phần của nguồn đầu vào mà builder thu thập.
- Runner/service build có cô lập nguồn thiếu tin cậy khỏi release, không lộ registry push token, Docker host socket hoặc secrets.
- Invocation ID và thời gian có tương ứng một lần build thực tế trong CI logs/audit.
- Thông tin nào trong provenance do **builder control plane** tạo, thông tin nào pipeline script tự nhập và có thể bị thao túng.

**Không đủ:** chỉ thấy `builder.id` bắt đầu bằng URL quen thuộc. Nếu signer không đáng tin hoặc bị chiếm, nội dung tự khai vẫn có thể giả.

### 7.3. Đầu vào: “Dockerfile, base image, dependency có đúng không?”

Liệt kê input thực tế theo build type:

| Nhóm | Cần đối chiếu | Nguồn kỳ vọng độc lập |
| --- | --- | --- |
| Source | Repo URI, commit digest, checkout/config ref | Release record, protected branch, Git server |
| Dockerfile/config | Đường dẫn, nội dung tại commit; build context | Git tree ở commit đã duyệt |
| Build target | Platform, target stage, build args ảnh hưởng nội dung | Release config, build matrix |
| Base image | Digest sau resolve; OS/arch đúng | Approved base image catalog, lock/release metadata |
| Toolchain | Builder image, compiler, package manager, plugin versions | Builder documentation và allowlist |
| Dependencies | Đầu vào đã resolve, lockfile, package digests nếu được ghi nhận | Lockfile, SBOM, package policy |
| Secrets/network | Những quyền được phép cấp trong build | CI policy, secret broker và network logs |
| Cache | Builder có dùng cache ảnh hưởng đầu ra? | Builder guarantees và cache policy |

Ví dụ lệnh build chứa `--build-arg BASE_TAG=latest` mà không ghi kết quả resolve sang digest hoặc định nghĩa rõ dependency chưa đủ cho policy “base image phải pin digest”. Tương tự, việc SBOM liệt kê một package khác với `resolvedDependencies` cần điều tra **mức độ bao phủ của hai nguồn**, không tự mặc định một nguồn sai.

**Cảnh báo về bí mật:** SLSA provenance có thể chứa external parameters và URI. Không đặt token, mật khẩu hoặc giá trị secret vào tham số, URI hay attestation; xem provenance là dữ liệu có thể được chia sẻ cùng image.

## 8. Chữ ký, danh tính và nội dung: thứ tự kiểm chứng

Thứ tự tối thiểu cho một cổng phát hành:

```text
1. Resolve/pin image digest độc lập
          |
2. Lấy attestation dành cho digest đó
          |
3. Verify signature / bundle / trusted root / signing identity
          |
4. Kiểm tra subject khớp digest và đúng predicate type/version
          |
5. Parse SLSA v1 theo buildType
          |
6. Đối chiếu source commit + builder.id + inputs với policy độc lập
          |
7. Kiểm tra quy tắc scan/SBOM/signature khác và đánh giá exception
          |
8. PASS → promote/deploy theo digest; FAIL/UNKNOWN → block hoặc review
```

Khi dùng **keyless Sigstore**, thường cần xác minh certificate identity, OIDC issuer, chuỗi tin cậy/chứng cứ liên quan và thông tin transparency phù hợp với chế độ xác minh. Certificate subject cho biết danh tính ký attestation; không tự động tương đương một commit hay builder ID. Việc kiểm chứng offline cần bộ trust root và bundle tương ứng đã được quản trị, không thể tự suy bằng cách giải mã JSON.

Khi dùng **key-based signing**, phải biết khóa công khai được cấp qua kênh đáng tin và phạm vi khóa ký. Một khóa công khai lấy từ cùng repository có thể bị attacker sửa cùng với provenance **không phải trust anchor độc lập**.

**Quy tắc từ chối:** thiếu attestation, chữ ký sai, signer không nằm trong allowlist, subject khác digest, predicate không hỗ trợ, commit/builder lệch hoặc nguồn input quan trọng thiếu bằng chứng thì phải trả trạng thái rõ ràng. Không âm thầm chấp nhận vì “scan CVE vẫn pass”.

## 9. Lab A — Đọc provenance giả lập bằng `jq`

**Mục tiêu:** học cách trích xuất và so sánh các trường trong SLSA provenance v1. Đây là **lab đọc nội dung JSON**, không phải lab xác minh chữ ký mật mã. Chạy trên máy Linux/macOS hoặc Bash có `jq 1.6+`; không cần truy cập registry hay cloud credentials.

### Bước 1 — Tạo file mẫu

Sao chép **nguyên văn** JSON ở mục 6 vào file `provenance-sample.json` trên môi trường lab. Với bài học minh họa này, các chuỗi hash đã là dữ liệu giả lập 64/40 ký tự hexadecimal. Kiểm tra cú pháp:

```bash
jq empty provenance-sample.json
jq -r '._type, .predicateType' provenance-sample.json
```

**Kỳ vọng:** `jq empty` thoát với mã 0; hai dòng sau lần lượt là in-toto Statement v1 và SLSA provenance v1.

### Bước 2 — Tóm tắt chủ thể, mã nguồn, builder và đầu vào

```bash
jq '{
  subject: [.subject[] | {name, digest}],
  predicateType: .predicateType,
  buildType: .predicate.buildDefinition.buildType,
  externalParameters: .predicate.buildDefinition.externalParameters,
  sourceDependencies: [
    .predicate.buildDefinition.resolvedDependencies[]
    | select(.uri | startswith("git+"))
  ],
  otherDependencies: [
    .predicate.buildDefinition.resolvedDependencies[]
    | select(.uri | startswith("git+") | not)
  ],
  builderId: .predicate.runDetails.builder.id,
  invocationId: .predicate.runDetails.metadata.invocationId
}' provenance-sample.json
```

**Kỳ vọng:** một subject image digest, một Git dependency và hai dependency phụ (base image, toolchain), một builder ID và một invocation ID.

### Bước 3 — Lấy giá trị kỳ vọng từ release record

Trong lab này, các giá trị được đặt thủ công **chỉ để mô phỏng dữ liệu policy độc lập**. Trong production, chúng phải được cấp từ release manifest/approval record có bảo vệ, không tự động đọc từ provenance.

```bash
EXPECTED_IMAGE_SHA="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
EXPECTED_GIT_SHA="1111111111111111111111111111111111111111"
EXPECTED_SOURCE_URI="git+https://github.com/acme/orders-api@refs/heads/main"
EXPECTED_BUILDER="https://build.example.invalid/builders/isolated-release-v1"
EXPECTED_BUILD_TYPE="https://build.example.invalid/buildtypes/oci-image-v1"
```

Đặt các giá trị trên thành policy tối thiểu và kiểm tra:

```bash
jq -e \
  --arg image "$EXPECTED_IMAGE_SHA" \
  --arg commit "$EXPECTED_GIT_SHA" \
  --arg src "$EXPECTED_SOURCE_URI" \
  --arg builder "$EXPECTED_BUILDER" \
  --arg buildType "$EXPECTED_BUILD_TYPE" \
  '
  ._type == "https://in-toto.io/Statement/v1"
  and .predicateType == "https://slsa.dev/provenance/v1"
  and any(.subject[]; .digest.sha256 == $image)
  and .predicate.runDetails.builder.id == $builder
  and .predicate.buildDefinition.buildType == $buildType
  and .predicate.buildDefinition.externalParameters.sourceRef == "refs/heads/main"
  and any(.predicate.buildDefinition.resolvedDependencies[];
    .uri == $src and .digest.gitCommit == $commit)
  ' provenance-sample.json
```

**Kỳ vọng:** in `true` và exit code 0. Đây là kiểm tra *trường có khớp policy giả lập không*, chưa phải xác thực nguồn gốc thực.

### Bước 4 — Kiểm chứng trường hợp sai và trạng thái FAIL

Tạo một bản copy cố ý sửa `builder.id` trong môi trường lab:

```bash
jq '.predicate.runDetails.builder.id =
    "https://build.example.invalid/builders/untrusted"' \
  provenance-sample.json > provenance-bad-builder.json

jq -e --arg expected "$EXPECTED_BUILDER" \
  '.predicate.runDetails.builder.id == $expected' \
  provenance-bad-builder.json
```

**Kỳ vọng:** in `false` và exit code khác 0. Việc sửa một file JSON có chữ ký hợp lệ sẽ còn làm **chữ ký không khớp** nếu nội dung đã ký bị thay đổi; lab này chỉ mô phỏng lớp đối chiếu semantic. Không dùng bản JSON đã bị sửa trong bài kiểm tra chữ ký thật.

Thử sai commit:

```bash
jq '.predicate.buildDefinition.resolvedDependencies[0].digest.gitCommit =
    "0000000000000000000000000000000000000000"' \
  provenance-sample.json > provenance-bad-source.json

jq -e --arg expected "$EXPECTED_GIT_SHA" \
  'any(.predicate.buildDefinition.resolvedDependencies[];
    .digest.gitCommit? == $expected)' \
  provenance-bad-source.json
```

**Kỳ vọng:** `false`, exit code khác 0. Trong hệ thống thật, policy còn phải kiểm tra đúng repo URI và chọn dependency tương ứng; chỉ tìm một SHA khớp trong mảng rộng có thể bị dữ liệu không liên quan đánh lừa.

### Bước 5 — Kết quả lab A

| Kiểm tra | Kết quả mong đợi | Điều đã chứng minh |
| --- | --- | --- |
| `jq empty` | PASS | JSON parse được |
| Subject SHA khớp dữ liệu kỳ vọng | PASS | Payload khai báo đúng digest dự kiến |
| Git repo + commit khớp | PASS | Payload khai báo đúng nguồn dự kiến |
| Builder ID + build type khớp | PASS | Payload khai báo đúng mode build dự kiến |
| Sửa builder ID | FAIL | Policy chặn builder khác |
| Sửa source commit | FAIL | Policy chặn commit khác |
| Xác minh chữ ký của mẫu | **Chưa thực hiện / không khả dụng** | Mẫu **không có chữ ký**, không thể đưa vào production |

**Tiêu chí hoàn thành:** giải thích được tại sao kết quả PASS ở lab A không đủ để chấp nhận một image. Muốn ra quyết định an toàn, phải bắt đầu từ attestation đã được xác minh bằng công cụ mật mã và từ một trust policy độc lập.

## 10. Lab B — Xác minh provenance thật từ OCI image trong GitHub Actions

**Mục tiêu:** minh họa thao tác xác minh một image **đã có signed build attestation** được GitHub hỗ trợ; đối chiếu signer workflow, source và digest. Lab này **chỉ chạy với image của dự án mà bạn được phép kiểm tra**, không chạy tác vụ xóa hoặc push registry.

**Điều kiện:**

- Có `gh` phiên bản hỗ trợ `gh attestation verify` và đã đăng nhập/được cấp quyền đọc cần thiết.
- Image trong registry được tham chiếu **bằng digest**, có GitHub Artifact Attestation dạng SLSA v1 đã được phát hành/đăng ký theo cơ chế mà `gh` hỗ trợ.
- Biết chính xác repository, workflow, commit release đã được phê duyệt. Mọi biến bên dưới phải lấy từ **release record đáng tin**, không lấy từ attestation cần kiểm chứng.
- Nếu attestation chỉ lưu trong OCI registry thay vì GitHub API, cần dùng tùy chọn/bundle phù hợp với chế độ lưu trữ; không mặc định cơ chế phát hành nào cũng giống nhau.

### 10.1. Pin đối tượng cần kiểm chứng

```bash
# THAY các placeholder bằng thông tin của một image test có thật.
EXPECTED_REPO="acme/orders-api"
EXPECTED_COMMIT="1111111111111111111111111111111111111111"
IMAGE="oci://ghcr.io/acme/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
```

Lưu ý: digest và commit trong mẫu là **placeholder giả lập**. Với lab thật, thay giá trị lấy từ release manifest/trusted registry inventory. Không so digest lấy từ tag hôm nay với digest đã phát hành tuần trước khi tag mutable.

### 10.2. Xác minh danh tính và kiểu chứng thực

```bash
gh attestation verify "$IMAGE" \
  --repo "$EXPECTED_REPO" \
  --predicate-type https://slsa.dev/provenance/v1 \
  --source-digest "$EXPECTED_COMMIT" \
  --source-ref refs/heads/main \
  --signer-workflow acme/orders-api/.github/workflows/release.yml \
  --format json
```

**Khi có attestation phù hợp và được tin cậy**, lệnh trả mã thành công và JSON kết quả kiểm chứng. Công cụ kiểm tra trust root/chữ ký và các thuộc tính signer/source theo chế độ được hỗ trợ; vẫn cần tiếp tục đọc predicate để kiểm tra builder và các dependency quan trọng.

**Nếu không tìm thấy attestation:** kết quả không thể dùng để chứng minh image xấu hay tốt; theo chính sách nghiêm ngặt, đó là **UNKNOWN/BLOCK** cho đến khi có dữ liệu và lý do rõ ràng. Nếu signer workflow của tổ chức nằm trong reusable workflow repository khác, tham số `--signer-workflow` cần khớp danh tính thực tế của workflow ký.

**Nếu attestation được lưu trong OCI thay vì GitHub API**, một số luồng cần thêm `--bundle-from-oci`. Hãy xác minh chính xác cơ chế phát hành và trust model trước khi dùng tùy chọn này; không tải một bundle tùy ý từ nguồn chưa tin rồi coi là trusted.

### 10.3. Đọc nội dung đã xác minh

Lệnh `--format json` trả về kết quả verify với cấu trúc tùy phiên bản `gh`; trước khi viết bộ lọc tự động, kiểm tra hình dạng JSON trên bản CLI đang dùng:

```bash
gh attestation verify "$IMAGE" \
  --repo "$EXPECTED_REPO" \
  --format json > verified-results.json

jq 'length' verified-results.json
jq '.[0] | keys' verified-results.json
```

File `verified-results.json` là **kết quả được công cụ báo đã xác minh**, nhưng quy trình đang chạy cần kiểm tra **exit code** và không xử lý output nếu verifier thất bại. Không dùng `|| true`, `--insecure-ignore-tlog` hoặc các tùy chọn bỏ xác minh chỉ để pipeline thông qua.

Tiếp theo xem Statement/predicate theo cấu trúc được phiên bản CLI hỗ trợ; ghi lại:

- Subject digest cụ thể; loại image index hay single-platform manifest.
- Source repository, Git commit SHA trong phần dependency/metadata mà build type cung cấp.
- Signer identity, workflow signer và issuer từ kết quả xác minh.
- `builder.id`, `buildType`, externalParameters và resolvedDependencies.
- Dữ liệu thiếu hoặc do pipeline caller kiểm soát mà không có bảo đảm của builder.

**Không lấy `expected_commit` từ Statement rồi dùng lại làm đối chiếu.** Nếu cần tự động hóa, chuẩn hóa kết quả đã xác minh vào schema nội bộ và chỉ cho policy engine đọc bản đã xác minh kèm kết quả trust identity.

## 11. Lab C — Xác minh SLSA attestation bằng Cosign

Cosign có thể xác minh attestation gắn với OCI image. Ví dụ cho một workflow GitHub Actions dùng **keyless signing**, nơi certificate identity và issuer được policy quản lý:

```bash
# Cả ba giá trị đều phải được lấy từ release/policy riêng, không từ
# attestation chưa xác minh.
IMAGE_REF="ghcr.io/acme/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
SIGNER_ID="https://github.com/acme/orders-api/.github/workflows/release.yml@refs/heads/main"
OIDC_ISSUER="https://token.actions.githubusercontent.com"

cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$SIGNER_ID" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE_REF"
```

**Ý nghĩa:** yêu cầu Cosign xác thực SLSA provenance attestation và kiểm tra signer identity/issuer theo policy. Nếu workflow, issuer hoặc kiểu predicate không khớp, quá trình phải thất bại. Tên workflow, certificate identity có thể khác giữa loại CI, reusable workflow hoặc cấu hình phát hành; cần tra identity thực tế **đã được phê duyệt** và tài liệu CLI đúng phiên bản.

**Quan trọng:** `cosign verify` kiểm tra **chữ ký image**; `cosign verify-attestation` kiểm tra **chứng thực**. Hai loại có thể sử dụng cơ chế và chính sách khác nhau, và một loại có mặt không có nghĩa loại kia đã có. Ngay cả khi lệnh trên thành công, bạn vẫn phải đọc `subject`, `builder.id`, `externalParameters` và `resolvedDependencies` theo policy tổ chức.

**Không dùng `cosign download attestation` rồi giải mã payload làm thay thế cho `verify-attestation`.** Tải và đọc attestation chưa xác minh chỉ hữu ích để phân tích cấu trúc dữ liệu, không đủ làm cổng cấp phép.

### 11.1. Khi nào chọn `gh`, khi nào chọn `cosign`?

| Nhu cầu | Hướng tiếp cận | Điều phải kiểm tra |
| --- | --- | --- |
| Artifact Attestations được GitHub hỗ trợ | `gh attestation verify` | Repo/owner, signer workflow, source digest/ref, lưu bundle qua API hay OCI |
| Attestation Sigstore/Cosign keyless trên registry | `cosign verify-attestation` | Certificate identity, OIDC issuer, trust root, predicate type và subject |
| Attestation ký bằng private key/KMS | Verifier với public key/KMS trust được quản lý | Key ID, chính sách cấp quyền/rotate/revoke, signer ownership |
| Triển khai từ nhiều CI/builders | Policy engine kiểm tra JSON/metadata **đã verify** | Schema normalization, signer–builder mapping và bằng chứng input đầy đủ |

Không có một lệnh CLI chung cho mọi registry, phương thức ký và phiên bản schema. **Tiêu chí bảo mật là tập kiểm tra**, không phải tên công cụ.

## 12. Ví dụ policy phát hành: đối chiếu nguồn, builder và đầu vào

Giả sử production chỉ cho phép image `orders-api` được tạo trong CI phát hành cô lập. Chính sách cấp phép có thể được mô tả như sau:

```yaml
# MẪU CHÍNH SÁCH KHÁI NIỆM; không phải YAML cấu hình
# có thể đưa trực tiếp vào Kyverno, OPA hoặc cosign.
subject:
  repository: registry.example.invalid/team/orders-api
  digest: <digest approved by release record>
attestation:
  predicateType: https://slsa.dev/provenance/v1
  signerIdentity: <approved workflow signer>
  oidcIssuer: <trusted OIDC issuer>
provenance:
  sourceRepository: https://github.com/acme/orders-api
  sourceCommit: <full approved Git commit>
  sourceRef: refs/heads/main
  builderId: https://build.example.invalid/builders/isolated-release-v1
  buildType: https://build.example.invalid/buildtypes/oci-image-v1
  requiredInputs:
    dockerfile: container/Dockerfile
    platform: linux/amd64
    baseImageDigest: <approved base image digest>
decision:
  requireCryptographicVerification: true
  denyIfSourceBuilderOrInputUnknown: true
```

Các placeholder dùng cú pháp góc nhọn chỉ là giá trị **phải thay từ dữ liệu được phê duyệt**; schema này được tạo để minh họa, không phải chuẩn SLSA hay API admission thực.

### 12.1. Kiểm chứng phù hợp với pipeline

Một quy trình tự động sau verify:

```text
function authorize(verifiedAttestation, approvedRelease):
    assert verifiedAttestation.signatureValid
    assert verifiedAttestation.signerIdentity is allowlisted
    assert verifiedAttestation.issuer is allowlisted
    statement = verifiedAttestation.statement
    assert statement.predicateType == SLSA_PROVENANCE_V1
    assert containsSubject(statement, approvedRelease.imageDigest)
    assert sourceCommit(statement) == approvedRelease.commit
    assert sourceRepository(statement) == approvedRelease.repository
    assert allowedBuildType(statement.predicate.buildDefinition.buildType)
    assert builderMode(statement.predicate.runDetails.builder.id) is approved
    assert allowedInputs(statement.predicate.buildDefinition,
                         approvedRelease.inputPolicy)
    assert noUnresolvedRequiredInputs(statement, approvedRelease.inputPolicy)
    return ALLOW
```

Đây là pseudocode. Hàm `sourceCommit()` phải hiểu schema của **buildType đã allowlist**, không quét bừa một khóa có tên `sha`. Hàm `allowedInputs()` cần biết trường nào được builder thu thập và bảo đảm mức nào.

### 12.2. Ba kiểu quyết định

| Kết quả | Ví dụ | Phản ứng |
| --- | --- | --- |
| **ALLOW** | Chữ ký/identity đúng, subject đúng digest, commit và builder được duyệt, inputs đạt policy | Cho promote/deploy theo digest |
| **DENY** | Signer sai, source commit khác, builder không được phép, base image trái policy | Chặn, mở sự kiện kiểm tra nếu cần |
| **UNKNOWN** | Không có attestation, dữ liệu thiếu, không parse được schema, verifier timeout, OCI registry lỗi | Mặc định chặn promotion có yêu cầu provenance; báo nguyên nhân để retry/đánh giá |

**Không biến UNKNOWN thành ALLOW** khi môi trường production bắt buộc chứng thực. Nếu quy trình cho phép ngoại lệ, ngoại lệ phải có người phê duyệt, thời hạn và audit, giới hạn trên đúng digest.

## 13. Đọc provenance của image đa kiến trúc và image đã promote

### 13.1. OCI image index và manifest theo platform

Ví dụ tag release trỏ tới OCI index chứa hai image manifests:

```text
orders-api:v2.7.3
      |
      +--> sha256:INDEX (tag / release reference)
               |
               +--> sha256:AMD64 (manifest linux/amd64)
               +--> sha256:ARM64 (manifest linux/arm64)
```

Attestation có thể gắn với digest **index** hoặc với từng **manifest con**, tùy cách builder tạo và registry lưu. **Không so index digest với platform manifest digest rồi tự kết luận signature/provenance giả**; cần biết chính xác digest mà chính sách yêu cầu và cách hệ thống liên kết chứng thực.

Tiêu chí minh họa:

- Nếu release manifest pin `sha256:INDEX`, phải chứng thực đúng index hoặc có chính sách xác minh từng child manifest kết hợp đảm bảo liên kết với index.
- Khi yêu cầu cùng nguồn commit cho mọi nền tảng, cần kiểm tra provenance của tất cả output có liên quan.
- Nếu AMD64 dùng base digest A và ARM64 dùng base digest B, đó có thể là khác biệt hợp lệ do platform; cả hai vẫn phải nằm trong allowlist tương ứng.
- Kiểm tra SBOM/scan cho từng platform nếu hệ thống có output khác nhau; không mặc định một SBOM duy nhất bao phủ mọi architecture.

### 13.2. Promote image giữa registry hoặc môi trường

Một artifact có thể được copy từ build registry sang production registry. Digest nội dung manifest có thể được giữ nếu copy đúng byte/manifest, nhưng cũng có trường hợp công cụ chuyển đổi manifest/media type tạo digest mới.

Vì thế cần:

1. Xác định digest trước và sau promote độc lập.
2. Nếu digest giữ nguyên, vẫn phải bảo đảm attestation/signature được chuyển kèm hoặc còn truy xuất được và thuộc subject đó.
3. Nếu digest thay đổi, cần xác minh mối quan hệ giữa artifact ban đầu và artifact đích, phát hành chứng thực/promote record đúng nội dung mới theo chính sách; **không gán mặc định attestation cũ cho digest mới**.
4. Policy deployment dùng image digest đã được đánh giá ở **registry đích**, không chỉ dựa vào kết quả verify của tag ở registry nguồn.

## 14. Nguy cơ làm sai kết quả kiểm chứng

### 14.1. Trusting self-reported metadata

Attacker có thể viết JSON có:

```json
{
  "builder": "trusted",
  "sourceCommit": "approved",
  "inputIsSafe": true
}
```

Các chuỗi trên không có giá trị nếu không nằm trong attestation được **builder phù hợp tạo và signer phù hợp ký**. Ngay cả khi JSON được ký bởi một tài khoản developer hợp lệ, đó có thể không phải vai trò được phép phát hành production.

### 14.2. TOCTOU với tag mutable

```text
T0: Verify tag prod → digest A
T1: Ai đó đổi tag prod → digest B
T2: Deploy tag prod → digest B
```

Kiểm chứng tag tại T0 không bảo vệ digest khác ở T2. Cần resolve/pin digest, verify digest đó và deploy **cùng digest**. Các cơ chế admission có thể rewrite tag sang digest hoặc chặn tag tùy chính sách.

### 14.3. Signed provenance nhưng build từ branch không được duyệt

Signer workflow có thể hợp lệ, nhưng workflow nhận input `pull_request` từ fork và cho phép tham số sourceRef do PR điều khiển. Nếu chỉ kiểm tra signer identity mà bỏ source commit/ref, attacker vẫn có đường tạo provenance ký hợp lệ cho nguồn không được phép. Phải ràng buộc **signer + builder + source + input**.

### 14.4. Dữ liệu thiếu hoặc khai báo không chính xác

Builder có thể chỉ ghi Git source mà không ghi Dockerfile, remote script, base image digest hoặc download xảy ra trong `RUN`. SLSA provenance v1 không tự bảo đảm mọi dependency đều có mặt; phải đọc tài liệu build type và builder về độ bao phủ. Nếu policy đòi đầu vào pin, **thiếu bằng chứng là UNKNOWN/DENY**, không được diễn giải thành “không có rủi ro”.

### 14.5. Compromised builder hoặc signer

Provenance có thể hợp lệ về mặt chữ ký nhưng builder bị chiếm đã ghi lời khai không đúng. Cần harden runner/daemon, chống sửa provenance bởi job code chưa tin cậy, quản trị khóa/certificate và giám sát build service. **SLSA Build level** phản ánh các yêu cầu/guarantees của nền tảng nếu được đánh giá và đáp ứng; một chuỗi trong JSON tự xưng “SLSA L3” không đủ để kết luận đã đạt mức đó.

## 15. Tích hợp với Kubernetes: xác minh trước khi chạy workload

Khi cho phép Admission Controller, Policy Engine hoặc CI promote gate xác minh image:

1. **Nhận yêu cầu deploy** và xác định đầy đủ image ref trong `containers`, `initContainers` và nơi workload có thể tạo thêm container.
2. **Resolve và pin digest**; xác minh đúng digest mà Kubelet sẽ pull. Cần xét quyền retag và chính sách registry.
3. **Lấy chữ ký/attestation** bằng cơ chế có trust root/danh tính được quản lý, có quyền mạng và credential đủ hẹp.
4. **Đánh giá provenance:** subject digest, source commit/ref, builder ID, buildType và dependencies; kiểm tra kết quả scan/SBOM nếu policy yêu cầu.
5. **Trả quyết định** allow/deny/audit và ghi lý do; không in bearer token, mật khẩu registry hoặc payload có secret vào log.
6. **Giám sát sau admission:** workload đã được tạo trước đó có thể vẫn đang chạy digest cũ; registry policy có thể xóa digest, cần có inventory, runtime telemetry và vòng đời ứng phó.

Cần phân biệt **policy mô tả** và manifest thực thi. Kyverno, Gatekeeper/OPA, Sigstore Policy Controller và các hệ thống khác có schema và chức năng xác minh chữ ký/attestation riêng; không thể lấy pseudocode ở mục 12 rồi áp trực tiếp vào mọi cluster.

**Chế độ fail closed:** nếu chính sách yêu cầu provenance cho production, việc registry hoặc verifier tạm lỗi thường nên dẫn tới **không cho phép image mới**, kèm retry/backoff và cảnh báo. Tùy mức sẵn sàng, tổ chức có thể cấu hình ngoại lệ được phê duyệt trước, nhưng không tự mở quyền khi verifier mất kết nối.

## 16. Case study: cùng một image có nhiều kết quả kiểm tra

Giả sử hệ thống nhận bốn image:

| Image | Chữ ký/identity | Source commit | Builder | Base input | Quyết định |
| --- | --- | --- | --- | --- | --- |
| A | Đúng | Commit đã duyệt | Builder release | Digest đã allowlist | **ALLOW** nếu các policy khác đạt |
| B | Đúng | Commit từ PR chưa review | Builder release | Digest đã allowlist | **DENY:** nguồn không hợp lệ |
| C | Đúng | Commit đã duyệt | Builder do developer tự vận hành | Digest đã allowlist | **DENY:** builder không được phép |
| D | Đúng | Commit đã duyệt | Builder release | Không chứng minh được base digest | **UNKNOWN/DENY** theo yêu cầu input |

Bài tập: “Image B có provenance được ký hợp lệ bởi workflow CI của tổ chức. Tại sao vẫn bị chặn?” Vì **policy phát hành yêu cầu source commit được phê duyệt**; signer đúng không thay được phê duyệt nguồn. “Image D chạy qua vulnerability scanner đạt” vẫn chưa sửa được lỗ hổng chứng cứ build input.

## 17. Tình huống xử lý sự cố provenance

### 17.1. Thiếu attestation

- Kiểm tra pipeline có bật bước tạo provenance, có quyền ghi artifact/attestation, tag đã được resolve thành digest chưa.
- Kiểm tra attestation nằm ở GitHub API, OCI referrer, legacy tag hay kho artifact khác.
- Kiểm tra GC/retention registry có xóa subject hoặc attestation liên quan không.
- Không “tạo bù” một provenance do developer tự khai cho build đã diễn ra nếu chính sách yêu cầu builder control plane phát hành bằng chứng.

### 17.2. Chữ ký không xác minh được

- Đối chiếu đúng trust root, key/certificate, OIDC issuer, signer identity và provenance type.
- Xác định certificate/key bị thu hồi, quyền truy cập transparency log hoặc bundle offline có đủ không.
- Kiểm tra đang verify **đúng image digest**; tag có thể đã thay đổi.
- Không bỏ qua bước xác minh để đổi kết quả thành PASS.

### 17.3. Commit hoặc input lệch

- Dừng promote/deploy; lấy release record đáng tin, log build, Git tree, dependency lock và registry digest.
- Kiểm tra nguồn bị checkout sai, ref bị race, CI chạy lại từ tag mutable, base tag `latest` được resolve khác hoặc build script sửa tham số.
- Nếu còn nghi ngờ, rebuild trong builder được phê duyệt từ commit/pinned inputs và tạo provenance mới; không sửa JSON cũ cho “khớp”.
- Nếu image sai đã được triển khai, đối chiếu runtime imageID/digest, rollback sang artifact đã được xác minh và điều tra đường đi của quyền publish.

### 17.4. Builder ID đúng nhưng signer lạ

- Chặn image: một trường self-reported không vượt qua xác minh danh tính người ký.
- Xác định signer lạ có phải thay đổi workflow hợp lệ (migrations, reusable workflows) và có phê duyệt không.
- Quản lý allowlist và binding giữa signer và builder tại nguồn policy đáng tin, có audit thay đổi.

## 18. Checklist kiểm tra provenance trước phát hành

### Đầu ra và mật mã

- [ ] Image được xác định bằng **digest** mà hệ thống phát hành/triển khai thực sự dùng; tag mutable không được coi là bằng chứng cuối.
- [ ] Attestation được tải từ nguồn được phép và được **xác minh mật mã** bằng trust root/key/certificate phù hợp.
- [ ] Certificate identity / signer workflow và issuer được so với allowlist độc lập; không dùng wildcard quá rộng.
- [ ] `subject[].digest` khớp digest của image; nếu multiarch, có chính sách cho index và child manifests.
- [ ] `predicateType` được công cụ hiểu đúng phiên bản; không trộn SLSA v0.2 và v1.

### Nguồn, builder, đầu vào

- [ ] Source repository và Git commit đã **đối chiếu với release record** đã phê duyệt.
- [ ] Branch/ref/event và workflow phát hành phù hợp protected branch/tag và policy CI.
- [ ] `runDetails.builder.id` nằm trong allowlist đúng mode build; signer identity được gắn với builder theo policy.
- [ ] `buildDefinition.buildType` nằm trong allowlist và có tài liệu giải thích schema của `externalParameters` và `resolvedDependencies`.
- [ ] Dockerfile path, build context, target platform, build args quan trọng được kiểm tra.
- [ ] Base image/toolchain/dependencies quan trọng có digest/phiên bản đã resolve và đạt policy.
- [ ] Có nhận thức về input chưa được provenance bao phủ; không mặc định resolvedDependencies là đầy đủ.
- [ ] Không có secret, token hoặc private key bị ghi nhầm trong metadata attestation.

### Vận hành và chính sách

- [ ] Verifier xử lý rõ ALLOW / DENY / UNKNOWN; production không tự cho qua khi thiếu chứng cứ.
- [ ] Kết quả verify được lưu kèm digest, thời điểm, công cụ/phiên bản, policy version và reason codes để audit.
- [ ] Thay đổi builder, workflow và signer allowlist qua review, có điều kiện rollback và audit.
- [ ] Registry giữ image/attestation/referrer đủ lâu phục vụ rollback, audit và ứng phó sự cố.
- [ ] Có kế hoạch xử lý builder compromise, signer compromise, release image sai commit và GC xóa mất evidence.
- [ ] Kết hợp xác minh provenance với SBOM, CVE/secret scanning và chính sách Pod/Kubernetes.

## 19. Câu hỏi tự kiểm tra

1. Vì sao `cosign verify` một image thành công chưa đủ chứng minh image được build từ đúng commit?
2. Khác biệt giữa `externalParameters.sourceRef` và `resolvedDependencies[].digest.gitCommit` là gì?
3. Vì sao phải so nguồn kỳ vọng từ release record độc lập thay vì đọc ngược từ JSON đang xác minh?
4. Ai phải chịu trách nhiệm bảo đảm nội dung `builder.id` trong provenance không thể bị job PR tự khai giả?
5. Tại sao `resolvedDependencies` thiếu base image không chứng minh build không dùng base image?
6. Một release tag trỏ tới OCI image index. Cần quan tâm tới những digest nào khi kiểm tra provenance của hai architecture?
7. Một attestation có chữ ký đúng nhưng signer workflow thuộc dự án khác. Phản ứng hợp lý là gì?
8. Nếu OCI image chuyển từ registry A sang B và digest thay đổi, có thể dùng nguyên attestation subject digest cũ cho artifact mới không?
9. Vì sao một kết quả JSON parse thành công không đủ cho cổng kiểm chứng production?
10. Khi verifier không truy cập được registry, chính sách bắt buộc provenance nên trả ALLOW hay UNKNOWN/DENY?

**Gợi ý trả lời:** (1) chữ ký và provenance khác lớp; (2) ref là ý định, commit là nguồn cụ thể đã resolve; (3) tránh tự xác nhận; (4) trusted builder control plane cùng binding signer; (5) độ bao phủ phụ thuộc builder/buildType; (6) index và child manifests theo policy; (7) chặn và đối chiếu identity; (8) không, phải xác thực quan hệ và subject mới; (9) thiếu kiểm chứng chữ ký/danh tính; (10) UNKNOWN và chặn promotion theo chính sách fail closed.

## 20. Tài liệu chuẩn và tham khảo

Dùng nguồn phát hành chính thức khi quyết định schema, phiên bản CLI hoặc chính sách:

- [SLSA Build Provenance v1](https://slsa.dev/spec/v1.0/provenance) — ý nghĩa `subject`, `buildDefinition`, `runDetails`, các trường nguồn/builder/inputs.
- [in-toto Attestation Framework](https://github.com/in-toto/attestation) — cấu trúc Statement và predicate.
- [Sigstore Cosign: verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md) — yêu cầu kiểm tra khóa/chứng chỉ và OIDC issuer.
- [GitHub CLI: gh attestation verify](https://cli.github.com/manual/gh_attestation_verify) — cách verify artifact/OCI image theo repository, workflow, source digest và predicate type.
- [Open Container Initiative: image-spec](https://github.com/opencontainers/image-spec) — manifest, image index và digest OCI.

Các link có thể thay đổi theo phiên bản. Trước khi áp dụng vào production, đối chiếu CLI, schema và tài liệu builder đúng bản đang triển khai.

## 21. Ghi nhớ

**Provenance có ích khi được xác minh và đối chiếu với điều đã phê duyệt.** Trước tiên xác nhận attestation thật sự gắn với **image digest đang được deploy** và được ký bởi signer/issuer có quyền. Sau đó đọc SLSA provenance theo đúng build type: **source commit** phải khớp release record, **builder.id** phải thuộc nền tảng được phép, **externalParameters và resolvedDependencies** phải thể hiện những đầu vào cần kiểm soát. Nếu một lớp thiếu hoặc lệch, đừng biến việc có chữ ký thành bằng chứng an toàn. Kết hợp kiểm tra nguồn/builder/đầu vào với SBOM, quét lỗ hổng, bảo vệ registry và admission policy để bảo vệ chuỗi cung ứng container từ build đến runtime.
