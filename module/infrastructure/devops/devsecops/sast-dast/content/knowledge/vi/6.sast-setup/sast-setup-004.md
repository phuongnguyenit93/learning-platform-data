# Xác định thư mục nguồn, kiểm thử, mã sinh và mã của bên thứ ba

## 1. Vì sao phải xác định phạm vi trước khi chạy SAST?

Giả sử một repository có mã API, bộ kiểm thử, ứng dụng giao diện, thư viện dùng chung, mã sinh từ OpenAPI và thư mục `vendor` chứa thư viện được sao chép vào dự án. Nếu chạy công cụ quét trên toàn bộ thư mục mà không biết thành phần nào được triển khai, nhóm phát triển có thể nhận hàng nghìn cảnh báo từ mã thử nghiệm, thư viện bên thứ ba và tệp sinh tự động. Nếu chỉ quét một thư mục `src` cho nhanh, nhóm lại có thể bỏ sót mã quan trọng trong thư viện dùng chung hoặc một service nằm ở đường dẫn khác.

**Xác định phạm vi SAST** là quá trình phân loại mã theo nguồn gốc, mục đích, quyền sở hữu và khả năng đi vào sản phẩm, sau đó quyết định **đường dẫn nào được phân tích, đường dẫn nào được phân tích theo chính sách riêng và đường dẫn nào được loại trừ có lý do**.

Trong module **DEVSECOPS_SAST_DAST**, chúng ta sử dụng **SAST (Static Application Security Testing)** để phát hiện các mẫu xử lý không an toàn trong code, phân biệt với **DAST (Dynamic Application Security Testing)** dùng để kiểm thử ứng dụng đang chạy. Công cụ như **Semgrep** và **CodeQL** hỗ trợ SAST; **OWASP ZAP** hỗ trợ DAST. Chọn đúng phạm vi giúp báo cáo SAST có thể đọc, xác minh, xử lý cảnh báo sai và tích hợp đáng tin cậy vào CI/CD.

Điều cần nhớ ngay từ đầu: **ít cảnh báo không đồng nghĩa hệ thống an toàn hơn**, nếu nguyên nhân là nhiều tệp liên quan đã bị bỏ qua.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân loại thư mục **mã nguồn ứng dụng, mã kiểm thử, mã sinh tự động, mã bên thứ ba** và các thành phần liên quan khác.
2. Đánh giá mức độ ưu tiên quét theo **mã có thực sự được build, đóng gói, triển khai hoặc chạy trong CI hay không**.
3. Thiết kế chính sách `include`/`exclude` cho Semgrep và hiểu ranh giới của cấu hình phạm vi CodeQL.
4. Giải thích vì sao không thể thay thế quét dependency bằng một lệnh SAST, và ngược lại.
5. Xác minh danh sách tệp thực tế được quét, phát hiện các khoảng trống và tránh false negative do loại trừ quá rộng.
6. Đưa quyết định phạm vi, lý do ngoại lệ và kiểm tra coverage vào quy trình pull request/CI/CD.

## 2. Bốn nhóm mã thường xuất hiện trong một repository

### 2.1. Mã nguồn ứng dụng: phần có nguy cơ trực tiếp với người dùng

Mã ứng dụng thường xử lý HTTP request, nghiệp vụ, dữ liệu, xác thực, phân quyền, truy vấn database, hệ thống tệp, mạng hoặc gọi API bên ngoài. Những thư mục thường gặp:

- `src/main/java`, `src/main/kotlin`, `src/main/resources` trong dự án JVM.
- `src/`, `app/`, `server/`, `api/`, `lib/`, `packages/` trong dự án Python, Node.js hoặc monorepo.
- `services/<service>/src/`, `apps/<app>/src/` trong kiến trúc nhiều dịch vụ.
- `scripts/` khi chứa script có quyền cao được gọi trong build, deployment hoặc production.

**Không suy luận rằng thư mục tên `src` luôn chứa toàn bộ mã cần quét.** Có ứng dụng đặt code trong `functions/`, `handlers/`, `internal/` hoặc sinh một phần mã trong quá trình build. Cần nhìn vào cấu hình build, entrypoint và nơi triển khai thực tế.

### 2.2. Mã kiểm thử: có thể gây nhiễu nhưng vẫn có rủi ro

Các đường dẫn như `tests/`, `test/`, `spec/`, `src/test/`, `__tests__/` thường có:

- Unit/integration/e2e tests và test harness.
- Fixtures, fake server, mẫu input, snapshot và dữ liệu mô phỏng.
- Đoạn code **cố ý không an toàn** để xác nhận một rule bảo mật có phát hiện đúng hay không.
- Script tạo tài nguyên cloud, khởi tạo database, gọi API hoặc chạy trên CI runner với quyền thực.

Một rule SAST có thể cảnh báo SQL injection trong fixture cố ý minh họa. Cảnh báo đó không nhất thiết là lỗ hổng của sản phẩm. Tuy nhiên, **mã kiểm thử không tự động vô hại**: một script test dùng secret, thực thi shell không an toàn hoặc triển khai tới môi trường thật vẫn có thể gây ảnh hưởng.

Chính sách thường hữu ích là **quét sản phẩm trong job chặn merge**, đồng thời quét mã kiểm thử và script CI theo rule/chính sách phù hợp, thay vì loại bỏ mọi thứ có tên `test`.

### 2.3. Mã sinh tự động: cần biết nguồn sinh và sản phẩm đầu ra

