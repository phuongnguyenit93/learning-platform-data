# Ghi nhận kết quả và bàn giao cho người vận hành

Một lần triển khai chỉ thực sự khép lại khi nhóm có thể chứng minh điều gì đã được thay đổi, xác nhận hệ thống đang ở trạng thái nào và bàn giao thông tin cần thiết cho người chịu trách nhiệm vận hành. Lệnh deploy trả về thành công chỉ cho biết một bước tự động đã hoàn tất. Nó không tự chứng minh ứng dụng hoạt động đúng, traffic đã chuyển đủ, dữ liệu tương thích hay người trực vận hành biết cách xử lý nếu có vấn đề.

**Ghi nhận kết quả triển khai** là việc lưu lại bằng chứng, trạng thái và các thay đổi đã xảy ra trong một lần phát hành. **Bàn giao vận hành** là việc chuyển thông tin, trách nhiệm theo dõi và hướng dẫn xử lý cho người hoặc nhóm tiếp nhận hệ thống sau triển khai. Hai hoạt động này cần được chuẩn bị ngay trong quy trình phát hành, không nên đợi đến khi xảy ra sự cố mới tổng hợp.

## 1. Vì sao cần ghi nhận và bàn giao sau triển khai?

Một bản ghi triển khai có thể được dùng bởi nhiều vai trò: kỹ sư phát hành cần xác nhận pipeline; người trực vận hành cần biết trạng thái và cách phản ứng; nhóm phát triển cần truy vết artifact và thay đổi; quản lý dịch vụ cần xác nhận tiêu chí phát hành; nhóm hỗ trợ cần biết liệu có thay đổi nào ảnh hưởng người dùng.

Ghi nhận và bàn giao đầy đủ giúp:

- **Truy vết:** xác định commit, artifact, cấu hình, môi trường và deployment revision đã tạo ra trạng thái hiện tại.
- **Xác minh:** lưu kết quả kiểm tra trước, trong và sau rollout, cùng thời điểm và nguồn bằng chứng.
- **Phát hiện bất thường:** so sánh metric, log, error rate và tín hiệu nghiệp vụ trước/sau triển khai.
- **Phối hợp:** người tiếp nhận biết ai thực hiện, ai chịu trách nhiệm, ai cần được liên hệ khi phát sinh vấn đề.
- **Khôi phục:** có thông tin cần thiết để dừng rollout, rollback hoặc thực hiện phương án khắc phục đã chuẩn bị.
- **Kiểm toán và cải tiến:** giữ lịch sử thay đổi, phê duyệt, ngoại lệ và bài học để cải thiện các lần phát hành tiếp theo.

Không cần biến mỗi lần deploy thành một báo cáo dài. Mục tiêu là lưu đúng dữ liệu có thể kiểm chứng, ở nơi người có trách nhiệm tìm được và theo cấu trúc nhất quán.

## 2. Nội dung tối thiểu của một bản ghi triển khai

Mỗi lần triển khai nên có một định danh duy nhất, chẳng hạn deployment ID hoặc release ID. Bản ghi này liên kết các bước trong pipeline và cho phép tìm lại bằng chứng liên quan.

Các trường thường cần có:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nhận diện | Deployment ID, tên dịch vụ, phiên bản release, môi trường và vùng triển khai |
| Nguồn thay đổi | Commit/tag, pull request hoặc change request, người yêu cầu và mục đích thay đổi |
| Artifact | Tên artifact, version, registry/repository, digest hoặc checksum đã triển khai |
| Cấu hình | Config revision, feature flag quan trọng và tham chiếu secret; không ghi giá trị bí mật |
| Thời gian | Thời điểm bắt đầu/kết thúc, thời lượng, cửa sổ bảo trì và các mốc rollout quan trọng |
| Thực hiện | Pipeline/run ID, công cụ hoặc workflow, người thực hiện và người phê duyệt theo quy trình |
| Phạm vi | Cluster, region, namespace, host group, tenant hoặc nhóm người dùng chịu tác động |
| Kết quả | Trạng thái, số lượng instance cập nhật thành công/thất bại, bước đã hoàn tất và ngoại lệ |
| Xác minh | Health check, smoke test, kiểm thử nghiệp vụ, metric và liên kết tới log/trace/dashboard |
| Khôi phục | Artifact/revision trước đó, rollback plan, trạng thái dữ liệu và điều kiện kích hoạt khôi phục |
| Bàn giao | Người/nhóm nhận, thời gian tiếp nhận, người liên hệ, thời gian theo dõi tăng cường và việc còn mở |

