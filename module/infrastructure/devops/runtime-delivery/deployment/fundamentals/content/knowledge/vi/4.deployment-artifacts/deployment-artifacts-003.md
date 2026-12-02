# Xây dựng một lần và chuyển cùng gói qua các môi trường

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai là quá trình đưa một phiên bản ứng dụng cùng cấu hình và các thành phần cần thiết vào môi trường đích, sau đó xác minh dịch vụ hoạt động đúng. Một nguyên tắc quan trọng để quy trình này đáng tin cậy là **build một lần, sau đó promote chính artifact đó qua các môi trường**.

Nguyên tắc này có nghĩa là pipeline tạo ra một gói triển khai xác định từ một phiên bản mã nguồn; gói được kiểm thử và lần lượt đưa qua các môi trường phát triển, kiểm thử, staging rồi production. Khi chuyển môi trường, nhóm thay đổi cấu hình và quyền truy cập phù hợp với môi trường đích, nhưng giữ nguyên nội dung artifact. Nhờ vậy, phiên bản chạy ở production chính là artifact đã được kiểm tra ở các bước trước, thay vì một gói mới được build lại ở thời điểm phát hành.

Bài học tập trung vào cách tổ chức quy trình build và promotion, cách nhận diện artifact bất biến, cách quản lý cấu hình riêng theo môi trường, bằng chứng về nguồn gốc gói triển khai và những kiểm tra cần có trước khi promote.

Sau bài học này, người học có thể:

- Phân biệt build, đóng gói, triển khai và promotion giữa các môi trường.
- Giải thích vì sao nên build một lần và sử dụng cùng artifact cho toàn bộ vòng đời phát hành.
- Nhận diện artifact bằng phiên bản và digest thay vì chỉ dựa vào tag có thể thay đổi.
- Quản lý cấu hình và secret theo môi trường mà không làm thay đổi artifact.
- Thiết kế các cổng kiểm tra, phê duyệt và xác minh khi promote.
- Truy vết một phiên bản production về commit, pipeline, dependency và kết quả kiểm thử đã tạo ra nó.

## 1. Phân biệt build, artifact, deployment và promotion

Các hoạt động này liên quan với nhau nhưng giải quyết những câu hỏi khác nhau.

| Hoạt động | Ý nghĩa | Kết quả hoặc bằng chứng |
|---|---|---|
| Build | Biến mã nguồn và các đầu vào build thành sản phẩm có thể phân phối | Binary, package, container image hoặc bundle |
| Đóng gói | Đưa ứng dụng và các thành phần cần thiết vào định dạng triển khai | Artifact có tên, phiên bản và định danh |
| Kiểm thử artifact | Kiểm tra chính gói sẽ được phát hành | Kết quả test, scan, chữ ký hoặc attestations |
| Deployment | Cài đặt hoặc khởi chạy artifact trong một môi trường | Workload, instance hoặc phiên bản đang chạy |
| Promotion | Cho phép cùng artifact đi đến môi trường hoặc giai đoạn phát hành tiếp theo | Bản ghi promotion, approval và deployment event |

Ví dụ, một commit tạo ra container image của dịch vụ thanh toán. Pipeline build image, gắn phiên bản 3.8.0 và lưu image vào registry. Image được kiểm thử trong môi trường integration, sau đó triển khai lên staging. Khi staging đạt yêu cầu, nhóm promote cùng image đó lên production.

Promotion không cần biên dịch lại mã nguồn. Nó thay đổi trạng thái phát hành của artifact: từ ứng viên đang được kiểm tra thành phiên bản được phép chạy ở môi trường tiếp theo. Quá trình triển khai vẫn phải cung cấp cấu hình và tài nguyên phù hợp với môi trường đích.

## 2. Vì sao nên build một lần?

Nếu mỗi môi trường tự build lại ứng dụng, các gói tạo ra có thể khác nhau dù cùng bắt đầu từ một commit. Khác biệt có thể đến từ dependency mới được tải, image nền đã thay đổi, phiên bản compiler, tham số build, timestamp, biến môi trường hoặc công cụ đóng gói.

