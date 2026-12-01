# Ghim phiên bản hoặc digest của image dùng trong CI

## Mục tiêu

Sau bài này, bạn có thể chọn cách ghim image mà job CI sử dụng, phân biệt tag phiên bản với digest và áp dụng cùng nguyên tắc cho các service container. Bạn sẽ biết cách tra digest từ registry, cập nhật image có kiểm soát và hiểu vì sao ghim image giúp pipeline dễ tái tạo hơn.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Image xác định hệ điều hành, runtime và công cụ có sẵn trong môi trường job. Nếu image thay đổi ngoài dự kiến, cùng một commit có thể cho kết quả build hoặc kiểm thử khác nhau. Ghim phiên bản hoặc digest giúp kiểm soát đầu vào này.

## Image của job và image của service

Trong GitLab CI/CD, `image` xác định container image dùng để chạy các lệnh của job. `services` khai báo các container bổ trợ chạy cùng job, thường cung cấp database, cache hoặc dịch vụ phụ trợ qua mạng.

Ví dụ, job Node.js cần một PostgreSQL service:

```yaml
default:
  image: node:22
  services:
    - name: postgres:16
      alias: db

test:
  stage: test
  script:
    - npm ci
    - npm test
```

Job chạy trong container Node.js; PostgreSQL chạy trong một service container riêng và có thể được truy cập bằng hostname `db` do `alias` khai báo. Hai image này là hai đầu vào độc lập của môi trường CI. Ghim image của job mà quên ghim service vẫn để lại một nguồn thay đổi ngoài dự kiến.

Image cũng có thể được khai báo riêng cho từng job. Nếu job có `image` riêng, cấu hình đó ghi đè image trong `default`. Khi rà soát độ tái lập, hãy kiểm tra cả image mặc định, image ghi đè ở từng job và tất cả service được khai báo.

## Tag phiên bản và digest khác nhau thế nào?

Image reference thường có dạng:

```text
registry.example.com/team/tool:22.11.0
```

Trong đó, phần sau dấu `:` là tag. Tag dễ đọc và thường dùng để thể hiện phiên bản phần mềm, hệ điều hành hoặc biến thể image. Một số dạng tag thường gặp:

| Ví dụ tag | Ý nghĩa thường gặp |
| --- | --- |
| `latest` | Bản mà nhà phát hành đang gắn nhãn mới nhất; nội dung có thể thay đổi theo thời gian. |
| `22` | Dòng phiên bản chính 22; các bản cập nhật trong dòng có thể làm tag trỏ sang image mới. |
| `22-alpine` | Dòng phiên bản 22 với biến thể Alpine; vẫn có thể thay đổi theo lần cập nhật. |
| `22.11.0-bookworm-slim` | Phiên bản cụ thể cùng biến thể hệ điều hành; dễ kiểm soát hơn nhưng tag vẫn có thể bị thay đổi tại registry. |

Tag là nhãn có thể được nhà phát hành hoặc người quản lý registry cập nhật để trỏ tới image khác. Ngay cả tag chứa đầy đủ số phiên bản cũng không phải định danh nội dung bất biến.

Digest là mã định danh nội dung của manifest image trong registry, thường có dạng `sha256:` theo sau bởi 64 ký tự hexadecimal. Khi tham chiếu image bằng digest, pipeline yêu cầu đúng nội dung tương ứng với digest đó, dù tag có bị di chuyển sang image mới.

Ví dụ về reference ghim cả tag để dễ đọc và digest để xác định nội dung:

```text
node:22.11.0-bookworm-slim@sha256:<64-hex-digest>
```

Phần `<64-hex-digest>` chỉ là chỗ giữ chỗ trong tài liệu. Khi cấu hình thật, phải thay bằng digest được lấy từ registry mà runner sẽ tải image. Không sao chép một chuỗi digest minh họa hoặc tự tạo digest.

