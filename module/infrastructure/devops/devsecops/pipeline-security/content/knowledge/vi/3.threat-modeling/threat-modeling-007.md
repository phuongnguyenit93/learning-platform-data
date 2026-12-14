# Nguy cơ đầu độc cache và dữ liệu dùng lại giữa các lần chạy

Trong pipeline CI/CD, cache và dữ liệu được tái sử dụng giúp giảm thời gian tải dependency, biên dịch và kiểm thử. Tuy nhiên, một lần chạy thường không bắt đầu từ trạng thái hoàn toàn mới: nó có thể đọc dữ liệu do một lần chạy trước tạo ra, dùng chung runner, remote build cache, image layer, workspace hoặc artifact trung gian. Nếu dữ liệu đó bị thay đổi bởi một nguồn không đáng tin cậy, lần chạy sau có thể tiếp nhận mã độc, kết quả build sai hoặc bằng chứng kiểm thử không còn phù hợp.

Trong phần **Mô hình đe dọa** của module `DEVSECOPS_PIPELINE_SECURITY`, chủ đề này thuộc phạm vi **bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành**. Trọng tâm là ranh giới tin cậy, đặc quyền tối thiểu, kiểm chứng nguồn gốc bản dựng, security gate và kiểm toán bước triển khai. Vì vậy, mô hình đe dọa cần xem cache như một đầu vào có thể ảnh hưởng đến tính toàn vẹn của build, còn dữ liệu dùng lại cần có nguồn gốc, phạm vi truy cập và thời hạn rõ ràng.

## 1. Cache và dữ liệu dùng lại trong pipeline

Cache là dữ liệu được lưu để tránh thực hiện lại một công việc tốn thời gian. Ví dụ thường gặp gồm:

- Cache package của npm, pip, Maven, Gradle hoặc NuGet.
- Cache compiler và kết quả trung gian của công cụ build.
- Remote build cache hoặc content-addressable storage của hệ thống build.
- Docker/OCI layer cache và image nền đã tải.
- Cache công cụ, plugin, SDK hoặc dữ liệu kiểm thử.
- Workspace được giữ lại giữa các job hoặc giữa các lần chạy.

Ngoài cache, pipeline còn tái sử dụng artifact, kết quả kiểm thử, báo cáo phân tích, manifest phát hành và metadata. Những dữ liệu này có mục đích khác nhau, nên cần phân biệt:

| Loại dữ liệu | Mục đích | Rủi ro chính khi dùng lại |
|---|---|---|
| Dependency cache | Tăng tốc tải package | Package hoặc metadata bị thay thế; dữ liệu lỗi thời; nguồn package không đáng tin |
| Compiler/build cache | Tái sử dụng kết quả tính toán trung gian | Đầu ra bị đầu độc hoặc được khôi phục cho đầu vào/cấu hình không tương thích |
| Container layer cache | Tái sử dụng các lớp image | Lớp nền hoặc lớp build không đúng nguồn, không đúng digest |
| Workspace dùng chung | Chuyển dữ liệu giữa các bước | Tệp thực thi, cấu hình hoặc dữ liệu nhạy cảm còn sót từ job trước |
| Artifact trung gian | Chuyển đầu ra giữa job hoặc workflow | Artifact bị tráo, không gắn với commit hoặc lần build đã được kiểm tra |
| Kết quả kiểm thử và báo cáo | Tránh chạy lại hoặc cung cấp bằng chứng | Báo cáo cũ được dùng cho commit mới hoặc dữ liệu đầu vào khác |

**Cache không phải là nguồn chân lý của bản phát hành.** Cache nên là tối ưu hiệu năng có thể xóa và tái tạo. Artifact phát hành phải có định danh bất biến, digest, nguồn gốc và bằng chứng kiểm tra riêng. Nếu pipeline dùng một tệp đã khôi phục từ cache như đầu ra chính thức để triển khai, ranh giới giữa tối ưu hiệu năng và chuỗi cung ứng phát hành đã bị làm mờ.