Khi staging chạy gói A còn production chạy gói B, kết quả kiểm thử staging không còn là bằng chứng trực tiếp cho gói đang phục vụ người dùng. Nếu production phát sinh lỗi, đội ngũ cũng khó xác định lỗi đến từ thay đổi mã nguồn hay từ sự khác nhau giữa hai lần build.

Build một lần giải quyết vấn đề bằng cách giữ cố định đầu ra:

1. Chọn một commit hoặc revision nguồn cụ thể.
2. Build artifact trong pipeline có kiểm soát.
3. Kiểm thử và quét bảo mật chính artifact đó.
4. Lưu artifact vào kho có quản lý phiên bản.
5. Promote cùng artifact qua từng môi trường.
6. Ghi lại digest hoặc mã định danh để xác minh artifact được triển khai ở mỗi nơi.

| Build lại ở mỗi môi trường | Build một lần, promote cùng artifact |
|---|---|
| Có thể tạo ra nội dung khác nhau từ cùng commit | Dùng cùng nội dung artifact đã được kiểm tra |
| Kết quả staging không chắc áp dụng cho production | Kết quả kiểm thử gắn với đúng artifact được promote |
| Khó phân biệt lỗi mã nguồn với khác biệt build | Dễ truy vết nguồn gốc và so sánh lần triển khai |
| Có thể tải dependency hoặc image nền khác ở mỗi lần build | Đầu vào build được kiểm soát tại một thời điểm |
| Tốn thời gian build và tăng số biến số | Build một lần, các giai đoạn sau tập trung xác minh và triển khai |

Nguyên tắc này không yêu cầu mọi môi trường có cấu hình giống nhau. Nó yêu cầu phần artifact chứa ứng dụng phải giữ nguyên. Các giá trị phụ thuộc môi trường như endpoint, giới hạn tài nguyên, tên database hoặc secret được cấp riêng khi chạy.

## 3. Artifact bất biến và định danh chính xác

Một artifact bất biến là gói đã được tạo và lưu với nội dung không thay đổi. Nếu nội dung cần thay đổi, pipeline tạo artifact mới với định danh mới. Không ghi đè nội dung cũ dưới cùng một định danh phát hành.

Có thể nhận diện artifact bằng nhiều thông tin:

- **Tên và phiên bản:** ví dụ checkout-api 3.8.0, dễ đọc đối với con người.
- **Commit ID:** chỉ ra revision mã nguồn được dùng để build.
- **Build run ID:** chỉ ra lần chạy pipeline đã tạo artifact.
- **Digest hoặc checksum:** định danh dựa trên nội dung của artifact.
- **Chữ ký:** cho phép xác minh artifact được ký bởi danh tính hoặc quy trình tin cậy.
- **Build provenance:** mô tả nguồn, công cụ, tham số và môi trường build.
- **SBOM:** liệt kê các thành phần phần mềm và dependency có trong artifact.

Tag như 3.8.0 hoặc stable hữu ích khi đọc và tìm kiếm, nhưng tùy registry, tag có thể được di chuyển để trỏ đến nội dung khác. Vì vậy, khi cần chứng minh hai môi trường đang chạy cùng một image, nên đối chiếu digest.

Ví dụ:

~~~text
registry.example.com/checkout-api:3.8.0
registry.example.com/checkout-api@sha256:8a4d...c21f
~~~

Dòng đầu là tham chiếu qua tag. Dòng thứ hai là tham chiếu theo digest. Trong manifest triển khai, có thể dùng tag để hiển thị phiên bản và dùng digest làm định danh nội dung thực sự. Nếu registry hỗ trợ policy bất biến cho tag, nên bật policy đó cho các tag phát hành.

Với container image đa kiến trúc, digest có thể đại diện cho manifest list hoặc image index chứa nhiều image theo kiến trúc. Các node có thể tải manifest con tương ứng với kiến trúc của mình. Khi truy vết, cần lưu digest của index và thông tin image thực tế được chọn nếu việc điều tra yêu cầu mức chi tiết đó.

## 4. Luồng từ commit đến production

Một pipeline điển hình có thể chia thành hai phần: phần tạo artifact và phần promote artifact.

