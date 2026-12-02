# Release gate

## Mục tiêu

Release gate là tập hợp điều kiện bảo mật và vận hành mà một thay đổi phải đáp ứng trước khi được phát hành hoặc triển khai vào môi trường tiếp theo. Gate giúp tổ chức ngăn artifact hoặc cấu hình chưa đạt yêu cầu đi vào production, đồng thời tạo bằng chứng nhất quán về việc ai đã kiểm tra, kết quả nào được chấp nhận và ngoại lệ nào còn hiệu lực.

Một release gate tốt gắn chính sách với rủi ro của thay đổi. Thay đổi mã nguồn, dependency, container image, cấu hình cloud, danh tính, mạng hoặc dữ liệu có thể mở ra các đường tấn công khác nhau. Vì vậy, gate cần kiểm tra đúng phạm vi, dùng bằng chứng có thể xác minh và đưa ra kết quả rõ ràng: cho phép, yêu cầu xử lý hoặc chặn phát hành. Gate cũng phải có đường xử lý khi công cụ lỗi, dữ liệu thiếu hoặc cần ngoại lệ khẩn cấp.

Sau bài học, người học có thể:

- Xác định các điều kiện bảo mật cần đạt trước từng loại phát hành.
- Đặt gate ở các giai đoạn phù hợp của vòng đời phần mềm và hạ tầng.
- Thiết kế chính sách theo mức rủi ro, độ tin cậy của bằng chứng và phạm vi thay đổi.
- Xử lý kết quả pass, fail, warning và lỗi của hệ thống kiểm tra.
- Lưu vết quyết định, quản lý ngoại lệ và xác minh sau triển khai.

## 1. Vai trò của release gate

Trong vòng đời thay đổi, các nhóm tạo ra nhiều loại đầu ra: mã đã review, package, container image, manifest triển khai, module IaC và cấu hình runtime. Kiểm tra riêng lẻ không bảo đảm đầu ra cuối cùng đáp ứng chính sách. Ví dụ, mã có thể vượt qua kiểm thử nhưng image được build từ base image lỗi thời; cấu hình IaC có thể mở cổng quản trị; hoặc artifact đã được phê duyệt bị thay thế trước khi deploy.

Release gate đặt một điểm quyết định trước khi đầu ra được chuyển tiếp. Gate có ba nhiệm vụ:

1. **Ngăn rủi ro không chấp nhận được:** chặn thay đổi có lỗ hổng nghiêm trọng, nguồn gốc không xác minh, bí mật bị lộ hoặc cấu hình vi phạm chính sách.
2. **Bảo đảm bằng chứng:** lưu kết quả kiểm tra gắn với commit, artifact digest, cấu hình và môi trường cụ thể.
3. **Định tuyến quyết định:** chuyển cảnh báo đến chủ sở hữu, yêu cầu sửa hoặc đưa vào quy trình ngoại lệ có thẩm quyền.

Gate không thay thế secure development, review kiến trúc, kiểm thử chuyên sâu hay giám sát runtime. Nó là điểm thực thi chính sách dựa trên bằng chứng thu thập được trong các hoạt động đó.

## 2. Xác định phạm vi và điều kiện phát hành

Trước tiên, phân loại thay đổi theo loại tài sản và mức tác động. Một release có thể gồm một hoặc nhiều thành phần:

| Loại thay đổi | Điều kiện cần xem xét |
|---|---|
| Mã ứng dụng/API | Review, kiểm thử, phân tích tĩnh, kiểm thử bảo mật và quản lý bí mật |
| Dependency | Inventory/SBOM, advisory, nguồn gốc, chữ ký và policy phiên bản |
| Container/image | Base image, package, cấu hình user, quyền, digest và provenance |
| Hạ tầng/IaC | Phơi lộ mạng, quyền IAM, mã hóa, logging, secret và policy cloud |
| Danh tính | Quyền mới, phạm vi token, xác thực mạnh và vòng đời credential |
| Dữ liệu | Phân loại dữ liệu, luồng truyền, lưu giữ, mã hóa và quyền truy cập |
| Cấu hình runtime | Debug mode, endpoint quản trị, CORS, TLS, logging và feature flag |

Mỗi gate phải xác định rõ:

- **Đối tượng:** commit, pull request, artifact, image, release bundle hoặc thay đổi hạ tầng nào đang được kiểm tra.
- **Môi trường đích:** development, test, staging, production hoặc vùng triển khai cụ thể.
- **Chính sách:** tiêu chí pass/fail, mức độ nghiêm trọng, phạm vi miễn trừ và nguồn dữ liệu bắt buộc.
- **Chủ sở hữu:** nhóm chịu trách nhiệm sửa lỗi, người có quyền quyết định và người trực vận hành.
- **Thời điểm:** trước merge, trước tạo artifact, trước deploy hay trước mở traffic.

Tránh một gate chung không phân biệt loại thay đổi. Một thay đổi tài liệu có thể chỉ cần kiểm tra cơ bản, trong khi thay đổi quyền quản trị hoặc endpoint công khai cần đánh giá sâu hơn.

## 3. Thiết kế các lớp gate

Nên chia gate thành nhiều lớp để phát hiện vấn đề ở thời điểm sớm nhất có thể và xác minh lại artifact cuối cùng.

### Gate ở pull request hoặc change request

Kiểm tra review bắt buộc, trạng thái kiểm thử, secret scanning, phân tích tĩnh, policy dependency và các yêu cầu bảo mật theo loại thay đổi. Pull request cần chỉ ra những tệp hoặc tài nguyên nhạy cảm đã thay đổi, ai review và kết quả nào còn thiếu. Với thay đổi kiến trúc hoặc ranh giới tin cậy, yêu cầu phê duyệt của người có chuyên môn phù hợp.

### Gate khi build và đóng gói

Build từ nguồn đã xác định, khóa dependency, tạo SBOM, ghi lại công cụ và phiên bản, kiểm tra lỗ hổng, xác minh chữ ký/provenance và gắn metadata với artifact digest. Artifact phải bất biến sau khi đã được kiểm tra; nếu nội dung thay đổi, bằng chứng gate trước đó không còn áp dụng.

### Gate trước triển khai

Kiểm tra artifact chính xác sẽ được triển khai, cấu hình môi trường, quyền, network exposure, secret reference, policy cloud và trạng thái ngoại lệ. So sánh cấu hình dự kiến với trạng thái đã phê duyệt. Xác minh rằng release bundle chưa bị thay thế và các kết quả kiểm tra vẫn còn hiệu lực.

### Gate khi mở traffic hoặc hoàn tất rollout

Sau khi triển khai vào vùng kiểm soát, kiểm tra health, cấu hình thực tế, log, kết nối và các tín hiệu bảo mật. Chỉ mở rộng rollout khi điều kiện an toàn đạt yêu cầu. Với thay đổi có rủi ro cao, có thể triển khai canary hoặc theo từng vùng để giới hạn tác động.

## 4. Xác định tiêu chí pass, fail và warning

Tiêu chí cần đo được, có nguồn dữ liệu và gắn với mức rủi ro. Ví dụ:

| Kiểm tra | Pass | Fail hoặc cần chặn |
|---|---|---|
| Review | Đủ người review theo chính sách | Thiếu review bắt buộc hoặc tự phê duyệt trái quy định |
| Secret | Không phát hiện secret đang hoạt động trong phạm vi kiểm tra | Secret có khả năng sử dụng bị đưa vào mã hoặc artifact |
| Dependency | Thành phần được định danh, nguồn và rủi ro nằm trong ngưỡng | Thành phần bị thu hồi, nguồn không xác minh hoặc lỗ hổng vượt ngưỡng chặn |
| Artifact | Digest và provenance hợp lệ, khớp nguồn build | Artifact không khớp digest hoặc thiếu bằng chứng bắt buộc |
| IaC/network | Không có cấu hình phơi lộ trái chính sách | Mở dịch vụ quản trị công khai hoặc tạo đường truy cập ngoài dự kiến |
| Identity | Quyền theo nguyên tắc tối thiểu | Cấp quyền đặc quyền không có phê duyệt hoặc không có lý do |
| Logging | Sự kiện bảo mật cần thiết được ghi nhận | Tắt audit log hoặc mất khả năng truy vết bắt buộc |