## 2. Xác định tài sản, tác nhân và ranh giới tin cậy

Mô hình đe dọa bắt đầu bằng việc xác định dữ liệu nào có giá trị và ai có thể ghi hoặc đọc dữ liệu đó.

**Tài sản cần bảo vệ** gồm tính toàn vẹn của dependency và kết quả build, tính đúng đắn của kiểm thử, thông tin xác thực, tính bí mật của dữ liệu trong workspace, provenance của artifact và khả năng truy vết một lần triển khai về commit cùng workflow cụ thể.

**Tác nhân có thể gây rủi ro** gồm người đóng góp bên ngoài gửi pull request, tài khoản maintainer bị chiếm, mã độc trong dependency hoặc action, runner bị xâm nhập, người nội bộ có quyền ghi cache quá rộng và hệ thống cache bên ngoài bị cấu hình sai. Không phải mọi tác nhân đều cần quyền quản trị: một pull request chỉ có quyền chạy mã và tạo cache trong một namespace yếu cũng có thể gây ảnh hưởng nếu dữ liệu đó được một job tin cậy sử dụng sau này.

Các ranh giới quan trọng thường nằm giữa:

1. Mã từ pull request hoặc nhánh fork và mã đã được review trên nhánh bảo vệ.
2. Job kiểm thử không có quyền phát hành và job release có credential triển khai.
3. Cache chỉ dùng trong một nhánh hoặc một nhóm tin cậy và cache dùng chung giữa nhiều nhánh, repository hoặc dự án.
4. Runner dùng một lần và runner tự quản lý có thể giữ workspace hoặc credential qua nhiều lần chạy.
5. Cache của công cụ build và artifact được chấp nhận để phát hành.

Sơ đồ luồng dữ liệu đơn giản:

```mermaid
flowchart LR
    A["Pull request / nguồn chưa tin cậy"] --> B["Job kiểm thử"]
    B --> C["Cache hoặc workspace"]
    C --> D["Job trên nhánh được bảo vệ"]
    D --> E["Build và security gate"]
    E --> F["Artifact có digest và provenance"]
    F --> G["Job triển khai"]
    X["Cache dùng chung / remote build cache"] --> B
    X --> D
    H["Runner và credential"] --> B
    H --> D
    G --> I["Môi trường production"]
```

Sơ đồ nhấn mạnh điểm cần kiểm tra: dữ liệu đi từ một miền tin cậy thấp sang miền tin cậy cao. Nếu job kiểm thử có thể ghi dữ liệu mà job release sẽ sử dụng, pipeline cần chứng minh rằng nội dung đã được xác minh hoặc phải tách namespace và quyền ghi.

## 3. Các kiểu đầu độc cache và tái sử dụng dữ liệu không an toàn

Đầu độc cache (cache poisoning) xảy ra khi tác nhân làm cho dữ liệu lưu trong cache chứa nội dung sai lệch hoặc độc hại, rồi khiến một lần chạy khác khôi phục và tin dùng nội dung đó. Dữ liệu bị đầu độc có thể là package, tệp thực thi, kết quả compiler, metadata, script hoặc kết quả kiểm thử.