Với reference có cả tag và digest, digest xác định nội dung được tải. Tag vẫn hữu ích để người đọc biết image thuộc dòng phiên bản nào, còn digest giúp pipeline không âm thầm chuyển sang nội dung khác khi tag được cập nhật.

## Khi nào nên dùng tag, khi nào nên dùng digest?

| Cách ghim | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `node:22` | Ngắn gọn, dễ nhận cập nhật mới trong dòng phiên bản. | Nội dung có thể đổi mà không cần sửa `.gitlab-ci.yml`. |
| `node:22.11.0-bookworm-slim` | Thể hiện rõ phiên bản và biến thể; dễ review thay đổi. | Tag vẫn có thể bị registry thay đổi hoặc ghi đè. |
| `node:22.11.0-bookworm-slim@sha256:...` | Ghim chính xác nội dung image được tham chiếu. | Cần cập nhật digest có chủ đích khi nâng phiên bản hoặc nhận bản vá. |

Đối với pipeline cần tái tạo kết quả, đặc biệt là pipeline phát hành, nên ghim image bằng digest. Có thể giữ tag phiên bản trong cùng reference để cấu hình vẫn dễ đọc. Với môi trường thử nghiệm, tag phiên bản cụ thể có thể đủ tiện dụng, nhưng cần chấp nhận rằng tag không bảo đảm nội dung bất biến.

Không nên dùng `latest` cho pipeline cần kết quả ổn định. Tag này có thể chuyển sang phiên bản mới mà không có thay đổi nào trong repository, khiến job hôm nay dùng runtime hoặc công cụ khác với job hôm qua.

## Ghim image trong `.gitlab-ci.yml`

Ví dụ sau ghim image Node.js mặc định cho các job và ghim cả PostgreSQL service. Các digest bên dưới là chỗ giữ chỗ; cần thay bằng digest thật của image trong registry:

```yaml
default:
  image:
    name: "node:22.11.0-bookworm-slim@sha256:<64-hex-digest>"
  services:
    - name: "postgres:16.4-alpine@sha256:<64-hex-digest>"
      alias: db

stages:
  - test

unit_tests:
  stage: test
  variables:
    POSTGRES_HOST: db
    POSTGRES_PORT: "5432"
  script:
    - node --version
    - npm ci
    - npm test
```

Trong cấu hình này:

- `default:image:name` xác định image chạy các job không khai báo image riêng.
- `default:services` ghim PostgreSQL service dùng chung cho các job phù hợp.
- `alias: db` tạo hostname mà ứng dụng hoặc bộ kiểm thử có thể dùng để kết nối service.
- `unit_tests` kế thừa image và service mặc định, đồng thời chạy kiểm thử.

Nếu một job cần image khác, hãy ghim image riêng của job đó bằng tag và digest:

```yaml
security_scan:
  stage: test
  image:
    name: "registry.example.com/ci/scanner:5.4.2@sha256:<64-hex-digest>"
  script:
    - scanner --version
    - scanner scan .
```

Việc đặt image riêng không làm thay đổi image của job khác. Tuy nhiên, image mới cũng cần được kiểm tra nguồn phát hành, phiên bản, digest và kiến trúc CPU mà runner hỗ trợ.

## Ghim tất cả image phụ trợ

Để pipeline có đầu vào ổn định, hãy rà soát toàn bộ image mà pipeline có thể tải:

- Image của job khai báo qua `image` hoặc `default:image`.
- Image của database, cache, message broker và các service khác khai báo qua `services`.
- Image của Docker-in-Docker nếu pipeline dùng dịch vụ `docker:dind`.
- Image của job scan, deploy hoặc tool chuyên dụng được khai báo riêng ở từng job.
- Image được gọi gián tiếp bởi script hoặc công cụ triển khai, nếu pipeline có tải và chạy container trong bước đó.