Không dùng một ngưỡng severity duy nhất cho mọi hệ thống. Chính sách cần tính đến khả năng khai thác, mức phơi lộ, khả năng tiếp cận, quyền, dữ liệu và phạm vi ảnh hưởng. Một lỗi có thể được cảnh báo ở môi trường thử nghiệm nhưng phải chặn ở production. Ngược lại, thiếu dữ liệu kiểm tra bắt buộc không nên tự động được xem là pass.

Phân biệt rõ ba kết quả:

- **Pass:** mọi điều kiện bắt buộc đã có bằng chứng đạt yêu cầu.
- **Fail:** có vi phạm chính sách hoặc rủi ro vượt ngưỡng; release bị chặn cho đến khi xử lý hoặc có quyết định ngoại lệ hợp lệ.
- **Warning:** vấn đề chưa vượt ngưỡng chặn nhưng cần chủ sở hữu xác nhận, theo dõi hoặc khắc phục theo thời hạn.

Warning phải có người nhận và thời hạn. Nếu không, cảnh báo sẽ tích tụ và trở thành một con đường bỏ qua gate.

## 5. Kiến trúc thực thi và luồng quyết định

Một pipeline có thể triển khai gate theo luồng sau:

```mermaid
flowchart TD
    A[Change request / source] --> B[Review và kiểm tra sớm]
    B --> C[Build artifact bất biến]
    C --> D[SBOM, scan, provenance, policy]
    D --> E{Gate phát hành}
    E -->|Pass| F[Đưa vào staging]
    E -->|Warning| G[Chủ sở hữu xác nhận và theo dõi]
    E -->|Fail| H[Chặn và tạo công việc khắc phục]
    G --> I[Đánh giá lại]
    I --> E
    H --> J[Sửa đổi hoặc ngoại lệ được phê duyệt]
    J --> E
    F --> K[Pre-deploy policy và xác minh digest]
    K --> L[Canary / rollout có kiểm soát]
    L --> M[Kiểm tra runtime và mở rộng]
    M --> N[Audit trail và giám sát liên tục]
```

Gate nên nhận kết quả từ các công cụ qua giao diện và định dạng ổn định. Mỗi kết quả cần ghi định danh artifact, phiên bản công cụ, thời điểm, phạm vi quét, policy version và bằng chứng. Điều này giúp nhóm biết kết quả có áp dụng cho artifact hiện tại hay không.

Nếu hệ thống kiểm tra không hoạt động, quyết định cần dựa trên mức quan trọng của kiểm tra. Với kiểm tra bảo vệ ranh giới quan trọng như xác minh chữ ký artifact hoặc kiểm tra quyền quản trị, mặc định nên fail closed: không phát hành cho đến khi có bằng chứng. Với kiểm tra thông tin không mang tính chặn, tổ chức có thể cho phép tiếp tục có kiểm soát nhưng phải ghi rõ sự cố, người chịu trách nhiệm và thời hạn khôi phục. Không để timeout hoặc lỗi kết nối bị chuyển thành trạng thái pass.

## 6. Bảo đảm tính toàn vẹn của bằng chứng

Release gate chỉ đáng tin khi bằng chứng gắn với đúng thay đổi. Hãy liên kết:

- Commit hoặc revision nguồn đã được review.
- Build ID, toolchain và cấu hình build.
- Artifact digest và chữ ký.
- SBOM và kết quả quét tương ứng với digest.
- Policy version và kết quả từng điều kiện.
- Môi trường, cấu hình và kế hoạch rollout.
- Người phê duyệt, ngoại lệ và thời hạn liên quan.

Không tái sử dụng kết quả quét cũ sau khi artifact thay đổi. Nếu dependency được cập nhật, image được rebuild hoặc cấu hình deploy đổi, cần chạy lại những kiểm tra bị ảnh hưởng. Cũng cần giới hạn quyền sửa pipeline và policy; nếu một người có thể sửa mã, tắt gate và phát hành mà không có review độc lập, gate có thể bị vô hiệu hóa.

Lưu bằng chứng theo thời hạn phù hợp với yêu cầu vận hành và kiểm toán. Kiểm soát quyền truy cập để người có quyền phát hành không thể tùy ý xóa hoặc sửa lịch sử quyết định. Đồng bộ thời gian giữa các hệ thống để có thể tái dựng chuỗi sự kiện.