| Kiểu tấn công | Cách xảy ra | Hậu quả có thể có |
|---|---|---|
| Ghi vào cache dùng chung từ job không đáng tin | Job chạy mã pull request có quyền ghi vào namespace mà job release cũng sử dụng | Job tin cậy tải và thực thi nội dung do người đóng góp bên ngoài kiểm soát |
| Khóa cache va chạm hoặc quá rộng | Key không bao gồm lockfile, nền tảng, toolchain hoặc cấu hình quan trọng | Khôi phục dữ liệu từ build khác hoặc phiên bản dependency khác |
| Khôi phục theo tiền tố quá rộng | Restore key chỉ dựa trên hệ điều hành hoặc tên dự án | Cache cũ hoặc cache của cấu hình khác được dùng như thể tương thích |
| Đầu độc remote build cache | Tác nhân có quyền ghi vào cache từ xa hoặc khai thác namespace dùng chung | Kết quả build đã bị thay đổi được trả về mà không chạy lại bước tương ứng |
| Tái sử dụng workspace không sạch | Runner giữ tệp, binary, cấu hình Git hoặc biến môi trường từ job trước | Job mới thực thi tệp cũ hoặc đọc dữ liệu ngoài dự kiến |
| Dùng lại artifact hoặc báo cáo lỗi thời | Pipeline lấy kết quả từ commit trước mà không xác minh commit và digest | Security gate chấp nhận mã chưa được quét hoặc triển khai artifact không tương ứng với báo cáo |
| Rò rỉ dữ liệu qua cache | Job ghi token, file cấu hình hoặc dữ liệu nội bộ vào đường dẫn cache | Người có quyền đọc cache lấy được thông tin nhạy cảm |

Một cache key duy nhất không tự tạo ra ranh giới tin cậy. Key chỉ là cách định danh dữ liệu. Nếu hai nhóm job khác mức độ tin cậy có thể ghi và đọc cùng một namespace, hoặc hệ thống cho phép khôi phục cache từ một phạm vi rộng, việc đặt tên key khác nhau có thể không đủ để ngăn truy cập chéo.

Cần đánh giá cả **quyền ghi**, **quyền đọc**, **quy tắc phân giải key**, **phạm vi namespace** và **hành vi của job khi khôi phục dữ liệu**. Một số nền tảng giới hạn cache theo nhánh hoặc ref; ví dụ GitHub Actions áp dụng phạm vi cache theo ref và có cơ chế truy cập cache của nhánh cơ sở/default branch trong một số ngữ cảnh. Điều đó giúp giới hạn một số đường ghi chéo, nhưng không thay thế việc kiểm tra trigger, quyền token, workflow đặc quyền và cấu hình cache tùy chỉnh. Hành vi cụ thể còn phụ thuộc nền tảng và backend được sử dụng.

## 4. Phân tích đường tấn công qua các lần chạy

Hãy xét một dự án có job kiểm thử cho pull request và job release trên nhánh `main`. Cả hai cùng dùng cache dependency hoặc cache build để tiết kiệm thời gian.

Một chuỗi rủi ro có thể diễn ra như sau:

1. Người đóng góp gửi pull request chứa thay đổi trong script cài đặt, cấu hình build hoặc nội dung có thể tác động đến thư mục cache.
2. Job kiểm thử thực thi mã của pull request. Nếu job có quyền ghi vào cache dùng chung với build tin cậy, nó có thể tạo hoặc thay đổi nội dung cache.
3. Một lần chạy sau trên nhánh được bảo vệ khôi phục cache theo key hoặc restore prefix trùng khớp.
4. Build tin cậy sử dụng dữ liệu đã khôi phục mà không xác minh nguồn gốc hoặc tính toàn vẹn của từng đầu vào.
5. Kết quả build có thể chứa mã bị thay đổi. Nếu pipeline chỉ kiểm tra thành công của job và không xác minh digest/provenance, artifact đó có thể tiếp tục qua bước phát hành.

Đây là một ví dụ mô hình hóa, không phải mô tả rằng mọi nền tảng CI đều cho phép pull request ghi vào cache của nhánh mặc định. Khi đánh giá một hệ thống cụ thể, cần xác minh phạm vi cache thực tế và tìm đường ghi/đọc có thể khai thác. Rủi ro cũng có thể xuất hiện trong remote cache tự quản lý, runner dùng chung, hệ thống build phân tán hoặc workflow đặc quyền.

### Những câu hỏi cần trả lời khi mô hình hóa