~~~mermaid
flowchart TD
    A["Commit được chấp nhận"] --> B["CI kiểm tra mã nguồn"]
    B --> C["Build artifact một lần"]
    C --> D["Gắn version và digest"]
    D --> E["Unit, integration và security scan"]
    E --> F["Lưu artifact và provenance"]
    F --> G["Deploy vào môi trường kiểm thử"]
    G --> H{"Kiểm tra đạt?"}
    H -->|Không| X["Dừng, sửa lỗi và tạo build mới"]
    H -->|Có| I["Promote cùng digest lên staging"]
    I --> J["Smoke test và kiểm tra chấp nhận"]
    J --> K{"Được phép phát hành?"}
    K -->|Không| Y["Giữ lại hoặc từ chối promotion"]
    K -->|Có| L["Promote cùng digest lên production"]
    L --> M["Rollout và xác minh sau phát hành"]
    M --> N["Ghi release record"]
~~~

Quy trình có thể được tổ chức theo các bước sau:

1. **Chọn nguồn.** Pipeline lấy một commit cụ thể, kiểm tra trạng thái repository và ghi lại commit ID.
2. **Kiểm tra trước build.** Chạy lint, unit test, kiểm tra dependency và các chính sách cần thiết.
3. **Build một lần.** Dùng toolchain, dependency và image nền đã khóa phiên bản. Pipeline tạo artifact từ đúng commit đã chọn.
4. **Định danh và lưu trữ.** Gắn version, tính digest, lưu vào artifact registry và tạo provenance.
5. **Kiểm tra artifact.** Chạy integration test, scan lỗ hổng, kiểm tra chữ ký và các bước xác minh phù hợp trên chính artifact vừa tạo.
6. **Deploy vào môi trường đầu tiên.** Dùng digest đã lưu và cấu hình của môi trường đó.
7. **Promote qua môi trường tiếp theo.** Nếu các cổng kiểm tra đạt yêu cầu, thay đổi trạng thái promotion và triển khai cùng digest ở môi trường tiếp theo.
8. **Phát hành production.** Thực hiện rollout theo chiến lược phù hợp, theo dõi health check, metric, log và các luồng nghiệp vụ.
9. **Lưu bằng chứng.** Ghi lại artifact digest, config revision, môi trường, thời điểm, approval và kết quả xác minh.

Nếu phát hiện lỗi trong artifact, nhóm sửa mã nguồn hoặc quy trình build rồi tạo artifact mới. Không nên sửa trực tiếp gói đã lưu hoặc thay thế nội dung bên dưới cùng digest/tag phát hành.

## 5. Tách artifact khỏi cấu hình môi trường

Cùng một artifact có thể chạy ở nhiều môi trường nhưng cần các giá trị cấu hình khác nhau. Ví dụ, checkout-api 3.8.0 dùng database của integration khi chạy integration, database staging khi chạy staging và database production khi chạy production.

Cấu hình có thể bao gồm:

- Endpoint của database, message broker và dịch vụ bên ngoài.
- Tên bucket, namespace, topic hoặc queue.
- Timeout, connection pool, giới hạn retry và cache.
- Số replica, CPU, memory và autoscaling policy.
- Feature flag và các tùy chọn runtime.
- Tham chiếu đến secret và chứng thư.
- Policy mạng, TLS và quyền truy cập.

Các giá trị này cần được cấp từ cấu hình theo môi trường hoặc hệ thống quản lý cấu hình tại thời điểm triển khai/chạy. Không nhúng endpoint production, mật khẩu hoặc token vào artifact.

| Thành phần | Có giữ nguyên giữa các môi trường? | Cách quản lý |
|---|---|---|
| Binary hoặc container image | Có | Dùng cùng digest |
| Dependency đã đóng gói | Có | Được cố định trong artifact |
| File cấu hình mặc định không nhạy cảm | Thường có | Đóng gói nếu là giá trị mặc định an toàn |
| Endpoint dịch vụ | Có thể khác | Cấu hình theo môi trường |
| Secret và credential | Khác theo môi trường | Secret manager hoặc workload identity |
| Số replica và giới hạn tài nguyên | Có thể khác | Manifest hoặc policy theo môi trường |
| Feature flag | Có thể khác | Hệ thống quản lý flag, có version và audit |

Cần phân biệt cấu hình được đóng gói và cấu hình được cung cấp khi chạy. Giá trị mặc định có thể nằm trong artifact nếu không chứa bí mật và không phụ thuộc môi trường. Các giá trị thay đổi theo môi trường nên được inject qua biến môi trường, file cấu hình được mount, tham chiếu secret hoặc API cấu hình.