## 7. Quản lý ngoại lệ trong release gate

Một release bị fail có thể cần ngoại lệ khi rủi ro còn lại được đánh giá và chấp nhận bởi đúng cấp thẩm quyền. Ngoại lệ phải chỉ rõ artifact, môi trường, điều kiện bị miễn, lý do, rủi ro, biện pháp bù trừ, người phê duyệt và ngày hết hạn. Gate cần kiểm tra trạng thái ngoại lệ tự động và xác minh rằng nó bao phủ đúng digest hoặc phạm vi release.

Không chấp nhận một cờ bỏ qua chung như `skip-security=true` mà không có định danh ngoại lệ. Không để người đề xuất thay đổi tự phê duyệt. Không kéo dài ngoại lệ chỉ vì release đã được lên lịch. Nếu điều kiện rủi ro thay đổi hoặc ngoại lệ hết hạn, gate phải chặn hoặc chuyển sang quy trình khẩn theo chính sách.

Mọi lần sử dụng ngoại lệ cần được ghi nhận trong audit trail. Theo dõi số lần bỏ qua, loại kiểm tra thường xuyên bị miễn và nhóm có tỷ lệ ngoại lệ cao để tìm nguyên nhân gốc, chẳng hạn policy không phù hợp, công cụ tạo false positive hoặc quy trình phát triển thiếu bước kiểm tra sớm.

## 8. Rollout, rollback và xác minh sau phát hành

Pass gate trước deploy không bảo đảm hệ thống sẽ an toàn trong runtime. Cấu hình thực tế có thể khác dự kiến, dependency có thể được nạp khác nhau hoặc dịch vụ bên ngoài có thể không hoạt động như kiểm thử. Vì vậy, release gate nên gắn với kế hoạch rollout và tiêu chí rollback.

Trước phát hành, xác định tín hiệu cần theo dõi: lỗi ứng dụng, thay đổi quyền, kết nối bất thường, cảnh báo WAF, lỗi xác thực, log audit và chỉ số sức khỏe. Định nghĩa ngưỡng dừng rollout, người có quyền quyết định và cách khôi phục phiên bản trước. Với thay đổi ranh giới mạng hoặc danh tính, kiểm tra lại quyền và kết nối sau triển khai.

Sau khi rollout, xác minh digest thực tế, cấu hình runtime, logging và các biện pháp bảo vệ. Nếu phát hiện drift hoặc dấu hiệu xâm nhập, dừng mở rộng, cô lập phạm vi ảnh hưởng và kích hoạt quy trình ứng phó phù hợp. Rollback không tự động giải quyết mọi vấn đề: nếu phiên bản cũ cũng có lỗ hổng hoặc migration dữ liệu không tương thích, cần phương án khôi phục đã được kiểm thử.

## 9. Ví dụ: release thay đổi cấu hình cloud

Một nhóm chuẩn bị phát hành phiên bản mới của API. Cùng release đó, IaC mở một cổng quản trị để hỗ trợ chẩn đoán và cấp quyền đọc rộng cho service account. Kiểm thử chức năng đều pass, nhưng gate IaC phát hiện cổng quản trị có thể truy cập từ Internet và quyền mới vượt chính sách tối thiểu.

Gate chặn release trước khi deploy production và cung cấp bằng chứng về rule mạng, principal, quyền mới cùng dòng cấu hình tạo ra chúng. Nhóm sửa IaC để chỉ cho phép truy cập từ mạng quản trị, giới hạn quyền service account và bổ sung logging. Sau đó, pipeline tạo artifact/cấu hình mới, chạy lại policy, xác minh digest và kiểm tra truy cập từ cả vùng được phép lẫn vùng không được phép.

Khi mọi điều kiện pass, release được đưa vào canary. Hệ thống kiểm tra log và cấu hình runtime trước khi mở rộng. Ví dụ này cho thấy release gate có thể ngăn một thay đổi nguy hiểm dù mã ứng dụng và kiểm thử chức năng không có lỗi.

## 10. Chỉ số đánh giá