Ví dụ, nếu PostgreSQL đã ghim digest nhưng Redis vẫn dùng `redis:latest`, kết quả kiểm thử vẫn có thể thay đổi theo image Redis. Mỗi service cần được ghim và cập nhật theo cùng một quy trình.

GitLab Runner còn có helper image để thực hiện một số thao tác nội bộ. Helper image được quản lý theo phiên bản runner và cấu hình runner, không phải image job thông thường trong `.gitlab-ci.yml`. Hãy duy trì phiên bản GitLab Runner phù hợp và kiểm soát helper image ở cấu hình vận hành runner.

## Lấy digest từ registry

Không tự đoán digest. Hãy truy vấn registry mà pipeline sẽ sử dụng và lấy digest do registry trả về. Với Docker Buildx, có thể kiểm tra manifest của image bằng lệnh:

```bash
docker buildx imagetools inspect node:22.11.0-bookworm-slim
```

Kết quả hiển thị thông tin manifest và digest. Dùng digest của reference phù hợp với image cần ghim, sau đó kiểm tra image hỗ trợ kiến trúc của runner. Với registry riêng cần xác thực, đăng nhập bằng tài khoản có quyền đọc image trước khi truy vấn.

Bạn cũng có thể dùng công cụ quản lý image như `crane digest` nếu công cụ đó đã được cài và được tổ chức chấp thuận:

```bash
crane digest registry.example.com/team/tool:5.4.2
```

Đưa digest vừa lấy vào `.gitlab-ci.yml`, rồi commit thay đổi. Khi review, đối chiếu registry, tên image, tag, digest và nền tảng CPU. Với image đa kiến trúc, registry có thể cung cấp digest của manifest index; runtime sẽ chọn manifest con phù hợp với kiến trúc runner. Đảm bảo index đó có nền tảng mà runner sử dụng.

Không dùng digest của một image có tên gần giống hoặc của một registry khác. Cùng một tag ở hai registry có thể trỏ tới hai nội dung khác nhau.

## Quy trình cập nhật image đã ghim

Ghim digest giúp pipeline ổn định, nhưng image không nên bị giữ nguyên mãi. Image nền có thể chứa lỗ hổng bảo mật hoặc runtime đã hết hỗ trợ. Hãy cập nhật theo quy trình có kiểm soát:

1. Theo dõi phiên bản mới và thông báo bảo mật từ nhà phát hành image.
2. Chọn tag phiên bản mới cùng biến thể hệ điều hành và kiến trúc phù hợp.
3. Truy vấn registry để lấy digest của tag mới.
4. Cập nhật tag và digest trong `.gitlab-ci.yml`; rà soát cả job image và service image.
5. Chạy kiểm thử, build và các bước scan cần thiết trên pipeline.
6. Review thay đổi rồi merge khi kết quả đạt yêu cầu.
7. Ghi nhận phiên bản cũ và mới để có thể điều tra hoặc quay lại khi phát sinh lỗi.

Việc cập nhật định kỳ giúp duy trì bản vá bảo mật mà vẫn giữ khả năng giải thích vì sao một pipeline sử dụng image cụ thể. Có thể tự động mở merge request cập nhật image, nhưng nên giữ bước review và kiểm thử trước khi áp dụng vào pipeline phát hành.

## Digest không thay thế kiểm tra nguồn gốc và bảo mật

Digest chứng minh reference đang trỏ tới đúng nội dung đã được ghim. Nó không tự chứng minh image an toàn, do nhà phát hành đáng tin cậy tạo ra hoặc không chứa lỗ hổng.

Trước khi dùng image trong pipeline, hãy:

- Chọn registry và nhà phát hành được tổ chức tin cậy.
- Kiểm tra chữ ký, provenance hoặc attestations nếu nhà phát hành cung cấp và tổ chức có quy trình xác minh.
- Quét lỗ hổng và theo dõi vòng đời của image.
- Hạn chế quyền truy cập registry riêng và không ghi credential đăng nhập vào repository.
- Dùng CI/CD variables hoặc secret manager cho thông tin xác thực; chỉ cấp quyền pull image cho runner/job cần thiết.