Một thay đổi cấu hình có thể ảnh hưởng hành vi ứng dụng tương tự thay đổi mã nguồn. Do đó, cấu hình nên có version, review, kiểm tra và release record riêng. Build một lần không có nghĩa cấu hình không cần kiểm soát.

## 6. Quản lý artifact registry và quyền promotion

Artifact registry là nơi lưu trữ các gói đã build để pipeline và môi trường triển khai có thể truy xuất. Một registry tốt cần hỗ trợ định danh phiên bản, digest, quyền truy cập, chính sách retention và khả năng truy vết.

Các nguyên tắc quản lý:

- **Không ghi đè artifact phát hành.** Mỗi nội dung mới cần digest và phiên bản mới.
- **Tách quyền ghi và quyền đọc.** Pipeline build có quyền publish; môi trường triển khai chỉ cần quyền pull đúng artifact được phê duyệt.
- **Giới hạn quyền promotion.** Không phải mọi người hoặc pipeline đều được promote vào production.
- **Lưu metadata.** Gắn commit, build ID, thời gian, toolchain, SBOM và provenance.
- **Kiểm soát retention.** Giữ các artifact đang chạy và những phiên bản cần thiết cho rollback theo chính sách.
- **Bảo vệ chuỗi cung ứng.** Xác minh chữ ký và nguồn gốc trước khi triển khai.
- **Đồng bộ registry có kiểm chứng.** Nếu sao chép artifact giữa registry hoặc region, kiểm tra digest sau khi sao chép.

Promotion có thể được thực hiện bằng cách cập nhật một release manifest hoặc metadata chỉ đến digest đã được phê duyệt. Một số nền tảng sao chép artifact sang registry riêng của môi trường đích; khi đó nội dung phải được xác minh giữ nguyên digest. Việc đổi hostname registry không phải là build lại artifact nếu nội dung được sao chép nguyên vẹn.

## 7. Cổng kiểm tra trước mỗi lần promotion

Promotion cần dựa trên bằng chứng. Cổng kiểm tra ở mỗi môi trường có thể khác nhau vì mục tiêu kiểm chứng cũng khác nhau.

| Cổng kiểm tra | Ví dụ điều kiện | Bằng chứng |
|---|---|---|
| Nguồn và build | Commit được chấp nhận, build thành công, dependency được khóa | Commit ID, build run ID, provenance |
| Chất lượng | Unit test, integration test và kiểm tra contract đạt | Test report |
| Bảo mật | Không có lỗ hổng vượt ngưỡng, artifact có chữ ký hợp lệ | Scan report, signature verification |
| Artifact identity | Digest triển khai trùng digest đã kiểm tra | Registry metadata và deployment record |
| Môi trường | Hạ tầng, quyền và cấu hình hợp lệ | Config revision, pre-deployment check |
| Chấp nhận nghiệp vụ | Luồng quan trọng hoạt động trên môi trường kiểm chứng | Smoke test, acceptance test |
| Phê duyệt | Người có thẩm quyền chấp thuận production | Approval record |
| Sức khỏe sau rollout | Error rate, latency và metric nghiệp vụ trong ngưỡng | Dashboard, alert và release verification |

Không phải mọi thay đổi đều cần cùng một quy trình phê duyệt. Tuy nhiên, cổng production cần rõ ràng về người hoặc vai trò chịu trách nhiệm, điều kiện đạt, điều kiện từ chối và bằng chứng lưu lại.

Một cổng kiểm tra không nên chỉ dựa vào việc pipeline trước đó có màu xanh. Nó cần xác minh artifact identity ở môi trường hiện tại. Nếu manifest vô tình trỏ đến tag mới hoặc digest khác, kết quả kiểm thử trước đó không còn áp dụng cho artifact đang được triển khai.

## 8. Ví dụ pipeline build một lần và promote cùng image

Đoạn YAML sau minh họa một pipeline khái niệm. Cú pháp thực tế phụ thuộc nền tảng CI/CD, nhưng điểm quan trọng là bước build chỉ tạo image một lần; các bước deploy nhận cùng biến digest.