Mã sinh có thể đến từ OpenAPI, Protobuf/gRPC, ORM, code generator, annotation processor, compiler, frontend bundler hoặc công cụ build.

Ví dụ:

- `src/generated/`, `generated-sources/`, `build/generated/`.
- Client/SDK do OpenAPI Generator sinh.
- `dist/`, `target/`, `out/`, `build/` chứa artifact đã biên dịch hoặc bundling.

Quét cùng một logic ở **template nguồn** và mã sinh có thể tạo cảnh báo trùng. Nhưng loại trừ toàn bộ mã sinh mà không kiểm tra cũng nguy hiểm nếu:

- Mã sinh **được đóng gói và chạy trong production**.
- Generator hoặc template có lỗi bảo mật.
- Mã sinh được **chỉnh sửa thủ công** hoặc được sinh từ cấu hình/input có thể tác động.
- Có đường dữ liệu từ mã viết tay sang hàm trong phần mã sinh.

Một phát hiện trong mã sinh thường nên được sửa tại **nguồn sinh, schema, template, cấu hình hoặc phiên bản generator**, rồi sinh lại, thay vì sửa file sinh sẽ bị ghi đè. Trường hợp cần ngoại lệ, phải có bằng chứng mã sinh đúng như mong đợi và đã được kiểm tra bằng phương pháp phù hợp.

### 2.4. Mã của bên thứ ba: xác định rõ ai chịu trách nhiệm

Nhóm này có thể xuất hiện dưới dạng:

- Thư viện quản lý qua `package-lock.json`, `pom.xml`, `requirements.txt`, `go.mod` và được cài trong quá trình build.
- Thư mục chép nguyên mã nguồn như `vendor/`, `third_party/`, `external/`.
- Git submodule, bản fork, SDK tải từ upstream hoặc mã nhúng trực tiếp.

Với các dependency chuẩn, **Software Composition Analysis (SCA)** và quản lý SBOM phù hợp hơn để kiểm tra phiên bản có lỗ hổng đã biết, nguồn gốc và chuỗi phụ thuộc. SAST vẫn hữu ích khi cần phân tích **cách ứng dụng sử dụng API của thư viện**, hoặc khi mã bên thứ ba đã được sửa/tùy biến và thực sự là một phần sản phẩm.

Không nên coi kết quả SCA sạch là bằng chứng mọi đường đi dữ liệu trong code đều an toàn. Cũng không nên cho rằng loại trừ thư mục `vendor` khỏi SAST nghĩa là đã kiểm soát rủi ro supply chain.

## 3. Phân loại theo chức năng và đường triển khai, không chỉ theo tên thư mục

Một cấu trúc repository minh họa:

```text
shop-platform/
├── apps/
│   └── storefront/
│       ├── src/                # Giao diện được build để triển khai
│       ├── tests/              # Unit/UI tests
│       └── dist/               # Output build
├── services/
│   └── orders/
│       ├── src/orders/         # API và nghiệp vụ Python
│       ├── src/generated/      # Code sinh từ schema
│       ├── tests/
│       └── fixtures/           # Input/response mẫu
├── packages/
│   └── common/
│       ├── src/                # Thư viện nội bộ được import
│       └── tests/
├── vendor/                     # Mã bên thứ ba chép vào repo
├── scripts/                    # Tool build, seed dữ liệu, deploy
├── infra/                      # IaC, cấu hình triển khai
├── docs/
└── .github/workflows/          # Workflow CI
```

Tên thư mục là **dấu hiệu ban đầu**, không phải bằng chứng nguồn gốc. Hãy đặt câu hỏi:

1. File có thuộc **artifact được build hoặc triển khai** không?
2. File có thể được **thực thi bởi một tác nhân có quyền** như CI runner, cron hoặc admin job không?
3. Ai là người **duy trì và sửa** file, kể cả khi file được sinh ra?
4. File có thể nhận dữ liệu không tin cậy hoặc chuyển dữ liệu tới **sink** nhạy cảm không?
5. Công cụ SAST có hiểu ngôn ngữ/định dạng file, framework và API được dùng không?
6. Nếu không quét tại đây, có công cụ hoặc bài kiểm thử nào khác cung cấp bằng chứng tương ứng không?

Từ các câu hỏi này, lập **bản kê phạm vi (scope inventory)** để người review biết quyết định nào đã được chấp nhận và vì sao.

## 4. Ma trận quyết định: ưu tiên, quét riêng hay loại trừ