Nếu registry riêng yêu cầu đăng nhập, cấu hình quyền pull bằng cơ chế xác thực của GitLab Runner hoặc CI/CD variables được bảo vệ. Không đưa username, password hay access token vào trường `image` hoặc commit trực tiếp vào `.gitlab-ci.yml`.

## Executor có hỗ trợ `image` và `services` không?

Khả năng dùng `image` và `services` phụ thuộc executor của runner. Docker executor và Kubernetes executor chạy job trong container/pod nên hỗ trợ image job và service container theo cấu hình tương ứng. Shell executor chạy script trực tiếp trên host; khai báo `image` không biến job thành container và không cung cấp service container theo cách của Docker executor.

Vì vậy, nếu job khai báo image nhưng vẫn chạy trên Shell executor, hãy kiểm tra loại runner thực sự nhận job. Tags chỉ định tuyến job đến runner; tags không thay đổi executor hoặc tạo container.

| Executor | Cách xử lý image trong CI |
| --- | --- |
| Docker | Runner tạo container từ image của job và có thể khởi chạy service container. |
| Kubernetes | Runner tạo pod và container theo image/job/service đã cấu hình. |
| Shell | Script chạy trên host; image trong `.gitlab-ci.yml` không tạo môi trường container cho job. |

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Job tải image khác với dự kiến | Dùng tag di động như `latest` hoặc tag đã bị cập nhật. | Ghim digest và xác nhận reference trong job sau khi kế thừa `default`. |
| Không pull được image theo digest | Digest sai, image bị xóa hoặc runner không có quyền truy cập registry. | Tra lại digest từ đúng registry và kiểm tra quyền pull. |
| Image chạy được trên máy này nhưng không chạy trên runner khác | Digest trỏ tới nền tảng không hỗ trợ kiến trúc runner hoặc image đa kiến trúc không có manifest phù hợp. | Kiểm tra OS/CPU của runner và manifest của image. |
| Job dùng image khác với mặc định | Job khai báo `image` riêng ghi đè `default:image`. | Rà soát cấu hình từng job và ghim cả image ghi đè. |
| Service khởi động nhưng job không kết nối được | Sai alias, cổng, biến kết nối hoặc service chưa sẵn sàng. | Kiểm tra `alias`, cổng, log service và cơ chế readiness của ứng dụng. |
| Pipeline vẫn thay đổi dù job image đã ghim | Service image hoặc image phụ trợ khác vẫn dùng tag di động; dependency trong image cũng có thể thay đổi. | Ghim toàn bộ service/image phụ trợ và lock dependency của ứng dụng. |

## Bài thực hành

1. Tạo một job Node.js dùng tag phiên bản cụ thể và chạy `node --version` để ghi nhận môi trường.
2. Dùng Docker Buildx hoặc công cụ registry được chấp thuận để lấy digest của image đang dùng.
3. Cập nhật `image:name` để ghim cả tag và digest; chạy lại pipeline và xác nhận job pull được image.
4. Thêm PostgreSQL service, lấy digest và ghim image service; kiểm tra job kết nối được qua alias `db`.
5. Thử cập nhật tag mà không cập nhật digest, sau đó cập nhật cả hai trong một commit riêng để quan sát khác biệt và review thay đổi.
6. Kiểm tra một job có image ghi đè `default:image` và xác nhận image đó cũng được ghim.

Khi hoàn thành, bạn có thể chọn và ghim image cho job lẫn service, đọc digest từ registry và cập nhật image theo quy trình có kiểm soát. Pipeline sẽ có đầu vào container ổn định hơn, đồng thời nhóm vẫn có thể nâng cấp runtime và bản vá một cách chủ động.