- Job nào có thể ghi vào cache? Quyền đó được cấp bởi token, credential riêng hay cấu hình backend?
- Job nào có thể đọc cache? Một pull request bên ngoài có thể đọc dữ liệu được tạo từ nhánh nội bộ không?
- Key có bao gồm lockfile, hệ điều hành, kiến trúc, phiên bản runtime, compiler, flags và các đầu vào ảnh hưởng đến kết quả không?
- Restore prefix có thể trả về cache cũ hoặc khác cấu hình không? Job có xác minh nội dung sau khi khôi phục không?
- Cache có chứa binary hoặc script sẽ được thực thi không? Nếu có, nội dung được xác minh bằng cách nào?
- Runner có được tái sử dụng giữa job có mức độ tin cậy khác nhau không? Workspace có được làm sạch?
- Artifact được triển khai có được tạo từ đúng commit và có liên kết với báo cáo kiểm thử tương ứng không?

## 5. Kiểm soát cache theo mức độ tin cậy

Thiết kế an toàn cần kết hợp phân vùng dữ liệu, quyền tối thiểu và kiểm tra tính toàn vẹn.

### Tách namespace theo miền tin cậy

Tách cache của pull request không đáng tin cậy, nhánh phát triển đã được bảo vệ và job release. Khi dùng remote cache, tạo namespace hoặc project riêng, giới hạn credential theo namespace và cấp quyền đọc/ghi độc lập. Không cho job có thể chạy mã bên ngoài ghi vào cache mà release job tin cậy sử dụng.

Nếu nền tảng hỗ trợ, job không đáng tin cậy chỉ nên được cấp quyền đọc cache phù hợp hoặc sử dụng cache riêng có thể xóa. Với cache có thể chứa mã thực thi, ngay cả quyền đọc cũng cần đánh giá: mã chạy trong job có thể đọc nội dung cache, vì vậy không đưa secret hoặc dữ liệu riêng tư vào cache chỉ vì namespace được bảo vệ khỏi ghi.

### Tạo key từ đầu vào đáng tin cậy và đầy đủ

Một key cache tốt phản ánh các đầu vào quyết định tính tương thích, ví dụ:

- Hệ điều hành và kiến trúc CPU.
- Phiên bản runtime, compiler, SDK hoặc toolchain.
- Hash của lockfile hoặc manifest dependency.
- Build flags và cấu hình có ảnh hưởng đến đầu ra.
- Phiên bản định dạng cache hoặc phiên bản script tạo cache.

Ví dụ key cho cache pip có thể chứa hệ điều hành và hash của lockfile. Tuy nhiên, key có hash đầy đủ vẫn không chứng minh nội dung cache an toàn; nó chỉ giảm khả năng khôi phục nhầm dữ liệu cho đầu vào khác. Khi dùng `restore-keys`, cần hiểu rằng hệ thống có thể trả về cache cũ có tiền tố phù hợp. Hãy coi cache khôi phục bằng tiền tố là dữ liệu khởi đầu cần được công cụ package/build xác minh và cập nhật.

### Chỉ cho miền tin cậy phù hợp ghi cache dùng chung

Workflow xử lý pull request từ fork không nên có credential ghi vào remote cache dùng cho release. Job ghi cache chia sẻ nên chạy từ workflow được bảo vệ, trên nhánh đã được chấp thuận, với quyền ghi giới hạn. Nếu phải chia sẻ cache giữa nhiều nhóm, quản trị namespace và quyền ghi như một tài sản chuỗi cung ứng phần mềm.

Tách job và credential cũng quan trọng. Job kiểm thử nên có quyền đọc repository tối thiểu; job phát hành nhận danh tính triển khai ngắn hạn chỉ khi cần. Không cấp token có quyền ghi rộng chỉ để lưu cache. Không dùng `pull_request_target` rồi checkout và thực thi mã pull request trong ngữ cảnh có quyền của repository đích.

### Xác minh lại nội dung sau khi khôi phục