~~~yaml
stages:
  - verify
  - build
  - test_artifact
  - deploy_integration
  - promote_staging
  - promote_production

variables:
  IMAGE_NAME: registry.example.com/checkout-api

verify_source:
  stage: verify
  script:
    - run-lint
    - run-unit-tests

build_image:
  stage: build
  script:
    - build-image --tag "$IMAGE_NAME:$COMMIT_SHA"
    - push-image "$IMAGE_NAME:$COMMIT_SHA"
    - resolve-digest "$IMAGE_NAME:$COMMIT_SHA" > image-digest.txt
  artifacts:
    paths:
      - image-digest.txt

test_artifact:
  stage: test_artifact
  needs:
    - build_image
  script:
    - verify-image-digest
    - run-integration-tests-on-image
    - scan-image

deploy_integration:
  stage: deploy_integration
  needs:
    - build_image
    - test_artifact
  script:
    - deploy --environment integration --image "$IMAGE_NAME@$IMAGE_DIGEST"

promote_staging:
  stage: promote_staging
  needs:
    - deploy_integration
  when: manual
  script:
    - verify-promotion-evidence
    - deploy --environment staging --image "$IMAGE_NAME@$IMAGE_DIGEST"

promote_production:
  stage: promote_production
  needs:
    - promote_staging
  when: manual
  script:
    - verify-approval-and-health
    - deploy --environment production --image "$IMAGE_NAME@$IMAGE_DIGEST"
~~~

Đây là pseudocode để thể hiện luồng, không phải cấu hình có thể chạy trực tiếp trên một CI provider cụ thể. Trong pipeline thực tế, cần truyền digest một cách an toàn giữa các job, kiểm tra digest đã được resolve, xác minh artifact có tồn tại trong registry và tránh lấy lại image qua tag có thể bị thay đổi.

Điểm cần chú ý là cả ba lệnh deploy đều dùng cùng IMAGE_DIGEST. Nếu staging và production nhận digest khác nhau, pipeline đã vi phạm mục tiêu promotion cùng artifact và cần dừng để điều tra.

## 9. Release manifest giúp truy vết promotion

Một release manifest ghi nhận mối quan hệ giữa nguồn, artifact, cấu hình và môi trường. Ví dụ:

~~~yaml
release:
  service: checkout-api
  version: "3.8.0"
  source:
    repository: example/checkout-api
    commit: "a91f2c7..."
  build:
    pipeline: checkout-api-ci
    run_id: "build-2841"
    toolchain: "builder-7.2"
  artifact:
    image: registry.example.com/checkout-api
    digest: "sha256:8a4d...c21f"
  verification:
    unit_tests: passed
    integration_tests: passed
    vulnerability_scan: passed
    signature: verified
  promotions:
    integration:
      status: deployed
      config_revision: "integration-42"
    staging:
      status: approved
      config_revision: "staging-68"
    production:
      status: pending
      config_revision: "production-91"
~~~

Manifest chỉ chứa metadata và tham chiếu cấu hình. Không đưa mật khẩu, private key hoặc token vào file này.

Release record có thể được bổ sung theo từng lần promotion thay vì sửa mất lịch sử. Ví dụ, khi staging được phê duyệt, hệ thống thêm sự kiện promotion với người phê duyệt, thời gian, digest và config revision. Khi production được triển khai, một sự kiện mới ghi lại rollout strategy, traffic shift và kết quả xác minh.

Nhờ đó, khi có sự cố, đội ngũ có thể trả lời:

- Production đang chạy digest nào?
- Digest đó được tạo từ commit và pipeline nào?
- Artifact đã qua những bài kiểm thử và scan nào?
- Staging đã kiểm tra cùng digest đó chưa?
- Cấu hình nào được áp dụng ở production?
- Ai hoặc quy trình nào đã phê duyệt promotion?
- Có thể khôi phục về digest trước đó và cấu hình tương thích nào?

## 10. Kiểm soát thay đổi dữ liệu khi promote cùng artifact

Build một lần giúp giữ nguyên mã ứng dụng, nhưng không tự giải quyết tính tương thích của database schema và dữ liệu. Migration thường được quản lý như một phần của release, có version và thứ tự thực hiện rõ ràng.

