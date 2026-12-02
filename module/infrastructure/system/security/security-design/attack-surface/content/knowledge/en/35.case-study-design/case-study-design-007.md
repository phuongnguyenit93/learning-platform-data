# Đánh dấu sensitive asset

## Mục tiêu

Sensitive asset là tài sản cần được bảo vệ ở mức cao hơn vì việc truy cập, tiết lộ, sửa đổi, mất tính sẵn sàng hoặc sử dụng sai mục đích có thể gây tác động đáng kể. Tài sản nhạy cảm không chỉ là dữ liệu cá nhân hay bí mật. Nó còn gồm credential, khóa mã hóa, danh tính đặc quyền, hệ thống điều khiển, cấu hình bảo mật, bản sao lưu, pipeline phát hành và dịch vụ có quyền truy cập vào nhiều tài sản khác.

Đánh dấu sensitive asset giúp nhóm nhận diện tài sản cần ưu tiên khi lập sơ đồ bề mặt tấn công, thiết kế case study, đánh giá đường tấn công và chọn biện pháp kiểm soát. Một nhãn có ích phải gắn với định danh tài sản, lý do phân loại, chủ sở hữu, phạm vi sử dụng và yêu cầu bảo vệ. Nếu chỉ gắn nhãn “sensitive” mà không mô tả tác động hoặc quyền liên quan, nhóm khó dùng nhãn để ra quyết định.

Sau bài học, người học có thể:

- Nhận diện dữ liệu, danh tính, bí mật và hạ tầng cần được đánh dấu nhạy cảm.
- Phân biệt mức nhạy cảm của tài sản với mức độ quan trọng về vận hành.
- Gắn nhãn nhất quán dựa trên tác động, luồng dữ liệu và quyền truy cập.
- Dùng nhãn để xác định ranh giới tin cậy, ưu tiên kiểm soát và xây dựng case study.
- Rà soát nhãn khi tài sản, mục đích sử dụng hoặc luồng dữ liệu thay đổi.

## 1. Tại sao cần đánh dấu sensitive asset?

Trong một hệ thống lớn, không phải mọi tài sản đều có cùng giá trị hoặc cùng hậu quả khi bị xâm phạm. Một bucket chứa dữ liệu công khai có thể có yêu cầu khác với kho lưu hồ sơ khách hàng; một máy chủ kiểm thử có thể ít quan trọng hơn hệ thống định danh; một service account có quyền phát hành phần mềm có thể trở thành điểm khởi đầu để tác động đến nhiều dịch vụ.

Nhãn nhạy cảm cung cấp ngữ cảnh để:

- Ưu tiên tài sản cần bảo vệ, giám sát và kiểm thử.
- Xác định đường tấn công dẫn đến dữ liệu, credential hoặc hệ thống có tác động cao.
- Đặt yêu cầu xác thực, phân quyền, mã hóa, logging, backup và kiểm soát thay đổi phù hợp.
- Phát hiện luồng dữ liệu đi qua vùng hoặc nhà cung cấp không được phê duyệt.
- Xác định phạm vi sự cố và thứ tự containment, khôi phục.
- Thiết kế case study có mục tiêu rõ ràng và tiêu chí đánh giá thực tế.

Đánh dấu không phải là kiểm soát bảo mật tự thân. Nhãn chỉ tạo giá trị khi được dùng trong policy, quy trình vận hành và công cụ quản lý tài sản.

## 2. Nhận diện các nhóm sensitive asset

Hãy tìm tài sản theo dữ liệu, danh tính, khả năng thực thi và vai trò trong kiến trúc. Một tài sản có thể thuộc nhiều nhóm.