Một bản ghi cần phân biệt rõ giá trị thực tế với giá trị dự kiến. Ví dụ, không ghi “đã cập nhật toàn bộ” nếu chỉ có 8 trong 10 replica mới sẵn sàng. Không ghi “rollback sẵn sàng” nếu chưa xác định được artifact trước đó hoặc chưa kiểm tra tương thích dữ liệu.

## 3. Ghi nhận trạng thái theo từng giai đoạn

Trạng thái triển khai nên phản ánh tiến trình thực tế và kết quả cuối cùng. Có thể dùng các trạng thái như `Pending`, `In progress`, `Succeeded`, `Failed`, `Partially succeeded`, `Rolled back` hoặc `Cancelled`. Tên cụ thể tùy hệ thống, nhưng định nghĩa phải nhất quán.

Một luồng ghi nhận thường gồm:

1. **Trước khi triển khai:** ghi trạng thái ban đầu, artifact/config dự kiến, phê duyệt, điều kiện dừng và bằng chứng pre-deployment checks.
2. **Trong rollout:** ghi thời điểm từng phase, tỷ lệ hoặc số replica đã cập nhật, kết quả health check, lỗi và quyết định tiếp tục/dừng.
3. **Sau rollout:** ghi digest/revision thực tế, số instance sẵn sàng, kết quả smoke test, metric quan sát và thời điểm bắt đầu theo dõi sau phát hành.
4. **Kết thúc:** ghi trạng thái cuối, ngoại lệ, việc còn mở, người nhận bàn giao và liên kết tới tài liệu hỗ trợ.

Nếu rollout thất bại giữa chừng, bản ghi cần giữ trạng thái một phần và mô tả hệ thống đang chạy hỗn hợp phiên bản nào. Khi rollback, hãy tạo sự kiện hoặc deployment record cho hành động khôi phục, liên kết với lần triển khai gây lỗi và ghi rõ trạng thái sau khôi phục.

Ví dụ, rollout cập nhật 10 replica nhưng chỉ 7 replica đạt readiness, 3 replica còn lại bị lỗi pull image. Kết quả cần ghi `Partially succeeded` hoặc trạng thái tương đương, chỉ ra 7 replica đã cập nhật, 3 replica chưa cập nhật và phiên bản thực tế đang tồn tại. Việc pipeline kết thúc với mã lỗi không đủ để mô tả trạng thái của hệ thống.

## 4. Bằng chứng xác minh sau triển khai

Kết quả xác minh nên gắn với tiêu chí đã xác định trước khi phát hành. Một kiểm tra chỉ có giá trị khi biết nó đo điều gì, chạy ở đâu, vào lúc nào và kết quả mong đợi là gì.

Các nhóm bằng chứng thường gồm:

- **Trạng thái nền tảng:** workload đã được tạo, instance/Pod ở trạng thái mong muốn, không có restart bất thường và tài nguyên nằm trong giới hạn.
- **Health và readiness:** endpoint health trả kết quả hợp lệ; instance mới chỉ nhận traffic khi sẵn sàng.
- **Smoke test:** các luồng quan trọng như đăng nhập, đọc dữ liệu hoặc tạo một đối tượng thử nghiệm hoạt động theo kịch bản an toàn.
- **Kiểm thử nghiệp vụ:** các thao tác chính tạo ra kết quả đúng, dữ liệu được ghi nhận và các tích hợp liên quan phản hồi phù hợp.
- **Metric:** request rate, latency, error rate, saturation, queue lag hoặc chỉ số nghiệp vụ không vượt ngưỡng đã đặt.
- **Log và trace:** không xuất hiện lỗi mới có mức độ nghiêm trọng, trace thể hiện request đi qua các thành phần dự kiến.
- **Kiểm tra dữ liệu:** migration hoàn tất, schema tương thích, số lượng bản ghi hoặc invariant quan trọng được xác nhận khi thay đổi có tác động dữ liệu.

Ví dụ một bảng xác minh:

| Kiểm tra | Điều kiện đạt | Bằng chứng cần lưu |
|---|---|---|
| Replica readiness | 10/10 replica sẵn sàng | Trạng thái workload và thời điểm kiểm tra |
| Smoke test API | Các endpoint trọng yếu trả kết quả mong đợi | Test run ID và kết quả từng case |
| Error rate | Không vượt ngưỡng release đã đặt | Dashboard/metric query trong cửa sổ quan sát |
| Latency | P95 trong giới hạn dịch vụ | Dashboard và khoảng thời gian đo |
| Migration | Phiên bản schema và invariant đúng | Migration run ID, log và kết quả validation |
| Background jobs | Job quan trọng chạy và hoàn tất đúng | Execution ID và trạng thái job |

Không nên chỉ chụp một ảnh dashboard tại một thời điểm rồi kết luận hệ thống ổn định. Cần quan sát trong khoảng thời gian phù hợp với lưu lượng và đặc tính của dịch vụ. Nếu lưu lượng thấp hoặc có job chạy theo lịch, thời gian xác minh cần bao phủ được tín hiệu có ý nghĩa.

## 5. Phân biệt trạng thái kỹ thuật và kết quả nghiệp vụ

Một deployment có thể thành công về mặt kỹ thuật nhưng không đạt kết quả nghiệp vụ. Ví dụ, Pod đã chạy và readiness trả `200`, nhưng ứng dụng không gửi được email, không xử lý message hoặc tính sai tổng tiền. Ngược lại, một kiểm tra phụ có thể thất bại trong khi chức năng cốt lõi vẫn hoạt động; khi đó cần đánh giá mức độ ảnh hưởng thay vì đánh dấu thành công chung chung.

Nên ghi nhận riêng:

- **Deployment status:** pipeline và nền tảng đã áp dụng artifact/config tới mức nào.
- **Runtime health:** instance có khởi động, sẵn sàng và phục vụ ổn định hay không.
- **Business verification:** luồng nghiệp vụ trọng yếu có cho kết quả đúng không.
- **Release decision:** tiếp tục theo dõi, hoàn tất phát hành, dừng rollout, rollback hay mở incident.

Nếu có tiêu chí bắt buộc không đạt, release không nên được đánh dấu hoàn tất chỉ vì các bước triển khai đã kết thúc. Nếu một kiểm tra không bắt buộc thất bại, cần ghi rõ lý do chấp nhận, phạm vi ảnh hưởng, người quyết định và việc khắc phục còn mở.

## 6. Bàn giao cho người vận hành

Người tiếp nhận cần hiểu hệ thống đã thay đổi gì, trạng thái hiện tại ra sao, cần theo dõi điều gì và phải làm gì khi tín hiệu xấu xuất hiện. Bàn giao có thể diễn ra qua release record, ticket, change log, runbook hoặc buổi trao đổi ngắn, tùy mức độ rủi ro.

Một gói bàn giao hữu ích gồm:

- **Tóm tắt thay đổi:** chức năng, thành phần hoặc hành vi nào được cập nhật; có ảnh hưởng người dùng hay tích hợp nào.
- **Trạng thái hiện tại:** artifact/config revision, môi trường, vùng, số replica và kết quả xác minh.
- **Điểm cần theo dõi:** dashboard, alert, metric, log query và khoảng thời gian theo dõi tăng cường.
- **Hướng dẫn xử lý:** runbook liên quan, dấu hiệu bất thường, bước chẩn đoán đầu tiên và điều kiện escalation.
- **Phương án khôi phục:** phiên bản trước, cách kích hoạt rollback/roll-forward, giới hạn dữ liệu và phụ thuộc cần lưu ý.
- **Việc còn mở:** cảnh báo chưa xử lý, kiểm tra đang chờ, hạn hoàn thành, owner và mức độ ưu tiên.
- **Liên hệ:** nhóm phát triển, người phát hành, người trực vận hành và người có quyền quyết định khi cần dừng hoặc khôi phục.

Bàn giao không chỉ là gửi một đường link. Người tiếp nhận cần biết link nào là nguồn chính thức, tài liệu nào mô tả thao tác thực tế và ai chịu trách nhiệm nếu thông tin chưa đầy đủ. Với thay đổi có rủi ro cao, nên xác nhận người trực đã nhận bàn giao và hiểu điều kiện escalation.

## 7. Runbook và hướng dẫn xử lý sau phát hành

Runbook là tài liệu hướng dẫn các bước vận hành cho một tình huống cụ thể. Runbook sau triển khai nên đủ cụ thể để người trực có thể hành động mà không phải suy đoán.

Một runbook tốt thường có:

1. **Phạm vi:** dịch vụ, môi trường, phiên bản và tình huống áp dụng.
2. **Triệu chứng:** alert, metric hoặc log nào cho biết có vấn đề.
3. **Kiểm tra ban đầu:** dashboard, endpoint, lệnh đọc trạng thái và log query cần dùng.
4. **Điều kiện quyết định:** khi nào tiếp tục theo dõi, dừng rollout, chuyển traffic hoặc mở incident.
5. **Hành động được phép:** restart, scale, rollback hoặc chuyển sang quy trình ứng phó sự cố, kèm quyền cần thiết.
6. **Xác minh sau thao tác:** kiểm tra lại health, traffic, dữ liệu và các tín hiệu nghiệp vụ.
7. **Escalation:** người/nhóm cần liên hệ, kênh liên lạc chính thức và thông tin phải cung cấp.

Các lệnh hoặc ví dụ trong runbook cần phù hợp với môi trường và quyền thực tế. Tránh đưa credential vào tài liệu hoặc yêu cầu người trực chạy lệnh phá hủy dữ liệu mà không có bước xác nhận. Nếu thao tác cần quyền quản trị hoặc phê duyệt khẩn cấp, phải nêu rõ quy trình tương ứng.

## 8. Theo dõi tăng cường và tiêu chí kết thúc phát hành

Sau khi rollout hoàn tất, dịch vụ thường cần một khoảng theo dõi tăng cường (heightened monitoring hoặc hypercare). Khoảng thời gian này tùy rủi ro, lưu lượng, độ phức tạp thay đổi và chu kỳ hoạt động. Một thay đổi nhỏ ở giao diện tĩnh có thể cần thời gian ngắn; thay đổi database hoặc luồng thanh toán có thể cần quan sát qua nhiều chu kỳ nghiệp vụ.

Trước khi phát hành, nhóm nên xác định:

- Các metric và alert trọng yếu cần theo dõi.
- Ngưỡng nào được xem là bất thường và thời gian duy trì trước khi hành động.
- Ai đang trực và ai có quyền quyết định rollback hoặc mở incident.
- Thời điểm bắt đầu/kết thúc theo dõi tăng cường.
- Điều kiện kết thúc: không còn lỗi mới đáng kể, metric ổn định, tác vụ nền hoàn thành và các kiểm tra nghiệp vụ đạt.

Không nên kết thúc theo dõi chỉ vì đã hết một khoảng thời gian định sẵn nếu còn alert hoặc job quan trọng chưa chạy. Nếu chưa thể xác minh một điều kiện, ghi rõ trạng thái là đang theo dõi hoặc còn việc mở, kèm owner và thời hạn.

## 9. Xử lý ngoại lệ, triển khai một phần và sự cố

Khi triển khai không đạt kết quả mong đợi, bản ghi và bàn giao càng quan trọng. Người vận hành cần biết hệ thống đang ở trạng thái hỗn hợp nào, thao tác nào đã thực hiện và tác động có thể đã xảy ra.

Trong trường hợp thất bại hoặc triển khai một phần:

- Dừng bước rollout tiếp theo nếu điều kiện an toàn không còn đạt.
- Ghi nhận artifact/config revision của từng nhóm instance hoặc vùng đã cập nhật.
- Xác định traffic có đang đi vào instance mới hay không và cách cô lập nếu cần.
- Ghi lại lỗi đầu tiên, thời điểm, phạm vi ảnh hưởng và các hành động đã thử.
- Đánh giá thay đổi dữ liệu hoặc tác động bên ngoài đã xảy ra trước khi chọn rollback.
- Thông báo cho người trực, chủ sở hữu dịch vụ và nhóm liên quan theo quy trình incident.
- Sau khôi phục, xác minh lại sức khỏe, dữ liệu và kết quả nghiệp vụ; liên kết deployment record với incident record.

Rollback ứng dụng không luôn đảo ngược được migration hoặc giao dịch đã phát sinh. Nếu schema đã thay đổi, cần xác định phiên bản cũ có tương thích với schema hiện tại không. Nếu email, thanh toán hoặc message đã được gửi, có thể cần thao tác bù trừ thay vì chỉ đưa image cũ trở lại.

## 10. Ví dụ: hoàn tất triển khai dịch vụ đặt hàng

Giả sử `orders-api` được cập nhật từ `2.4.1` lên `2.5.0` ở production bằng rolling update. Bản ghi và bàn giao có thể tóm tắt như sau:

| Trường | Giá trị minh họa |
|---|---|
| Deployment ID | `prod-orders-2026-12-02-042` |
| Artifact | `orders-api:2.5.0`, digest đã xác minh |
| Config revision | `orders-api-prod-r18` |
| Phạm vi | Production, cluster chính, 10 replica |
| Kết quả rollout | 10/10 replica mới sẵn sàng |
| Xác minh | Smoke test đặt hàng đạt; error rate và P95 trong ngưỡng |
| Dữ liệu | Không có migration schema trong lần phát hành này |
| Theo dõi | Dashboard orders-api và alert queue trong 30 phút đầu |
| Người nhận | Nhóm vận hành thương mại điện tử |
| Việc còn mở | Theo dõi cảnh báo retry payment đến hết chu kỳ đối soát |

Người vận hành nhận được release record, link dashboard, runbook xử lý lỗi đặt hàng và thông tin nhóm phát triển chịu trách nhiệm. Nếu error rate vượt ngưỡng hoặc payment retry tăng bất thường, người trực biết nơi kiểm tra, cách liên hệ và điều kiện cần dừng hoặc khôi phục. Thời hạn theo dõi được kết thúc khi các chỉ số và chu kỳ nghiệp vụ đã xác minh đạt, không chỉ vì rollout đã báo thành công.

## 11. Mẫu checklist ghi nhận và bàn giao

Có thể dùng checklist dưới đây cho mỗi lần phát hành và điều chỉnh theo mức độ rủi ro:

- [ ] Có deployment/release ID duy nhất và liên kết change request.
- [ ] Đã ghi artifact version và digest/checksum thực tế.
- [ ] Đã ghi môi trường, phạm vi, config revision và thời điểm triển khai.
- [ ] Đã lưu trạng thái từng giai đoạn và ngoại lệ phát sinh.
- [ ] Đã lưu kết quả health/readiness, smoke test và kiểm thử nghiệp vụ cần thiết.
- [ ] Đã kiểm tra metric, log, trace và tác vụ nền trong cửa sổ theo dõi.
- [ ] Đã ghi trạng thái dữ liệu/migration và giới hạn rollback.
- [ ] Đã liên kết runbook, dashboard, alert và phương án khôi phục.
- [ ] Đã chỉ định người/nhóm nhận bàn giao và người liên hệ khi có sự cố.
- [ ] Đã ghi việc còn mở, owner, mức ưu tiên và thời hạn.
- [ ] Người trực đã xác nhận tiếp nhận khi thay đổi yêu cầu bàn giao trực tiếp.
- [ ] Đã xác định điều kiện kết thúc theo dõi tăng cường.

## 12. Những sai lầm thường gặp

- **Chỉ lưu kết quả pipeline:** pipeline xanh không cho biết đầy đủ trạng thái runtime hoặc kết quả nghiệp vụ.
- **Ghi “thành công” khi rollout một phần:** che giấu trạng thái hỗn hợp và làm người vận hành hiểu sai phạm vi thay đổi.
- **Không lưu artifact digest/config revision:** khó xác định nội dung và cấu hình thực tế khi điều tra.
- **Chỉ đính kèm ảnh chụp dashboard:** thiếu khoảng thời gian, truy vấn, nguồn dữ liệu và liên kết có thể kiểm tra lại.
- **Bàn giao mà không có owner:** việc còn mở không có người chịu trách nhiệm và dễ bị bỏ quên.
- **Không nêu giới hạn rollback:** người trực có thể chọn thao tác không tương thích với trạng thái dữ liệu.
- **Kết thúc hypercare theo đồng hồ:** bỏ qua job định kỳ hoặc tín hiệu nghiệp vụ chỉ xuất hiện sau một chu kỳ.
- **Đưa secret vào release note hoặc runbook:** làm lộ credential trong hệ thống tài liệu và kênh trao đổi.
- **Không liên kết deployment với incident:** khó tái dựng thay đổi đã dẫn tới sự cố và học từ kết quả.

Một lần triển khai được bàn giao tốt phải cho người tiếp nhận biết rõ thay đổi nào đã xảy ra, bằng chứng nào xác nhận kết quả, hệ thống hiện đang ở trạng thái nào, cần theo dõi tín hiệu gì và ai chịu trách nhiệm cho bước tiếp theo. Ghi nhận nhất quán và bàn giao có xác nhận giúp quy trình phát hành kết thúc rõ ràng, đồng thời tạo dữ liệu đáng tin cậy cho vận hành và cải tiến liên tục.