Giả sử phiên bản 3.8.0 cần thêm cột discount_code vào bảng orders. Nếu migration chỉ thêm cột và giữ nguyên cột cũ, phiên bản ứng dụng trước đó có thể tiếp tục hoạt động. Nhóm có thể triển khai migration tương thích, promote artifact mới qua staging, xác minh, rồi production. Sau khi phiên bản mới ổn định và không còn ứng dụng cũ phụ thuộc vào cấu trúc trước, một release sau mới loại bỏ cột cũ nếu cần.

Một số nguyên tắc:

- Thiết kế migration theo hướng tương thích giữa phiên bản cũ và mới trong giai đoạn chuyển tiếp.
- Không chạy migration phá hủy ở bước build; migration cần được thực hiện có kiểm soát ở môi trường đích.
- Ghi nhận migration version và kết quả thực hiện trong release record.
- Kiểm tra backup và khả năng restore trước thay đổi có rủi ro cao.
- Phân biệt rollback artifact với rollback dữ liệu. Khôi phục image cũ không tự hoàn tác dữ liệu đã thay đổi.
- Khi không thể rollback an toàn, chuẩn bị phương án roll-forward hoặc sửa tiến lên.

Cùng một artifact có thể được promote qua các môi trường, nhưng migration cần được áp dụng theo từng môi trường với trạng thái và dữ liệu riêng. Pipeline phải đảm bảo thứ tự phù hợp và tránh chạy lặp thao tác không idempotent.

## 11. Xác minh rằng các môi trường thực sự dùng cùng artifact

Không nên chỉ dựa vào tên version để kết luận artifact giống nhau. Cần kiểm tra digest ở từng điểm triển khai.

Một quy trình xác minh có thể thực hiện như sau:

1. Lấy digest do build job tạo và lưu trong release record.
2. Kiểm tra digest trong registry trước khi deploy.
3. Triển khai bằng tham chiếu digest thay vì tag động.
4. Sau deploy, đọc image reference hoặc metadata của workload đang chạy.
5. So sánh digest thực tế với digest trong release record.
6. Lặp lại bước kiểm tra tại staging và production.
7. Ghi kết quả cùng thời điểm, môi trường và deployment ID.

Với container platform, cần kiểm tra image được khai báo trong workload và image ID thực tế của container. Tùy runtime và nền tảng, image ID có thể hiển thị digest của manifest hoặc digest nội bộ tương ứng; cần hiểu định dạng của nền tảng trước khi so sánh.

Với package hoặc binary, có thể dùng checksum SHA-256 hoặc cơ chế ký và xác minh tương đương. Nếu artifact được giải nén, sửa file hoặc đóng gói lại sau khi kiểm thử, đó là một artifact khác và cần được kiểm tra lại.

## 12. Xử lý khi promotion thất bại

Promotion có thể thất bại vì nhiều nguyên nhân: môi trường không đủ tài nguyên, cấu hình sai, secret không truy cập được, migration lỗi, health check không đạt hoặc proxy không nhận cấu hình traffic.

Quy trình xử lý nên có các bước:

1. **Dừng promotion tiếp theo.** Không để pipeline tiếp tục đưa artifact đến môi trường có mức ảnh hưởng cao hơn.
2. **Xác định artifact và môi trường.** Ghi digest, deployment ID, config revision và giai đoạn đang lỗi.
3. **Phân loại lỗi.** Xác định lỗi thuộc artifact, cấu hình, quyền, hạ tầng, migration hay đường xử lý traffic.
4. **Bảo toàn bằng chứng.** Giữ log, event, scan report và trạng thái triển khai để điều tra.
5. **Chọn hành động.** Sửa cấu hình nếu artifact vẫn đúng; tạo artifact mới nếu lỗi nằm trong ứng dụng; rollback hoặc roll-forward nếu phiên bản đã ảnh hưởng production.
6. **Xác minh lại.** Kiểm tra digest, health check, luồng nghiệp vụ và dữ liệu sau hành động khắc phục.
7. **Ghi kết quả.** Lưu nguyên nhân đã xác minh, phạm vi ảnh hưởng và hành động phòng ngừa.