Theo dõi hiệu quả gate bằng các chỉ số sau:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ release có đủ bằng chứng | Mức bao phủ của các kiểm tra bắt buộc |
| Tỷ lệ bị chặn theo nguyên nhân | Nhận diện loại lỗi hoặc policy thường xuyên vi phạm |
| Thời gian từ fail đến pass | Đo tốc độ khắc phục và mức ma sát của gate |
| Tỷ lệ warning quá hạn | Đánh giá khả năng theo dõi vấn đề chưa chặn |
| Số lần bypass/ngoại lệ | Phát hiện policy bị né tránh hoặc chưa phù hợp |
| Tỷ lệ artifact khớp digest | Đo tính toàn vẹn giữa artifact được kiểm tra và triển khai |
| Sự cố sau phát hành | Đánh giá liệu gate có bỏ sót rủi ro thực tế |

Không tối ưu gate bằng cách giảm số lần chặn hoặc làm mọi release pass nhanh hơn. Cần kiểm tra chất lượng phát hiện, false positive, lỗi bị bỏ qua và sự cố sau phát hành. Một gate chặn nhiều nhưng không giải thích được lý do có thể khiến nhóm tìm cách tắt nó; một gate luôn pass có thể đang thiếu dữ liệu hoặc tiêu chí.

## 11. Lỗi thiết kế thường gặp

- **Gate chỉ chạy ở cuối pipeline:** lỗi được phát hiện muộn, tốn thời gian sửa. Đưa kiểm tra phù hợp về pull request và build.
- **Không gắn kết quả với artifact:** kết quả của bản build cũ bị dùng cho bản mới. Dùng digest và build ID bất biến.
- **Mọi cảnh báo đều là blocker:** tạo ma sát và khuyến khích bypass. Phân loại theo rủi ro và quy định rõ warning.
- **Lỗi công cụ được coi là pass:** tạo đường bỏ qua khi scanner hoặc policy engine gặp sự cố. Quy định fail behavior theo mức quan trọng.
- **Gate có thể bị tắt bởi người phát hành:** làm mất tính độc lập. Giới hạn quyền thay đổi policy và yêu cầu review.
- **Ngoại lệ không có phạm vi hoặc hết hạn:** cho phép miễn trừ lan rộng. Liên kết ngoại lệ với release cụ thể và ngày hết hạn.
- **Không kiểm tra runtime:** bỏ sót drift sau deploy. Xác minh cấu hình thực tế và theo dõi canary.
- **Không có rollback khả thi:** khiến nhóm khó dừng khi tín hiệu xấu. Chuẩn bị và thử kế hoạch khôi phục trước release.

## 12. Checklist thiết kế release gate

- [ ] Phân loại loại thay đổi, tài sản và môi trường đích.
- [ ] Xác định điều kiện pass, fail, warning và nguồn bằng chứng cho từng điều kiện.
- [ ] Đặt kiểm tra ở pull request, build, trước deploy và sau rollout khi phù hợp.
- [ ] Gắn mọi kết quả với commit, artifact digest, cấu hình và phiên bản policy.
- [ ] Xác định cách xử lý khi công cụ lỗi, timeout hoặc thiếu dữ liệu.
- [ ] Giới hạn quyền thay đổi pipeline, policy và quyết định bypass.
- [ ] Yêu cầu ngoại lệ có phạm vi, người phê duyệt, biện pháp bù trừ và ngày hết hạn.
- [ ] Xác minh artifact và cấu hình thực tế trước khi mở traffic.
- [ ] Có tiêu chí dừng rollout, rollback và người chịu trách nhiệm.
- [ ] Theo dõi warning, bypass, thời gian khắc phục và sự cố sau phát hành.

## Kết luận

Release gate biến yêu cầu bảo mật thành điều kiện có thể kiểm tra trước khi thay đổi đi vào môi trường quan trọng. Gate hiệu quả cần phân loại theo rủi ro, xác minh đúng artifact và cấu hình, xử lý minh bạch các kết quả, bảo vệ bằng chứng và nối quyết định phát hành với rollout, giám sát cùng rollback. Khi mỗi lần pass hoặc bypass đều có căn cứ và chủ sở hữu, tổ chức có thể phát hành nhanh mà vẫn kiểm soát được thay đổi trên bề mặt tấn công.