| Nhóm tài sản | Ví dụ | Tác động nếu bị xâm phạm |
|---|---|---|
| Dữ liệu nhạy cảm | Hồ sơ khách hàng, dữ liệu thanh toán, thông tin nhân sự, dữ liệu định vị | Tiết lộ, sửa đổi, mất quyền riêng tư hoặc vi phạm nghĩa vụ |
| Bí mật và khóa | Password, API key, token, private key, khóa mã hóa | Chiếm quyền truy cập, giả mạo hoặc giải mã dữ liệu |
| Danh tính đặc quyền | Tài khoản quản trị, service principal, break-glass account | Thay đổi cấu hình, tạo danh tính hoặc truy cập nhiều hệ thống |
| Hệ thống trọng yếu | Identity provider, payment service, control plane, backup platform | Gián đoạn dịch vụ hoặc mở rộng quyền kiểm soát |
| Tài sản phát hành | Source repository, CI runner, signing key, artifact registry | Phát hành mã hoặc artifact bị can thiệp |
| Cấu hình bảo mật | Firewall policy, IAM policy, KMS policy, security baseline | Làm suy yếu nhiều lớp kiểm soát cùng lúc |
| Bằng chứng và log | Audit log, incident evidence, forensic image | Mất khả năng điều tra hoặc làm sai lệch kết luận |
| Tài sản vật lý/OT | Thiết bị điều khiển, gateway công nghiệp, hệ thống giám sát | Tác động đến hoạt động vật lý và an toàn vận hành |

Không chỉ đánh dấu nơi lưu dữ liệu. Xác định cả bản sao, cache, queue, log, export, môi trường phân tích, bản backup và nơi dữ liệu được xử lý. Một tập dữ liệu có thể trở nên nhạy cảm khi kết hợp với dữ liệu khác, dù từng trường riêng lẻ không nhạy cảm.

## 3. Phân biệt sensitivity, criticality và exposure

Ba thuộc tính này liên quan nhưng không thay thế nhau:

- **Sensitivity (độ nhạy cảm):** mức tác động khi dữ liệu hoặc khả năng truy cập bị tiết lộ, sửa đổi hay sử dụng sai.
- **Criticality (mức độ trọng yếu):** mức tác động đến hoạt động nếu tài sản ngừng hoạt động hoặc không còn đáng tin cậy.
- **Exposure (mức phơi lộ):** mức độ tài sản có thể được tiếp cận từ Internet, đối tác, mạng nội bộ hoặc danh tính khác.

Ví dụ, kho backup có thể có sensitivity rất cao vì chứa bản sao dữ liệu, criticality cao vì cần cho khôi phục, nhưng exposure thấp nếu được cô lập. Một API công khai có thể có exposure cao nhưng chỉ trả dữ liệu công khai; nó vẫn cần bảo vệ chống lạm dụng tài nguyên, dù sensitivity của dữ liệu thấp. Một service account có thể không chứa dữ liệu nhưng có criticality cao do quyền triển khai.

Không gộp ba thuộc tính thành một nhãn duy nhất. Ghi riêng để policy có thể quyết định chính xác hơn. Khi đánh giá đường tấn công, kết hợp sensitivity của đích, quyền của danh tính, exposure của điểm vào và khả năng di chuyển ngang.

## 4. Xây dựng thang phân loại

Tổ chức nên định nghĩa thang phân loại ngắn, dễ hiểu và có tiêu chí áp dụng thống nhất. Ví dụ:

| Mức | Diễn giải | Ví dụ minh họa |
|---|---|---|
| Public | Được phép công khai; việc tiết lộ không gây tác động đáng kể | Tài liệu marketing đã xuất bản |
| Internal | Chỉ dùng trong tổ chức; tiết lộ có thể gây bất tiện hoặc lộ thông tin vận hành | Sơ đồ hệ thống nội bộ không chứa bí mật |
| Confidential | Tiết lộ hoặc sửa đổi có thể gây thiệt hại đáng kể | Hợp đồng, dữ liệu khách hàng, cấu hình dịch vụ |
| Restricted | Tác động rất cao; cần quyền truy cập và giám sát nghiêm ngặt | Private key, credential quản trị, dữ liệu định danh đặc biệt |

Tên mức và tiêu chí phải phù hợp chính sách thực tế. Không tự gán mức pháp lý cho dữ liệu khi chưa có căn cứ. Nếu tài sản có nhiều loại dữ liệu, áp dụng yêu cầu cao nhất phù hợp với nội dung thực tế hoặc tách vùng lưu trữ để áp dụng policy riêng.