| Nhóm đường dẫn | Chính sách khởi đầu nên xem xét | Lý do và ngoại lệ |
|---|---|---|
Mã API/backend/frontend được deploy | **Ưu tiên SAST** | Đường xử lý dữ liệu, xác thực, mạng và persistence là trọng tâm. |
Thư viện nội bộ được các service import | **Ưu tiên SAST** | Dù không có endpoint trực tiếp, lỗi ở đây ảnh hưởng nhiều ứng dụng. |
Script automation có quyền vào hạ tầng/dữ liệu | **Ưu tiên hoặc quét riêng theo rủi ro** | Script chỉ chạy lúc deploy vẫn có thể làm lộ secret hoặc thực thi lệnh nguy hiểm. |
Unit/integration/e2e tests | **Quét theo chính sách riêng** | Có code nguy hiểm thật trong test harness và có fixture cố ý không an toàn gây nhiễu. |
Test fixtures/dữ liệu mẫu | **Quét chọn lọc hoặc loại trừ có căn cứ** | Đầu vào payload có thể trông như lỗ hổng; còn script xử lý fixture có thể cần phân tích. |
Mã sinh được build/deploy | **Đánh giá nguồn sinh, cân nhắc quét** | Có thể gây trùng cảnh báo nhưng không được mặc định bỏ qua. |
Build output, cache, binary artifact tạm | **Thường loại trừ khỏi quét source** | Tránh quét bản sao và dữ liệu tạm; chọn công cụ phù hợp nếu cần phân tích artifact. |
Thư viện bên thứ ba không sửa đổi | **SCA/SBOM là chính; SAST tùy rủi ro** | CVE, license, provenance và dependency không được SAST tổng quát thay thế. |
Fork/vendored code đã chỉnh sửa | **Cân nhắc SAST như mã do nhóm duy trì** | Mọi sửa đổi local có thể tạo lỗi riêng hoặc vô hiệu hóa bản vá upstream. |
IaC, cấu hình CI, Dockerfile | **IaC/secret/config scanning và review** | Có rủi ro độc lập, không mặc định nằm trong SAST mã ứng dụng. |
Tài liệu, ảnh, log, report, cache của scanner | **Thường loại trừ khỏi SAST code** | Không phải source runtime; vẫn cần kiểm soát secret và quyền truy cập. |

Chính sách trên là **điểm bắt đầu**, phải điều chỉnh theo cách ứng dụng thực sự được xây dựng. Ví dụ folder `generated` có thể chứa code do nhóm chỉnh tay; folder `tests` có thể chứa công cụ deploy được chạy bằng credential production. Đổi tên thư mục không làm đổi mức rủi ro.

## 5. Quy trình xác định phạm vi đúng

### Bước 1 — Xác định đơn vị cần bảo vệ

Liệt kê các ứng dụng, service, thư viện nội bộ và luồng triển khai. Với mỗi thành phần, ghi **entrypoint** và những file/thư mục được sử dụng khi build. Ví dụ service orders có thể import từ `packages/common/src`; chỉ quét `services/orders/src` sẽ bỏ sót logic xử lý dùng chung.

### Bước 2 — Đối chiếu với build và runtime

Kiểm tra sơ đồ phụ thuộc, nội dung artifact đóng gói, lệnh build và deployment thực tế. Cần nhận diện:

- Code chạy trong server hoặc browser.
- Code chạy trong migration/worker/scheduler.
- Code chỉ chạy trên runner CI hoặc trong unit test.
- Code sinh từ template hay từ schema.
- Code của bên thứ ba được cài đặt và code được chép trực tiếp.

**Đừng dùng một thư mục có tên `src` làm quy tắc duy nhất**: trong monorepo, nhiều `src` có thể thuộc các ứng dụng khác nhau và có mức rủi ro khác nhau.

### Bước 3 — Chọn đường quét và chính sách theo từng nhóm

Lập danh sách **include** cho mã ưu tiên; với code test, generated và vendor, ghi quyết định **quét trong job riêng, quét theo rule khác, hoặc loại trừ có lý do**. Nếu loại trừ, chỉ ra cơ chế kiểm tra thay thế.

### Bước 4 — Thiết lập công cụ và xác minh đường quét

Chạy công cụ bằng cấu hình đã chọn, kiểm tra log/danh sách file được phân tích, xác nhận những file đại diện từng nhóm đã **thực sự được quét hoặc được bỏ qua đúng chính sách**.

### Bước 5 — Triage và cập nhật phạm vi khi code thay đổi

Khi thêm service, đổi cấu hình build, nâng phiên bản generator hoặc di chuyển thư mục, kiểm tra lại phạm vi. Các rule loại trừ cần có owner; một glob rộng có thể trở nên nguy hiểm sau khi cấu trúc repository thay đổi.

```mermaid
flowchart TD
    A["Inventory: service + entrypoint + build"] --> B["Phân loại source/test/generated/vendor"]
    B --> C["Chọn chính sách include/exclude"]
    C --> D["Cấu hình Semgrep/CodeQL và công cụ bổ sung"]
    D --> E["Kiểm chứng danh sách file và findings"]
    E --> F{"Có code quan trọng bị bỏ qua?"}
    F -- "Có" --> G["Sửa phạm vi, model hoặc job quét"]
    G --> D
    F -- "Không" --> H["Lưu scope decision + triển khai CI"]
    H --> I["Review lại khi repo/build thay đổi"]
```

## 6. Ví dụ phạm vi cho monorepo

Giả sử nhóm bảo vệ API Python của service orders cùng thư viện nội bộ `common`.

**Phạm vi chính:**

- `services/orders/src/orders/` — API và nghiệp vụ.
- `packages/common/src/` — thư viện nội bộ được ứng dụng import.
- `services/orders/src/generated/` — đánh giá riêng theo đường deploy và nguồn sinh.

**Phạm vi mở rộng hoặc job riêng:**

- `services/orders/tests/`, `packages/common/tests/` — kiểm tra code test, nhưng xử lý riêng fixture cố ý có payload.
- `scripts/` và `.github/workflows/` — kiểm tra bảo mật automation/secret/IaC theo công cụ phù hợp.
- `vendor/` — SCA, rà soát bản fork và khả năng tồn tại bản vá local.

**Phần có thể loại khỏi quét source thường xuyên:** `dist/`, `build/`, cache, report, binary và các bản sao không được chạy trực tiếp. Tuy vậy, nếu artifact triển khai có nguy cơ khác nguồn code đã quét, cần thêm kiểm tra artifact hoặc build provenance.

### 6.1. Ví dụ một bản ghi phạm vi