- Với dependency, dùng lockfile và chế độ xác minh hash/chữ ký phù hợp. Ví dụ Python có thể dùng `pip install --require-hashes` với lockfile chứa hash cho mọi gói.
- Với package manager khác, bật integrity check, checksum hoặc chữ ký mà hệ sinh thái hỗ trợ; không bỏ qua xác minh chỉ vì dữ liệu đến từ cache.
- Với compiler hoặc remote build cache, bảo đảm cache key bao gồm toàn bộ đầu vào ảnh hưởng kết quả; xác minh digest của blob và cấu hình nền tảng thực thi.
- Với container image, tham chiếu digest bất biến và kiểm tra nguồn gốc image nền.
- Với artifact và báo cáo, kiểm tra commit, workflow run, digest, thời điểm tạo và trạng thái kiểm tra trước khi chấp nhận.

Nếu không thể chứng minh cache an toàn, hãy xóa cache và build lại từ nguồn đã xác minh. Một build sạch có thể tốn thời gian hơn, nhưng cung cấp đường cơ sở để so sánh và điều tra.

### Giữ runner và workspace sạch

Runner dùng một lần hoặc môi trường thực thi được tái tạo giúp giảm dữ liệu còn sót giữa job. Nếu phải dùng runner tự quản lý lâu dài, cần tách runner theo mức độ tin cậy, xóa workspace và thư mục tạm, thu hồi credential sau job, giới hạn mạng và không để job không đáng tin chạy trên máy có quyền truy cập hệ thống nội bộ. Không dùng chung workspace giữa job kiểm thử pull request và job phát hành.

### Không lưu bí mật trong cache

Không đưa vào cache các tệp như `.env`, `.npmrc` có token, `.pypirc`, kubeconfig, khóa ký, credential cloud, Git credential hoặc log chứa token. Cache có thể được đọc bởi nhiều job hoặc nhiều người có quyền trong repository. Nếu nghi ngờ secret đã được cache, cần thu hồi/luân chuyển secret, xóa các cache liên quan và kiểm tra log truy cập; chỉ xóa cache không làm token cũ mất hiệu lực.

## 6. Ví dụ: chỉ job trên nhánh được bảo vệ mới lưu cache dùng chung

Ví dụ sau dùng GitHub Actions và cache pip. Job có thể khôi phục cache để tăng tốc cài dependency, nhưng chỉ lần push lên nhánh `main` mới lưu cache cho namespace của nhánh được bảo vệ. Các action được ghim bằng chỗ giữ commit SHA đầy đủ; trong repository thực tế phải thay bằng SHA đã kiểm tra. Tệp `requirements.lock` cần pin phiên bản và chứa hash cho tất cả dependency.

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Restore dependency cache
        uses: actions/cache/restore@<40_HEX_COMMIT_SHA>
        with:
          path: ~/.cache/pip
          key: pip-${{ runner.os }}-${{ hashFiles('requirements.lock') }}
          restore-keys: |
            pip-${{ runner.os }}-

      - name: Install verified dependencies
        run: python -m pip install --require-hashes -r requirements.lock

      - name: Run tests
        run: python -m pytest

      - name: Save cache from protected branch
        if: github.event_name == 'push' && github.ref == 'refs/heads/main'
        uses: actions/cache/save@<40_HEX_COMMIT_SHA>
        with:
          path: ~/.cache/pip
          key: pip-${{ runner.os }}-${{ hashFiles('requirements.lock') }}