Nếu lỗi xuất hiện ở staging, artifact chưa nên được promote lên production. Nếu lỗi xảy ra sau khi production rollout một phần, cần dừng mở rộng traffic, đánh giá khả năng tương thích và phục hồi theo kế hoạch. Không sửa trực tiếp nội dung artifact đã phát hành để tiếp tục promotion.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Build lại image ở production | Artifact khác với gói đã kiểm thử | Promote cùng digest từ registry |
| Chỉ dùng tag có thể thay đổi | Tag có thể trỏ sang nội dung mới | Dùng digest để triển khai và xác minh |
| Sửa artifact sau khi scan | Kết quả scan không còn đại diện cho gói cuối | Tạo artifact mới và chạy lại kiểm tra |
| Đóng cứng endpoint production vào image | Cùng image khó dùng ở nhiều môi trường và dễ lộ thông tin | Externalize cấu hình |
| Đóng gói secret vào artifact | Secret khó luân chuyển và có thể bị lộ | Dùng secret manager hoặc workload identity |
| Không lưu build provenance | Khó xác định artifact được tạo ra như thế nào | Lưu commit, build ID, toolchain và dependency |
| Chỉ kiểm tra trạng thái pipeline | Có thể triển khai nhầm digest dù job trước thành công | Xác minh digest ở môi trường đích |
| Copy artifact giữa registry mà không kiểm tra | Nội dung có thể không được sao chép như dự kiến | Đối chiếu digest sau replication |
| Xóa artifact cũ quá sớm | Không thể rollback hoặc điều tra phiên bản đang chạy | Áp dụng retention policy phù hợp |
| Promote không có approval hoặc audit | Khó xác định trách nhiệm và lịch sử phát hành | Ghi approval và promotion event |

## 14. Checklist cho quy trình build once, promote many

### Trước khi build

- [ ] Commit nguồn được xác định và có thể truy vết.
- [ ] Dependency, compiler, runtime và image nền được khóa phiên bản phù hợp.
- [ ] Build pipeline có quyền và môi trường thực thi được kiểm soát.
- [ ] Không có secret hoặc cấu hình riêng của production trong mã nguồn/artifact.

### Sau khi build

- [ ] Artifact được tạo một lần và có version rõ ràng.
- [ ] Digest hoặc checksum được tính và lưu lại.
- [ ] Unit test, integration test và scan chạy trên artifact sẽ phát hành.
- [ ] Provenance, SBOM và chữ ký được lưu nếu quy trình yêu cầu.
- [ ] Artifact được lưu trong registry có policy chống ghi đè.

### Trước mỗi lần promotion

- [ ] Digest được lấy từ release record đã phê duyệt.
- [ ] Artifact tồn tại và có thể truy xuất từ môi trường đích.
- [ ] Cấu hình môi trường đã được review và có revision.
- [ ] Secret được tham chiếu an toàn và quyền truy cập đã được kiểm tra.
- [ ] Migration và khả năng tương thích dữ liệu đã được đánh giá.
- [ ] Các cổng test, scan, approval và health check đạt yêu cầu.

### Sau khi deploy

- [ ] Workload thực tế đang chạy đúng digest.
- [ ] Cấu hình thực tế khớp revision đã phê duyệt.
- [ ] Health check và smoke test đạt.
- [ ] Error rate, latency và chỉ số nghiệp vụ nằm trong ngưỡng.
- [ ] Release record lưu môi trường, digest, thời điểm, approval và kết quả.
- [ ] Có artifact trước đó và kế hoạch phục hồi phù hợp.

## 15. Kết luận

Build một lần và promote cùng artifact giúp kết quả kiểm thử gắn trực tiếp với gói được đưa vào production. Muốn áp dụng nguyên tắc này, nhóm cần tạo artifact bất biến, định danh bằng digest, lưu provenance, quản lý cấu hình và secret riêng theo môi trường, đồng thời đặt cổng kiểm tra và phê duyệt ở từng giai đoạn promotion.

Một lần phát hành có thể được xem là có thể truy vết khi đội ngũ xác định được artifact nào đang chạy, nó được tạo từ commit và pipeline nào, đã qua kiểm tra gì, được triển khai với cấu hình nào và ai đã cho phép promote. Khi cùng artifact được dùng xuyên suốt các môi trường và mọi thay đổi đi kèm đều có bằng chứng, quy trình triển khai trở nên nhất quán, dễ điều tra và an toàn hơn.