| Path hoặc nhóm file | Owner | Quyết định | Căn cứ và bằng chứng thay thế |
|---|---|---|---|
`services/orders/src/orders/**` | Team Orders | Bắt buộc quét SAST | Code Python được deploy. |
`packages/common/src/**` | Team Platform | Bắt buộc quét SAST | Thư viện được import bởi Orders và các service khác. |
`services/orders/tests/**` | Team Orders | Job riêng | Test harness có quyền và fixture cố ý có code không an toàn. |
`services/orders/src/generated/**` | Team Orders | Đánh giá theo generator | Có trong artifact; cần xác minh quét nguồn sinh và kết quả đầu ra. |
`vendor/**` | Team Platform | SCA và review sửa đổi local | Theo dõi dependency, SBOM và bản vá upstream. |
`dist/**` | Team Build | Loại khỏi source SAST | Artifact build từ source đã kiểm tra; vẫn cần xác minh nguồn gốc. |

Một quyết định loại trừ nên có **chủ sở hữu, mục đích, phạm vi và điều kiện xem lại**, không chỉ một dòng glob không giải thích.

## 7. Cấu hình phạm vi với Semgrep

Semgrep có thể quét một hoặc nhiều đường dẫn được chỉ định, hỗ trợ cờ `--include` và `--exclude` để lọc file theo pattern. Các file ignore của dự án và cơ chế ưu tiên giữa cấu hình có thể ảnh hưởng tới danh sách được quét; hành vi chi tiết cần kiểm tra bằng phiên bản Semgrep CLI đang sử dụng.

### 7.1. Quét rõ các thư mục source do nhóm sở hữu

Ví dụ đã cài Semgrep CLI và chạy từ root monorepo:

```bash
# Quét hai source root chính của dự án minh họa.
semgrep scan \
  --config p/python \
  --json --output semgrep-source.json \
  services/orders/src/orders packages/common/src
```

`p/python` là một bộ rule đăng ký công khai để minh họa; cần chọn bộ rule đã được đánh giá phù hợp ngôn ngữ và dự án. Lệnh trên **không tự bao phủ** các file Python nằm ngoài hai thư mục được truyền vào, chẳng hạn `services/orders/src/generated/` nếu không nằm bên trong `src/orders/`.

Để quét một source root rộng hơn nhưng loại một folder sinh tự động sau khi có căn cứ, có thể làm:

```bash
# Chỉ minh họa cách lọc; cần xác minh glob theo phiên bản CLI.
semgrep scan \
  --config p/python \
  --exclude 'services/orders/src/generated/**' \
  --json --output semgrep-source.json \
  services/orders/src packages/common/src
```

Lệnh này chỉ hợp lý khi nhóm đã **quyết định rõ** cách kiểm tra generated code bằng nguồn sinh hoặc phương án khác. Nếu mã sinh thực sự chạy trong production và chưa có kiểm tra thay thế, không nên áp dụng loại trừ chỉ để giảm số finding.

### 7.2. Quét test code riêng

```bash
# Job bổ sung cho mã kiểm thử.
semgrep scan \
  --config p/python \
  --json --output semgrep-tests.json \
  services/orders/tests packages/common/tests
```

Job cho tests có thể giữ cảnh báo ở trạng thái thông tin hoặc triage riêng theo chính sách; không nên chặn toàn bộ PR chỉ vì fixture cố ý chứa ví dụ SQL injection. Ngược lại, finding trong test setup thực thi shell bằng dữ liệu không tin cậy hoặc để lộ secret vẫn cần xử lý.

### 7.3. Khi nào dùng `--include`, `--exclude` và file ignore?

| Cơ chế | Mục đích thực tế | Cần kiểm tra |
|---|---|---|
Truyền rõ danh sách path | Chỉ chạy trên những source root đã chọn. | Có bỏ sót package mới ngoài danh sách không? |
`--include` | Giới hạn các file được xét theo glob. | Glob có khớp theo root chạy lệnh và phiên bản CLI không? |
`--exclude` | Bỏ qua phần mã rõ ràng không thuộc scope. | Có đè lên file quan trọng hoặc tạo vùng mù không? |
`.semgrepignore` | Ghi các pattern bỏ qua có thể chia sẻ trong repository. | Có quy tắc cũ/broad; các file bị ignore có cần quét riêng không? |
`.gitignore` và file không được Git theo dõi | Có thể ảnh hưởng khả năng nhìn thấy file khi scanner áp các cơ chế chọn tệp. | Đừng giả định file chưa commit hay file sinh đều đã được quét. |

**Lưu ý:** Semgrep áp các cơ chế lọc theo quy tắc và phiên bản CLI cụ thể. Không dựa vào trực giác rằng `--include` luôn khôi phục mọi file đã bị ignore, hoặc rằng bỏ `--exclude` sẽ quét được mọi file. Cần xem **log/danh sách file thực sự được scanner chấp nhận**, nhất là file ignored, hidden, symlink và generated.

Ví dụ về nội dung một file ignore **mang tính minh họa**, chỉ nên dùng sau khi đã rà soát:

```gitignore
# Các artifact không phải nguồn triển khai được kiểm tra bằng SAST.
dist/
build/
.cache/
coverage/

# Không thêm 'src/' hoặc 'packages/' chỉ để giảm warnings.
```

Đây là ví dụ cú pháp pattern, **không phải đề xuất loại bỏ mọi thư mục `build/` trong tất cả dự án**. Có dự án tạo mã cần thiết trong build tree, do đó phải đối chiếu với artifact và chính sách review.