```

Các thuộc tính bảo mật cần hiểu trong ví dụ:

1. `permissions: contents: read` đặt quyền mặc định ở mức đọc repository. Không có quyền ghi repository hoặc quyền triển khai được cấp cho job kiểm thử.
2. Pull request có thể khôi phục cache mà nền tảng cho phép trong phạm vi ref tương ứng, nhưng điều kiện lưu cache chỉ đúng với push lên `main`. Như vậy, mã chưa được review không được chủ động cập nhật cache dùng chung của nhánh được bảo vệ thông qua bước lưu này.
3. Key gắn với hệ điều hành và hash của lockfile. Khi dependency thay đổi, key thay đổi. Restore prefix có thể lấy cache cũ để tăng tốc, nhưng việc cài đặt vẫn xác minh hash của package.
4. `persist-credentials: false` tránh giữ credential checkout trong cấu hình Git của workspace sau bước lấy mã.
5. Các placeholder SHA cần được thay bằng commit SHA đầy đủ của action đã review. Không dùng tag có thể thay đổi cho action thực thi trong pipeline nhạy cảm.

Đây là ví dụ minh họa cho dependency cache. Với compiler cache hoặc remote build cache, cần bổ sung key cho phiên bản compiler, build flags, kiến trúc, đầu vào nguồn và môi trường thực thi. Nếu backend có namespace riêng, phải đặt quyền ghi cho job tin cậy và không dựa riêng vào key để phân tách quyền. Với release có yêu cầu đảm bảo cao, có thể chạy build sạch hoặc chỉ dùng cache đã được xác minh theo chính sách tổ chức.

## 7. Liên kết cache với provenance và artifact phát hành

Cache ảnh hưởng đến quá trình tạo artifact, nên điều tra và kiểm toán cần ghi nhận dữ liệu liên quan. Tối thiểu, hồ sơ build nên cho biết:

- Commit nguồn và ref đã kích hoạt workflow.
- Workflow file/revision, run ID và danh tính runner hoặc builder.
- Phiên bản toolchain, dependency lockfile và các tham số build quan trọng.
- Cache namespace/key được sử dụng, loại cache và digest đầu vào quan trọng nếu hệ thống có hỗ trợ.
- Digest artifact đầu ra và kết quả kiểm tra được thực hiện trên chính artifact đó.
- Phê duyệt phát hành, môi trường đích và danh tính đã triển khai.

Provenance/attestation giúp liên kết artifact với nguồn và quy trình build. Tuy nhiên, attestation chỉ hữu ích khi bên tiêu thụ xác minh danh tính builder, workflow, source revision và các điều kiện tin cậy. Nếu cache có thể tác động đến đầu ra, hãy ghi nhận hoặc kiểm chứng nguồn cache trong bằng chứng build theo khả năng của hệ thống. Không mặc nhiên cho rằng một attestation cơ bản tự chứng minh mọi byte từ cache đều an toàn.

Một quy trình phát hành có thể áp dụng các bước:

1. Chạy kiểm tra dependency và security gate trên commit đã được review.
2. Khôi phục cache theo namespace và chính sách đã định; xác minh package, toolchain và dữ liệu đầu vào.
3. Build artifact và tạo digest bất biến.
4. Tạo provenance/attestation gắn với commit, workflow và builder; lưu metadata về cache khi phù hợp.
5. Trước deploy, xác minh chữ ký/attestation, digest và trạng thái security gate.
6. Triển khai đúng artifact đã xác minh; ghi log người hoặc chính sách phê duyệt, môi trường và thời điểm.

Không build lại một artifact khác sau bước xác minh rồi triển khai artifact mới mà không chạy lại các kiểm tra cần thiết. Báo cáo quét, cache và artifact cần liên kết với cùng một phiên bản đầu vào.

## 8. Phát hiện và ứng phó khi nghi ngờ cache bị đầu độc

Dấu hiệu bất thường có thể gồm build cho cùng commit tạo ra digest khác không giải thích được, dependency trong cache không khớp lockfile, binary được khôi phục có chữ ký hoặc checksum sai, job release thực thi script không có trong source revision, hoặc cache key bất ngờ được tạo bởi workflow/actor lạ.

Khi có nghi ngờ:

1. **Dừng việc sử dụng cache bị ảnh hưởng** trong các workflow có quyền phát hành. Tạm thời chuyển sang build sạch nếu cần để bảo toàn tính toàn vẹn.
2. **Cô lập và lưu bằng chứng**: ghi lại cache key, namespace, thời điểm tạo, actor, workflow run, runner, log khôi phục và digest artifact liên quan.
3. **Xác định phạm vi**: tìm các job đã đọc cache, các artifact được tạo từ đó và môi trường đã nhận artifact.
4. **Xóa hoặc vô hiệu hóa cache bị ảnh hưởng** sau khi đã lưu thông tin cần cho điều tra. Xóa cache ngăn việc tái sử dụng nhưng không thay thế việc xác định nguồn đầu độc.
5. **Kiểm tra credential**: nếu workspace/cache có thể chứa token, thu hồi và luân chuyển credential liên quan; xem xét log truy cập và hành vi sử dụng bất thường.
6. **Build lại từ đầu vào đã xác minh**, chạy lại test và security gate, tạo digest/provenance mới, rồi chỉ phát hành artifact mới sau khi được phê duyệt.
7. **Sửa ranh giới tin cậy**: thu hẹp quyền ghi, tách namespace, điều chỉnh key/restore prefix, làm sạch runner và thêm cảnh báo hoặc kiểm tra ngăn tái diễn.

Nếu artifact nghi bị đầu độc đã được triển khai, quy trình ứng phó phải xác định phiên bản và môi trường bị ảnh hưởng, cân nhắc rollback về artifact đã xác minh và lưu lại bằng chứng kiểm toán. Không xóa log hoặc cache trước khi ghi nhận thông tin cần thiết cho việc điều tra.

## 9. Checklist mô hình đe dọa và security gate

Dùng checklist này khi review workflow hoặc thiết kế remote cache:

- **Tài sản:** Cache đang giữ package, binary, workspace, báo cáo hay dữ liệu nhạy cảm nào?
- **Nguồn:** Ai tạo cache? Workflow, commit và runner nào đã ghi dữ liệu?
- **Phạm vi:** Namespace cache được phân tách theo repository, ref, môi trường và mức độ tin cậy như thế nào?
- **Quyền:** Job nào có quyền đọc/ghi? Credential ghi có được cấp cho pull request hoặc job chạy mã không đáng tin không?
- **Key:** Key có bao gồm các đầu vào ảnh hưởng kết quả? Restore prefix có thể trả về cache khác cấu hình không?
- **Toàn vẹn:** Package, binary và artifact khôi phục được xác minh bằng hash, chữ ký hoặc cơ chế tương đương nào?
- **Runner:** Workspace và credential có bị xóa sau job? Runner có được chia sẻ giữa miền tin cậy khác nhau không?
- **Bí mật:** Có tệp cấu hình, token, khóa hoặc log nhạy cảm nào nằm trong đường dẫn cache không?
- **Phát hành:** Artifact có digest và provenance? Báo cáo kiểm thử có gắn với đúng commit và artifact được deploy không?
- **Kiểm toán:** Có thể xác định ai đã tạo, đọc và triển khai dữ liệu liên quan đến cache không? Có thể vô hiệu hóa cache và build lại khi cần không?

Một security gate có thể chặn phát hành nếu artifact không có provenance hợp lệ, digest không khớp, dependency không vượt qua kiểm tra integrity, hoặc cache được dùng từ namespace không được phép. Ngoại lệ phải có chủ sở hữu, lý do, phạm vi và thời hạn; không nên cho phép job tự bỏ qua gate chỉ vì cache đã tồn tại.

## Kết luận

Đầu độc cache là rủi ro chuỗi cung ứng phần mềm vì nó đưa dữ liệu từ một lần chạy hoặc miền tin cậy này vào một lần chạy khác. Mô hình đe dọa cần xác định rõ ai được ghi, ai được đọc, dữ liệu nào được tái sử dụng và cách xác minh nội dung trước khi thực thi hoặc phát hành. Tách namespace theo mức độ tin cậy, cấp quyền tối thiểu, dùng key phản ánh đầy đủ đầu vào, xác minh integrity, làm sạch runner và liên kết artifact với provenance giúp giảm nguy cơ. Cache chỉ nên tăng tốc một quy trình build có thể kiểm chứng; nó không thay thế nguồn đã xác minh, security gate hay bằng chứng cho artifact được triển khai.