Đối với hạ tầng, dùng thêm nhãn criticality và exposure. Ví dụ, một máy chủ xử lý dữ liệu Restricted có thể mang `sensitivity=restricted`, `criticality=high` và `exposure=internal`. Nhãn phải mô tả trạng thái hiện tại và có ngày đánh giá để tránh thông tin cũ.

## 5. Quy trình đánh dấu tài sản

Thực hiện theo một quy trình có thể lặp lại:

1. **Xác định tài sản:** dùng inventory, cloud account, repository, data catalog, identity provider, network map và danh sách tích hợp.
2. **Xác định nội dung và chức năng:** tài sản lưu, xử lý, truyền hoặc kiểm soát dữ liệu và quyền gì?
3. **Phân tích tác động:** điều gì xảy ra nếu bị tiết lộ, sửa đổi, xóa, chiếm quyền hoặc ngừng hoạt động?
4. **Truy vết luồng:** dữ liệu đến từ đâu, đi qua service nào, được lưu ở đâu và chia sẻ với ai?
5. **Đánh giá quyền:** danh tính nào có thể đọc, ghi, quản trị, xuất dữ liệu hoặc thay đổi policy?
6. **Gán nhãn:** chọn sensitivity, criticality, exposure và các thuộc tính nghiệp vụ phù hợp.
7. **Gán trách nhiệm:** xác định owner, người phân loại, người phê duyệt và thời điểm rà soát.
8. **Áp dụng policy:** liên kết nhãn với kiểm soát truy cập, mã hóa, logging, backup, retention và quy trình thay đổi.
9. **Xác minh:** kiểm tra nhãn hiển thị đúng trong catalog và được các công cụ tiêu thụ.

Khi có nhiều nhóm cùng sở hữu dữ liệu hoặc dịch vụ, thống nhất người chịu trách nhiệm cuối cùng. Người vận hành có thể cung cấp thông tin kỹ thuật, nhưng chủ sở hữu dữ liệu hoặc nghiệp vụ cần xác nhận tác động và mục đích sử dụng.

## 6. Thiết kế metadata và nhãn

Nhãn nên có cấu trúc máy đọc được để policy và công cụ tự động sử dụng. Ví dụ minh họa:

```yaml
asset_id: data-platform.customer-profile
asset_type: data_store
owner: customer-platform
sensitivity: confidential
criticality: high
exposure: internal
contains:
  - customer_contact
  - account_reference
access:
  read_roles:
    - customer-service
    - fraud-analysis
  write_roles:
    - customer-platform-service
controls:
  encryption_at_rest: required
  encryption_in_transit: required
  audit_access: required
review:
  classified_at: 2026-11-28
  review_due: 2027-05-28
```

Đây là ví dụ cấu trúc, không phải schema bắt buộc cho mọi hệ thống. Chỉ lưu metadata cần thiết; không đưa dữ liệu thật, credential hoặc chi tiết có thể mở đường truy cập vào trường nhãn. Dùng giá trị được chuẩn hóa, kiểm tra tính hợp lệ và xác định cách xử lý khi trường bắt buộc bị thiếu.

Nhãn cần gắn với định danh ổn định như asset ID, resource ID hoặc repository ID. Tên hiển thị có thể thay đổi, nên không dùng tên thân thiện làm khóa duy nhất. Với tài sản tạm thời hoặc được tạo tự động, kế thừa nhãn từ template hoặc policy của workload và xác minh lại sau khi tạo.

## 7. Dùng nhãn trong thiết kế case study

Khi xây dựng case study về attack surface, nhãn giúp người học hiểu đâu là mục tiêu cần bảo vệ và vì sao một đường tấn công có mức độ nghiêm trọng khác nhau. Tác giả case study nên:

- Chọn một số sensitive asset có vai trò rõ trong kịch bản, chẳng hạn data store, identity provider, signing key hoặc backup.
- Ghi sensitivity, criticality và exposure riêng cho từng tài sản.
- Xác định chủ sở hữu, danh tính được phép truy cập và luồng dữ liệu liên quan.
- Vẽ ranh giới tin cậy giữa điểm vào, service trung gian và sensitive asset.
- Nêu rõ bằng chứng để người học có thể xác định tài sản nhạy cảm, thay vì chỉ tiết lộ nhãn trong đề bài.
- Xây dựng tiêu chí đánh giá: phát hiện đúng tài sản, lý giải tác động, truy vết đường truy cập và đề xuất kiểm soát phù hợp.

Không đưa bí mật thật hoặc dữ liệu cá nhân thật vào case study. Dùng dữ liệu giả lập, định danh tổng hợp và cấu hình đã loại bỏ thông tin nhạy cảm. Nếu case study dựa trên hệ thống thật, loại bỏ thông tin có thể nhận diện người dùng, tổ chức, endpoint hoặc credential.

## 8. Ví dụ: đánh dấu tài sản trong hệ thống thanh toán

Một nền tảng thanh toán có các tài sản: API nhận giao dịch, dịch vụ xử lý, kho hồ sơ khách hàng, cơ sở dữ liệu giao dịch, service account, signing key và pipeline phát hành. Nhóm phân loại như sau:

| Tài sản | Sensitivity | Criticality | Exposure | Lý do |
|---|---|---|---|---|
| API nhận giao dịch | Internal/Confidential theo dữ liệu | High | Internet | Điểm vào công khai, có thể kích hoạt giao dịch |
| Kho hồ sơ khách hàng | Confidential | High | Internal | Chứa dữ liệu liên hệ và tham chiếu tài khoản |
| Cơ sở dữ liệu giao dịch | Restricted | Critical | Internal | Ghi nhận giao dịch và trạng thái thanh toán |
| Service account triển khai | Restricted | Critical | Internal | Có quyền thay đổi workload production |
| Signing key | Restricted | Critical | Restricted | Có thể ký artifact hoặc thông điệp tin cậy |
| Pipeline phát hành | Internal | Critical | Internal | Có thể tạo và phân phối mã đến production |

Khi xây dựng case study, tác giả có thể tạo đường tấn công từ API công khai đến service xử lý, sau đó đến service account hoặc kho dữ liệu. Người học cần xác định rằng API có exposure cao, nhưng signing key và danh tính triển khai có thể tạo tác động rộng hơn nếu bị chiếm quyền. Bài tập yêu cầu truy vết quyền, xác định ranh giới tin cậy và đề xuất giảm quyền, tách secret, kiểm soát phát hành cùng logging.

## 9. Duy trì nhãn khi tài sản thay đổi

Phân loại tài sản không phải công việc làm một lần. Rà soát nhãn khi:

- Dữ liệu mới được thêm, kết hợp hoặc chuyển sang mục đích sử dụng khác.
- Service được mở ra Internet hoặc kết nối với đối tác.
- Danh tính nhận thêm quyền, token scope hoặc khả năng quản trị.
- Dữ liệu được sao chép sang cache, log, backup, analytics hoặc môi trường khác.
- Tài sản được chuyển chủ sở hữu, thay nhà cung cấp hoặc thay đổi kiến trúc.
- Có sự cố cho thấy mức nhạy cảm hoặc tác động đã bị đánh giá thấp.

Thiết lập chu kỳ rà soát theo mức nhạy cảm và tốc độ thay đổi. Tài sản Restricted hoặc Critical cần được rà soát thường xuyên hơn. Có thể tự động phát hiện drift qua cloud tag, data catalog, IAM policy và cấu hình pipeline; khi nhãn không khớp policy, tạo cảnh báo cho owner.

Khi hạ mức nhạy cảm, cần có bằng chứng dữ liệu đã được loại bỏ, ẩn danh hoặc thay đổi mục đích sử dụng theo quy định. Không hạ nhãn chỉ vì tài sản ít được truy cập hoặc đã chuyển sang một nhóm khác.

## 10. Áp dụng kiểm soát theo nhãn

Nhãn nên dẫn đến hành động cụ thể. Ví dụ:

| Thuộc tính | Kiểm soát có thể áp dụng |
|---|---|
| Sensitivity cao | Mã hóa, phân quyền chi tiết, masking, giới hạn export và audit truy cập |
| Criticality cao | Backup/restore được kiểm thử, giám sát sẵn sàng và quy trình thay đổi chặt |
| Exposure Internet | Bảo vệ biên, xác thực mạnh, rate limit, kiểm thử định kỳ và giám sát lưu lượng |
| Credential Restricted | Secret manager, rotation, quyền tối thiểu và hạn chế truy cập trực tiếp |
| Signing key Restricted | Hardware-backed protection khi phù hợp, dual control và audit ký |
| Evidence nhạy cảm | Lưu trữ bất biến, kiểm soát truy cập và chain of custody |

Policy cần có hành vi rõ khi nhãn thiếu, sai hoặc không hợp lệ. Với tài sản mới chưa được phân loại, có thể áp dụng mặc định thận trọng cho đến khi owner xác nhận. Tránh cho phép mọi người tự gắn nhãn thấp hơn để vượt qua kiểm soát.

## 11. Sai lầm thường gặp

- **Chỉ đánh dấu dữ liệu:** bỏ sót danh tính, khóa, pipeline và cấu hình có quyền rộng. Phân loại cả tài sản hỗ trợ và tài sản kiểm soát.
- **Gộp sensitivity với criticality:** không phân biệt thiệt hại do lộ dữ liệu với thiệt hại do ngừng dịch vụ. Ghi riêng từng thuộc tính.
- **Dùng nhãn quá chung:** “important” không chỉ ra yêu cầu bảo vệ. Dùng taxonomy và tiêu chí rõ ràng.
- **Không gắn owner:** không ai chịu trách nhiệm xác nhận và cập nhật nhãn. Gán owner kỹ thuật và chủ sở hữu nghiệp vụ.
- **Không truy vết bản sao:** dữ liệu nhạy cảm có thể xuất hiện trong log, cache và backup. Theo dõi toàn bộ vòng đời dữ liệu.
- **Tin nhãn do người dùng tự khai:** có thể sai hoặc bị hạ mức. Đối chiếu với nguồn dữ liệu và policy tự động.
- **Không rà soát khi exposure đổi:** tài sản nội bộ có thể trở thành public sau thay đổi mạng. Kích hoạt phân loại lại khi cấu hình thay đổi.
- **Đưa dữ liệu thật vào case study:** tạo thêm rủi ro tiết lộ. Dùng dữ liệu giả lập và loại bỏ định danh thật.

## 12. Checklist đánh dấu sensitive asset

- [ ] Xác định tài sản dữ liệu, danh tính, bí mật, hạ tầng và phát hành.
- [ ] Ghi định danh ổn định, loại tài sản và chủ sở hữu.
- [ ] Đánh giá tác động khi tiết lộ, sửa đổi, mất sẵn sàng hoặc bị chiếm quyền.
- [ ] Ghi riêng sensitivity, criticality và exposure.
- [ ] Truy vết dữ liệu, bản sao, consumer và quyền truy cập.
- [ ] Gán nhãn theo taxonomy đã được tổ chức phê duyệt.
- [ ] Liên kết nhãn với policy kiểm soát có thể thực thi.
- [ ] Xác minh nhãn trong inventory và công cụ quản lý.
- [ ] Dùng dữ liệu giả lập khi đưa tài sản vào case study.
- [ ] Rà soát nhãn khi dữ liệu, quyền, owner hoặc exposure thay đổi.

## Kết luận

Đánh dấu sensitive asset tạo ra ngữ cảnh cần thiết để ưu tiên bảo vệ những tài sản có tác động lớn. Nhãn hữu ích phải dựa trên nội dung, quyền, luồng dữ liệu và mức phơi lộ; phân biệt độ nhạy cảm với mức độ trọng yếu; có owner và được liên kết với policy cụ thể. Khi nhãn được duy trì theo thay đổi và dùng nhất quán trong case study, tổ chức có thể xác định đường tấn công đến tài sản quan trọng và chọn biện pháp giảm thiểu dựa trên tác động thực tế.