### 7.4. Xác minh sau khi chạy

Sau mỗi đợt quét, ghi nhận:

- Phiên bản CLI và rule/config, working directory, commit SHA.
- Các source root được truyền vào.
- Những file/đường dẫn **đã được quét**, **bị bỏ qua và lý do** nếu công cụ báo được.
- Số lỗi parse, lỗi tải rule, ngôn ngữ không hỗ trợ, timeout, vượt giới hạn file size.
- Cảnh báo thực tế và phân loại theo thành phần do nhóm sở hữu.

Tùy phiên bản Semgrep, báo cáo JSON/log chi tiết có thể chứa thông tin các đường dẫn được quét hoặc bỏ qua. Không viết gate CI dựa trên một cấu trúc JSON tự suy đoán; kiểm tra output thực tế của phiên bản đã pin. **Không có finding** chỉ có nghĩa “không tìm thấy vấn đề theo rule trên phạm vi đã kiểm tra thành công”.

## 8. Xác định phạm vi với CodeQL

CodeQL tạo database từ code, rồi chạy query trên database đó. Vì thế phạm vi phụ thuộc ít nhất vào **source root, ngôn ngữ, cách extractor nhận biết file, cấu hình build** và các tùy chọn của nền tảng chạy.

Một bước phân tích cơ bản cho dự án Python:

```bash
# Chạy từ root source đã xác định; cần có CodeQL CLI.
codeql database create codeql-db-python \
  --language=python \
  --source-root=.

# Phân tích database bằng query pack phù hợp.
codeql database analyze codeql-db-python codeql/python-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Ví dụ này dùng `--source-root=.`, do đó **không mặc định chỉ lấy file trong thư mục `src`**. Với ngôn ngữ khác, công cụ có thể phải thu thập thông tin build; database chỉ chính xác khi cấu hình extractor và quá trình build hợp lệ. Tên pack/query suite cần được chọn theo phiên bản CodeQL cài trên môi trường thực tế.

### 8.1. Tách CodeQL khỏi khái niệm “lọc file để nhìn gọn”

Cấu hình filter có thể loại file khỏi database hoặc phạm vi code scanning, nhưng cũng có thể làm mất ngữ cảnh mà query cần để hiểu **source → helper → sink**. Nếu mã API phụ thuộc thư viện chung, database chỉ chứa một phần repo có thể làm giảm độ bao phủ phân tích giữa hàm/package.

Vì vậy, có hai câu hỏi khác nhau:

1. **File nào cần cung cấp cho bộ phân tích để hiểu chương trình?**
2. **Finding nào nên hiển thị/chặn merge hoặc giao cho owner nào?**

Không phải lúc nào hai tập đó cũng giống nhau. Đôi khi giữ mã phụ trợ trong phạm vi phân tích và xử lý triage ở mức chính sách **tốt hơn việc xóa hoàn toàn mã đó khỏi đầu vào**.

### 8.2. Mẫu cấu hình CodeQL cho code scanning trong GitHub Actions

Khi sử dụng CodeQL code scanning theo **cấu hình nâng cao trên GitHub**, có thể khai báo một file cấu hình phù hợp với khả năng lọc của ngôn ngữ đang dùng. Ví dụ minh họa cho repo Python:

```yaml
# Ví dụ nội dung file cấu hình CodeQL code scanning.
# Workflow phải tham chiếu file này bằng 'config-file'.
name: "Python SAST source scope"
paths:
  - services/orders/src
  - packages/common/src
paths-ignore:
  - services/orders/src/generated/**
```

Mẫu trên chỉ mô tả cách **giới hạn path của code scanning**. Hành vi thực tế phụ thuộc setup CodeQL, ngôn ngữ và cách extractor hoạt động; đặc biệt với ngôn ngữ cần build, bộ lọc path có thể không ảnh hưởng như kỳ vọng vì những file được biên dịch phụ thuộc lệnh build. Phải đối chiếu tài liệu và log của phiên bản đang dùng. File cấu hình ở ví dụ **chưa được tạo** và không thể giả định lệnh CodeQL CLI ở mục trước tự động đọc file này.

### 8.3. Với ngôn ngữ biên dịch

Ví dụ Java/Kotlin, C/C++ hoặc C# có thể cần quá trình build/extract đúng dự án; chỉ đặt một glob bỏ qua folder không nhất thiết loại toàn bộ class sinh được tham gia build. Khi phân tích:

- Kiểm tra các target/module thực tế được build.
- Xác nhận dependency và generated source đã được giải quyết.
- Quan sát log extractor, thành công/thất bại theo ngôn ngữ.
- Điều chỉnh build mode, workflow và cấu hình quét theo hỗ trợ chính thức.

**Một database tạo được không chứng minh mọi phần mã quan trọng đã được trích xuất.** Cần xem coverage của ngôn ngữ, lỗi quá trình extract và source layout.

## 9. Nguy cơ mất đường dữ liệu khi loại trừ mã

Trong SAST, một finding có thể cần theo dõi dữ liệu từ **source** không tin cậy tới **sink** nhạy cảm. Mã viết tay và mã sinh có thể cùng tham gia đường đi.

```mermaid
flowchart LR
    A["HTTP request ở app/src"] --> B["Controller"]
    B --> C["SDK client ở generated/"]
    C --> D["Helper trong packages/common"]
    D --> E["HTTP request / DB sink"]
```

Nếu `generated/` bị loại trừ hoặc framework/client chưa được mô hình hóa, scanner có thể không kết nối các bước này dù thư viện vẫn được dùng khi chạy. Ngoài ra, một số engine SAST chỉ có khả năng phân tích trong file hoặc trong một phạm vi liên hàm nhất định. **Bao gồm đầy đủ file không tự đảm bảo scanner hiểu đầy đủ luồng dữ liệu**.

Các tình huống dễ gây false negative:

| Nguyên nhân | Tác động |
|---|---|
Chỉ quét service, bỏ thư viện chung | Source/sink hoặc hàm sanitizer nằm ngoài phạm vi. |
Loại trừ generated SDK | Mất một bước trung gian khi dữ liệu đi qua client/wrapper. |
Chỉ quét file mới trong pull request | Bỏ sót ngữ cảnh hoặc lỗi nằm ở đoạn code cũ kết hợp thay đổi mới. |
Rule không hỗ trợ framework/ORM | Không nhận diện đúng source hoặc sink. |
Source nằm ở entrypoint ngoài `src` | Không tìm thấy đầu vào request, cron hoặc worker. |
Ngôn ngữ/file không được parser hỗ trợ | Công cụ bỏ qua hoặc báo lỗi thay vì phân tích. |
Symlink/submodule hoặc file bị ignore | Scanner có thể không tới được nội dung thực cần quét. |

**Tối ưu phạm vi không được đánh đổi bằng việc tạo vùng mù không có bằng chứng thay thế.** Với code có đường đi rủi ro, nên kiểm tra thêm bằng custom rule, test API có mục tiêu hoặc review liên hàm.

## 10. Phân biệt SAST với SCA khi xử lý mã bên thứ ba

| Câu hỏi | SAST phù hợp | SCA/SBOM phù hợp |
|---|---|---|
Code ứng dụng có ghép SQL bằng input không tin cậy? | Có, với rule/query phù hợp. | Không phải chức năng chính. |
Ứng dụng gọi một API của thư viện theo cách không an toàn? | Có thể phát hiện mẫu sử dụng sai. | Thường không phân tích đầy đủ luồng sử dụng. |
Dependency phiên bản nào có CVE đã công bố? | Không phải nguồn kiểm tra chính. | Có, dựa trên nhận diện package/version và dữ liệu lỗ hổng. |
Fork bên thứ ba có sửa code tạo lỗi mới? | Có thể phân tích mã sửa. | SCA cần xác định fork/phiên bản, có thể không nhận diện đủ. |
Thư viện có giấy phép nào cần quản lý? | Không phải mục đích chính. | Công cụ SBOM/license có thể hỗ trợ. |
Dependency được tải động hoặc mã vendored không có manifest? | Có thể quét source nếu có ngôn ngữ hỗ trợ. | Cần kiểm tra bổ sung để nhận diện thành phần thực tế. |

SCA dựa trên metadata/dependency manifest, lockfile hoặc phân tích artifact phù hợp. Với mã vendored không có thông tin phiên bản rõ ràng, việc tìm package/CVE có thể khó hơn. Trường hợp đó cần **kiểm kê nguồn gốc, commit upstream, bản vá local và phương án cập nhật**.

Một phần code bên thứ ba có thể được chấp nhận **loại khỏi job SAST chính** nếu: đã xác định được nguồn gốc, không sửa đổi, có quản lý SCA, có biện pháp kiểm soát phù hợp và ảnh hưởng tới code ứng dụng vẫn được kiểm tra. Quyết định này phải được xem lại khi xuất hiện bản fork, hotfix hoặc dependency có rủi ro cao.

## 11. Test code, mã sinh và cảnh báo sai: phân loại như thế nào?

### 11.1. Fixture có ví dụ cố ý không an toàn

```python
# tests/fixtures/insecure_sql_example.py
# Mẫu dùng cho bài test rule, không phải endpoint production.
def intentionally_unsafe_example(db, user_input):
    return db.execute("SELECT * FROM users WHERE name = '" + user_input + "'")
```

SAST có thể báo SQL injection đúng theo mẫu code; tuy nhiên tệp này chỉ là **dữ liệu để kiểm thử một rule**, không nhất thiết là đường thực thi của ứng dụng. Người review cần xem có ai import/triển khai fixture đó vào runtime hay không trước khi kết luận.

Nếu fixture đúng là không chạy ngoài test, có thể:

- Giữ nó trong **job test scanner** để chứng minh rule hoạt động.
- Loại nó khỏi chính sách chặn release với lý do rõ ràng.
- Ghi nhận đường dẫn và loại ngoại lệ, tránh suppress một pattern trên toàn repository.

Nếu cùng đoạn code nằm trong `scripts/deploy.py` và được chạy bằng credential có quyền cao, việc đặt tên `test` hoặc `example` không phải bằng chứng an toàn.

### 11.2. Cảnh báo trong mã sinh

Giả sử client SDK sinh từ OpenAPI chứa thao tác bỏ qua kiểm tra chứng chỉ TLS. Hãy phân biệt:

1. **Rule phát hiện đúng hành vi** và SDK được đóng gói/chạy thực tế: có thể là lỗi cần sửa ở generator/template/cấu hình.
2. **Rule không hiểu ngữ cảnh** hoặc file chỉ là bản sao không được dùng: có thể là false positive đối với mục tiêu triển khai hiện tại.
3. **Không đủ dữ liệu để xác định artifact**: ghi “chưa xác minh”, không tự loại trừ vì file được sinh.

Khi đã xác minh false positive, điều chỉnh model/rule, ghi exception theo **đường dẫn cụ thể và lý do**; đặt hạn xem lại nếu generator hoặc cách sử dụng SDK thay đổi.

### 11.3. Không đánh đồng “bỏ qua” với “an toàn”

Có ba trạng thái khác nhau:

| Trạng thái | Ý nghĩa |
|---|---|
`SCANNED` | File/thành phần thực sự được scanner phân tích trong phạm vi và ngôn ngữ được hỗ trợ. |
`EXCLUDED_WITH_OWNER` | Đã quyết định loại trừ với lý do, người chịu trách nhiệm và kiểm soát thay thế (nếu có). |
`UNASSESSED` | Chưa xác định phạm vi, scanner không hỗ trợ hoặc bị bỏ sót ngoài ý muốn. |

`UNASSESSED` là **khoảng trống kiểm thử** cần nhìn thấy trong báo cáo. Không chuyển nó thành `SCANNED` chỉ vì job CI thoát mã 0.

## 12. Kiểm tra phạm vi khi CI/CD chạy SAST

Một chiến lược hợp lý là chia các lớp kiểm tra theo tính chất rủi ro:

```mermaid
flowchart TD
    A["PR / Commit"] --> B["Inventory & scope check"]
    B --> C["SAST production sources + shared libraries"]
    B --> D["SAST tests/scripts theo rule riêng"]
    B --> E["SCA / SBOM / secrets / IaC scan"]
    C --> F["Triage findings + coverage"]
    D --> F
    E --> F
    F --> G{"Mã trọng yếu được kiểm tra?"}
    G -- "Không" --> H["Fix scope / scan errors"]
    H --> B
    G -- "Có" --> I["Gate theo policy + owner review"]
    I --> J["Build / deploy staging / DAST"]
```

**Trong pull request:** ưu tiên source thay đổi và ngữ cảnh liên quan, chạy rule được kiểm chứng, nhưng cần có cơ chế kiểm tra phạm vi định kỳ hoặc toàn bộ repo để phát hiện lỗi ở file không đổi. Incremental scan có thể giảm thời gian phản hồi, song không tự thay thế full scan.

**Trong build/nightly:** quét đầy đủ các thành phần có rủi ro, cập nhật bộ rule và version scanner đã được kiểm thử, ghi số file được quét và nhóm bị bỏ qua.

**Sau triển khai staging:** dùng DAST (ví dụ OWASP ZAP) và security API tests để đánh giá hành vi runtime qua đường vào thực tế. DAST không thay thế được đường source SAST bị bỏ qua; tương tự, SAST sạch không chứng minh hệ thống không có lỗi cấu hình proxy, quyền truy cập hoặc logic nghiệp vụ.

### 12.1. Gate CI nên đo được phạm vi

| Điều kiện | Cách áp dụng |
|---|---|
Job SAST hoàn thành đúng | Không có lỗi parse/extractor/config đáng kể khiến các nguồn trọng yếu bị bỏ qua. |
Các source root bắt buộc có trong scope | Đối chiếu inventory với danh sách đường dẫn thực tế quét. |
Không xuất hiện thư mục code sản phẩm mới ngoài inventory | Trigger review khi cấu trúc repo/build thay đổi. |
Finding mới có owner và mức độ xử lý | Chặn theo chính sách sau triage, không chặn đồng loạt vì fixture nhiễu. |
Generated/vendor có phương án kiểm soát | Rà soát generator, SCA, SBOM, dependency và các bản fork. |
File unsupported/ignored được công khai | Ghi rõ `UNASSESSED` hoặc `EXCLUDED_WITH_OWNER`; không gọi là PASS. |
Artifact/báo cáo được quản lý | Lưu commit, version, rule, scope, thời điểm; ẩn secret và dữ liệu nhạy cảm. |

### 12.2. Lưu quyết định phạm vi như một tài liệu có thể review

Một bản ghi minh họa **không phải cấu hình chạy trực tiếp của Semgrep/CodeQL**:

```yaml
scope_review:
  service: orders
  language: python
  owner: team-orders
  required:
    - services/orders/src/orders
    - packages/common/src
  separate_scans:
    - services/orders/tests
    - scripts
  review_required:
    - services/orders/src/generated
    - vendor
  typically_excluded_artifacts:
    - dist
    - coverage
  revisit_on:
    - new_service
    - generator_change
    - build_layout_change
    - dependency_fork
```

File minh họa này nói **cần review gì**; để thực thi, nhóm phải ánh xạ chính sách sang command/config thực tế và cách kiểm tra trong pipeline. Không giả định scanner tự hiểu các khóa YAML ở đây.

## 13. Các lỗi thường gặp khi chọn phạm vi

**“Chỉ cần quét `src/`.”** Có thể bỏ qua `packages/common`, serverless functions, migration hoặc script deploy. Cần kiểm tra build/deployment graph.

**“Toàn bộ `tests/` phải bỏ qua vì không phải production.”** Test harness vẫn có thể chạy với quyền CI/DB/cloud, và nguồn lỗi có thể được copy lại vào ứng dụng. Có thể quét với chính sách riêng.

**“Generated code luôn không cần quét.”** Mã sinh vẫn có thể chạy thực tế; phải biết generator, artifact và điểm dùng. Việc bỏ qua đòi hỏi bằng chứng thay thế.

**“Mã vendor quét bằng SAST là đủ.”** SAST không thay thế việc theo dõi phiên bản phụ thuộc, CVE, nguồn gốc và SBOM. Với fork tùy biến, có thể cần cả SAST và SCA.

**“Không có alert nghĩa là policy tốt.”** Có thể do glob loại trừ quá rộng, parser không hỗ trợ, CodeQL extract thiếu dữ liệu hoặc rule thiếu source/sink.

**“Muốn giảm cảnh báo thì ignore cả package.”** Điều này làm mất toàn bộ luồng dữ liệu trong package. Nên điều chỉnh rule, xử lý cảnh báo sai có căn cứ và quản lý ngoại lệ ở phạm vi nhỏ nhất có thể.

**“Chỉ quét file mới là đủ.”** Những thay đổi ở một hàm có thể tạo lỗ hổng khi kết hợp với code cũ; nhiều phân tích liên hàm cần ngữ cảnh không đổi.

## 14. Bài thực hành: thiết kế phạm vi quét cho một repository

Giả sử bạn nhận một dự án có cấu trúc như mục 3. Team sở hữu service Orders, ứng dụng Storefront, thư viện Common, một SDK sinh tự động từ schema và một thư viện bên thứ ba chép trực tiếp. Hãy thực hiện trên **repository thực hành do nhóm sở hữu**:

1. **Vẽ sơ đồ phụ thuộc:** xác định thành phần nào được build/deploy, mã nào chỉ chạy ở test và script nào chạy trên CI.
2. **Lập inventory:** điền bảng nhóm source/test/generated/vendor/artifact, path, owner, có chạy trong production không và quyết định quét.
3. **Định nghĩa phạm vi ưu tiên:** chọn thư mục mã ứng dụng và thư viện nội bộ; ghi rõ phần generated/vendor cần review, không loại trừ chỉ theo tên.
4. **Chạy thử Semgrep:** chỉ định các đường dẫn đã chọn; lưu output, log đường dẫn và những file bị skip.
5. **Đối chiếu CodeQL:** tạo database theo source root/ngôn ngữ thích hợp, kiểm tra log extract và phân tích; so sánh phạm vi thực tế với inventory.
6. **Xem xét cảnh báo:** chọn một finding ở test fixture và một finding ở source; phân biệt tác động và cách triage.
7. **Bổ sung kiểm tra khác:** lập phương án SCA/SBOM với dependency; đưa quét IaC/secret cho scripts/config khi phù hợp.
8. **Tạo policy CI/CD:** làm rõ điều kiện failure do scan lỗi, bị skip, phạm vi thiếu và finding nghiêm trọng; ghi owner cho mọi loại trừ.

### 14.1. Mẫu bảng kết quả

| Thành phần | Quyết định | Được quét thực tế? | Rủi ro còn lại | Hành động |
|---|---|---|---|---|
Orders API | SAST bắt buộc | Có / Không | Đường input → database, phân quyền | Sửa cấu hình nếu bỏ sót; review finding. |
Common library | SAST bắt buộc | Có / Không | Luồng dữ liệu giữa nhiều service | Đảm bảo được include trong phân tích. |
Tests | Quét riêng | Có / Không | Test harness, fixture có mã không an toàn | Triaging tách fixture và code thực thi. |
Generated SDK | Review generator và phạm vi | Có / Không | Lỗi trong SDK thực sự deploy | Quyết định scan/model hoặc kiểm tra thay thế. |
Vendored library | SCA + review bản sửa | Có / Không | Dependency vulnerability và local fork | Kiểm kê phiên bản, diff và bản vá. |
Build output | Loại trừ nguồn trùng có căn cứ | Có / Không | Artifact khác với source đã scan | Kiểm tra provenance và build nếu cần. |

### 14.2. Câu hỏi tự đánh giá

1. Vì sao việc loại thư viện chung khỏi SAST có thể làm mất trace `source → sink`?
2. Khi nào nên quét `tests/` như một job có chính sách riêng?
3. Việc bỏ qua `generated/` có thể chấp nhận ở điều kiện nào, và ai nên sở hữu quyết định đó?
4. Vì sao SCA là phép kiểm tra bổ sung cần thiết khi có `vendor/` hoặc dependency manifest?
5. Nếu Semgrep trả 0 findings, cần xác minh những dữ liệu nào trước khi kết luận bài quét có ý nghĩa?
6. Nếu CodeQL tạo được database nhưng không trích xuất phần code trong một module, trạng thái coverage nên ghi thế nào?
7. Cách nào giúp quy tắc `--exclude` không trở thành vùng mù khi repository có thêm service mới?

## 15. Tổng kết

Xác định phạm vi SAST là một quyết định **dựa trên kiến trúc và mức độ rủi ro**, không phải chỉ viết vài glob để giảm thời gian scan. **Mã nguồn được triển khai** và **thư viện nội bộ quan trọng** thường cần ưu tiên; **mã kiểm thử** cần chính sách phù hợp với khả năng thực thi; **mã sinh** cần xem generator, đường deploy và khả năng mất data-flow; **mã bên thứ ba** cần kết hợp SAST khi thích hợp với SCA/SBOM và quản lý bản vá.

Trong thực hành với **Semgrep** và **CodeQL**, phải đo được file nào thật sự được phân tích, file nào được bỏ qua có căn cứ và file nào còn chưa được đánh giá. Đưa inventory, owner, kiểm tra coverage và chính sách triage vào CI/CD giúp nhóm giảm cảnh báo nhiễu mà không vô tình tạo khoảng trống bảo mật. Sau khi có ứng dụng chạy, tiếp tục phối hợp DAST bằng **OWASP ZAP** để kiểm tra hành vi runtime trong phạm vi được cấp phép.
