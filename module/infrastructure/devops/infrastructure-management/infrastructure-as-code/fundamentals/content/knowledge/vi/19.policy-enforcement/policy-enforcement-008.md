# Giới hạn của kiểm tra chính sách đối với thiết kế và hành vi thực tế

Policy as Code giúp nhóm chuyển các quy tắc về bảo mật, tuân thủ, chi phí và vận hành thành những kiểm tra có thể chạy tự động trong quy trình Infrastructure as Code (IaC). Ví dụ, một policy có thể từ chối storage production không bật mã hóa, yêu cầu database có backup hoặc giới hạn loại máy được phép triển khai. Nhờ đó, nhiều lỗi cấu hình có thể được phát hiện trước khi thay đổi được áp dụng.

Tuy nhiên, một lần kiểm tra policy thành công không chứng minh toàn bộ thiết kế hạ tầng an toàn, đúng yêu cầu hay sẽ vận hành đúng trong thực tế. Policy chỉ đánh giá những dữ liệu mà nó nhận được, tại thời điểm nó chạy và theo những điều kiện đã được mã hóa. Nó có thể không nhìn thấy hành vi sau triển khai, quan hệ ngoài phạm vi, thay đổi thủ công hoặc một cách lạm dụng hợp lệ về mặt cú pháp nhưng sai về ý định.

Vì vậy, cần hiểu policy enforcement như một lớp kiểm soát trong hệ thống nhiều lớp. Policy giúp phát hiện và ngăn một số trường hợp đã biết; review thiết kế, kiểm thử, kiểm soát quyền, quan sát runtime và đánh giá định kỳ vẫn cần thiết để kiểm tra những rủi ro nằm ngoài khả năng của policy.

## 1. Policy kiểm tra điều gì?

Một policy là tập hợp quy tắc đánh giá cấu hình, kế hoạch thay đổi, tài nguyên hoặc hành vi theo một chuẩn đã thống nhất. Trong IaC, policy có thể được chạy ở nhiều thời điểm:

- **Khi review mã nguồn:** kiểm tra cấu trúc, giá trị đầu vào, module được phép và các quy ước.
- **Trên plan:** đánh giá tài nguyên dự kiến được tạo, cập nhật, thay thế hoặc xóa trước khi apply.
- **Trong quá trình triển khai:** nền tảng có thể kiểm tra policy khi API nhận yêu cầu tạo hoặc cập nhật tài nguyên.
- **Sau triển khai:** công cụ quản trị cấu hình hoặc dịch vụ cloud kiểm tra tài nguyên đang tồn tại và phát hiện thay đổi không phù hợp.
- **Trong lúc vận hành:** hệ thống bảo mật và giám sát phát hiện sự kiện, quyền truy cập hoặc hành vi vi phạm quy tắc.

Các lớp này không tương đương nhau. Policy trên mã nguồn có thể phát hiện một trường cấu hình bị thiếu nhưng không biết tài nguyên thực tế đã bị thay đổi sau đó. Policy trên plan biết nhiều hơn về thay đổi dự kiến, nhưng vẫn chỉ phản ánh dữ liệu và trạng thái được công cụ đưa vào plan. Policy runtime hoặc công cụ posture management có thể nhìn thấy trạng thái thực tế tại thời điểm kiểm tra, nhưng không nhất thiết dự đoán được tác động của một thay đổi trước khi nó xảy ra.

## 2. Policy trên cấu hình và plan có giới hạn gì?

Policy trong pipeline IaC thường đánh giá một biểu diễn của cấu hình hoặc kế hoạch. Với Terraform, pipeline có thể tạo plan rồi chuyển biểu diễn JSON của plan cho công cụ policy để đánh giá.

Ví dụ, một quy tắc đơn giản có thể yêu cầu mọi resource S3 bucket được tạo mới phải khai báo mã hóa:

```rego
package terraform.guardrails

deny[msg] {
  some i
  resource := input.resource_changes[i]
  resource.type == "aws_s3_bucket"
  resource.change.actions[_] == "create"
  not resource.change.after.server_side_encryption_configuration
  msg := sprintf("S3 bucket %s phải khai báo cấu hình mã hóa", [resource.address])
}
```

Đoạn Rego trên chỉ minh họa cách suy nghĩ về policy trên một cấu trúc plan; schema JSON thực tế, cách biểu diễn thuộc tính và chính sách mã hóa cần được kiểm tra theo phiên bản Terraform/provider cùng yêu cầu của tổ chức. Một policy production cần xử lý đầy đủ các trường hợp resource được cập nhật, thay thế, kế thừa cấu hình hoặc được mã hóa bằng cơ chế khác.

Ngay cả khi policy chạy đúng, vẫn có những giới hạn:

- Nó chỉ kiểm tra resource và trường dữ liệu có trong input; dữ liệu bị thiếu hoặc chưa được tính toán có thể làm kết quả không đầy đủ.
- Nó có thể chỉ đánh giá thay đổi trong plan hiện tại, không đánh giá toàn bộ tài nguyên đang tồn tại hoặc thay đổi từ hệ thống khác.
- Một thuộc tính được khai báo không bảo đảm dịch vụ thực sự đã hoàn tất cấu hình hoặc đang vận hành đúng.
- Policy không tự hiểu mục đích nghiệp vụ nếu mục đích đó chưa được diễn đạt thành dữ liệu và quy tắc kiểm tra.
- Một rule đơn giản có thể bỏ sót các cách cấu hình tương đương hoặc đánh giá sai trường hợp ngoại lệ hợp lệ.

Plan là ảnh chụp của một lần đánh giá, gắn với cấu hình, state, provider và thời điểm cụ thể. Nếu những yếu tố đó thay đổi, kết quả policy cũ không còn là bằng chứng đầy đủ cho lần apply mới.

## 3. Kiểm tra thuộc tính không đồng nghĩa với đánh giá thiết kế

Policy thường mạnh ở những điều kiện cụ thể, có thể biểu diễn thành logic rõ ràng. Ví dụ:

- Tài nguyên production phải bật mã hóa.
- Database phải có backup hoặc deletion protection.
- Security group không được mở SSH cho toàn Internet.
- Tài nguyên phải có nhãn owner, environment và cost center.
- Chỉ cho phép triển khai vào các region đã được phê duyệt.
- Không cho phép một số loại máy hoặc dịch vụ vượt giới hạn chi phí.

Những điều kiện này có ích nhưng không đủ để đánh giá thiết kế tổng thể. Một security group không mở cổng 22 cho toàn Internet vẫn có thể cho phép truy cập từ một dải mạng quá rộng. Một database bật mã hóa vẫn có thể được đặt trong subnet công khai, có quyền truy cập quá rộng hoặc không có phương án phục hồi phù hợp.

Thiết kế tốt cần xem xét quan hệ giữa nhiều thành phần, luồng dữ liệu, ranh giới tin cậy, mô hình đe dọa, khả năng chịu lỗi, yêu cầu phục hồi và hành vi khi có sự cố. Policy chỉ có thể kiểm tra những quan hệ đã được mô hình hóa và dữ liệu có thể quan sát. Nó không tự thay thế việc thiết kế kiến trúc, threat modeling hoặc review của người có chuyên môn.

Ví dụ, policy có thể yêu cầu mọi workload production dùng private subnet. Nhưng để biết kiến trúc có an toàn không, nhóm còn cần xem route table, NAT hoặc egress path, endpoint nội bộ, DNS, security group, quyền danh tính và đường truy cập quản trị. Một thuộc tính `map_public_ip = false` riêng lẻ không đủ chứng minh workload không thể bị truy cập từ Internet.

## 4. Khoảng cách giữa cấu hình khai báo và hành vi runtime

IaC mô tả và quản lý trạng thái của tài nguyên. Hành vi thực tế còn phụ thuộc vào ứng dụng, dữ liệu, lưu lượng, danh tính, hệ thống bên ngoài, trạng thái dịch vụ và các thay đổi diễn ra sau khi triển khai.

Một policy có thể xác nhận:

- Một database có bật encryption.
- Một bucket có bật versioning.
- Một máy ảo nằm trong subnet được chỉ định.
- Một role không có một số quyền bị cấm.

Nhưng các kiểm tra đó không tự chứng minh rằng:

- Ứng dụng chỉ truy cập dữ liệu mà nó được phép truy cập.
- Không có credential bị lộ hoặc bị lạm dụng.
- Backup có thể khôi phục thành công trong thời gian mục tiêu.
- Dữ liệu được mã hóa đúng trong mọi đường đi và mọi bản sao.
- Một dịch vụ không bị khai thác qua lỗ hổng ứng dụng hoặc cấu hình runtime.
- Hệ thống chịu được lỗi vùng, tải đột biến hoặc phụ thuộc bên ngoài.

Để đánh giá hành vi runtime, cần kết hợp health check, integration test, kiểm tra quyền thực tế, audit log, metric, trace, vulnerability scanning và diễn tập phục hồi. Một số quy tắc cũng cần được giám sát liên tục sau khi IaC apply xong.

## 5. Drift và thời điểm kiểm tra

Policy có thể chạy ở pull request hoặc trước apply, nhưng trạng thái thực tế có thể thay đổi sau thời điểm kiểm tra. Một kỹ sư có thể sửa security rule trực tiếp trên cloud; một dịch vụ có thể thay đổi thuộc tính; một hệ thống khác có thể tạo tài nguyên mới; hoặc một thao tác khẩn cấp có thể làm môi trường khác với mã nguồn.

Đây là configuration drift. Nếu policy chỉ đánh giá plan của commit mới, nó có thể không phát hiện một tài nguyên khác đã bị thay đổi thủ công, nhất là khi tài nguyên đó nằm ngoài state hoặc phạm vi plan hiện tại.

Do đó, cần phối hợp:

1. Policy check trước apply để chặn thay đổi không đạt chuẩn.
2. Đối chiếu định kỳ giữa state, cấu hình và tài nguyên thực tế.
3. Công cụ posture management hoặc cloud configuration service để quan sát phạm vi rộng hơn.
4. Audit log để phát hiện ai hoặc hệ thống nào đã thay đổi tài nguyên.
5. Quy trình xử lý drift, xác định thay đổi có chủ đích hay không trước khi sửa.

Không nên tự động sửa mọi phát hiện policy mà chưa đánh giá ngữ cảnh. Một thay đổi có thể là biện pháp ứng cứu tạm thời, hoặc rule có thể đánh dấu sai một ngoại lệ được phê duyệt. Cần xác định chủ sở hữu, tác động và hướng xử lý trước khi đưa hệ thống về trạng thái chuẩn.

## 6. Phụ thuộc vào chất lượng dữ liệu và phạm vi quan sát

Policy chỉ có thể đưa ra kết luận dựa trên dữ liệu mà nó nhận được. Dữ liệu có thể thiếu, chưa biết tại thời điểm plan, bị làm giàu không đầy đủ hoặc không phản ánh trạng thái cuối cùng của nền tảng.

Một số tình huống thường gặp:

- Giá trị được provider đánh dấu unknown trong plan vì chỉ có thể biết sau khi tạo tài nguyên.
- Policy không nhận được dữ liệu từ một module hoặc workspace khác.
- Một tài nguyên được tạo bên ngoài IaC nên không xuất hiện trong plan.
- Provider chưa hỗ trợ một thuộc tính mới hoặc biểu diễn nó khác với kỳ vọng của policy.
- Một API hoặc nguồn dữ liệu ngoài không sẵn sàng, khiến policy đánh giá trên tập dữ liệu thiếu.
- Policy chỉ kiểm tra một loại resource mà bỏ qua dịch vụ tương đương hoặc cách triển khai khác.

Nếu policy không phân biệt rõ `false`, `null`, unknown và missing field, nó có thể tạo kết quả sai. Với các điều kiện quan trọng, nên xác định cách xử lý khi dữ liệu không đủ: từ chối triển khai (fail closed), yêu cầu review thủ công hoặc cho phép có điều kiện theo mức độ rủi ro. Không nên mặc định coi dữ liệu thiếu là đạt yêu cầu.

Phạm vi đánh giá cũng cần được công bố. Một policy chạy trên plan của root module không nhất thiết kiểm tra các tài nguyên được quản lý bởi state khác, tài nguyên dùng chung hoặc dịch vụ bên ngoài. Người review cần biết chính xác điều gì đã được kiểm tra và điều gì nằm ngoài phạm vi.

## 7. False positive và false negative

Policy có thể đưa ra hai dạng kết quả sai:

- **False positive:** đánh dấu một cấu hình là vi phạm dù nó đáp ứng yêu cầu. Ví dụ, policy chỉ chấp nhận một thuộc tính mã hóa cụ thể và từ chối một cơ chế mã hóa tương đương được nền tảng hỗ trợ.
- **False negative:** cho phép cấu hình có rủi ro vì rule không nhận diện được cách vi phạm. Ví dụ, policy chỉ cấm `0.0.0.0/0` nhưng bỏ sót một dải CIDR công cộng rất rộng hoặc một đường truy cập khác.

False positive kéo dài có thể khiến kỹ sư tìm cách bỏ qua hoặc vô hiệu hóa policy. False negative tạo cảm giác an toàn giả vì pipeline xanh nhưng rủi ro vẫn tồn tại.

Để giảm cả hai:

- Viết policy theo yêu cầu và rủi ro thực tế, không chỉ theo một tên trường hoặc một cú pháp cụ thể.
- Kiểm thử các trường hợp hợp lệ, không hợp lệ, biên, thiếu dữ liệu và ngoại lệ.
- Đánh giá policy trên nhiều loại provider/resource nếu phạm vi yêu cầu nhiều nền tảng.
- Ghi rõ lý do vi phạm và cách khắc phục.
- Theo dõi số lần bị từ chối, ngoại lệ và kết quả review để phát hiện rule gây nhiễu.
- Rà soát policy khi provider, API hoặc tiêu chuẩn nội bộ thay đổi.

## 8. Nguy cơ khi policy được triển khai không đúng cách

Một bộ policy cũng có thể trở thành nguồn rủi ro nếu không được quản lý như mã nguồn quan trọng.

### Rule không được kiểm thử

Một thay đổi nhỏ trong policy có thể làm chặn toàn bộ pipeline hoặc cho phép cấu hình nguy hiểm. Policy cần unit test với dữ liệu đầu vào đại diện, test tích hợp với plan thật và review như các thay đổi IaC khác.

### Policy không được gắn vào điểm thực thi

Một rule nằm trong repository nhưng không được pipeline hoặc nền tảng gọi sẽ không tạo ra enforcement. Cần kiểm tra policy thực sự được nạp, phiên bản nào được chạy, phạm vi nào được đánh giá và hành vi khi engine không khả dụng.

### Có thể bị bypass

Nếu người dùng có quyền chạy apply trực tiếp bằng credential rộng hơn pipeline, họ có thể bỏ qua bước policy trong CI. Nếu policy chỉ chạy trên một nhánh hoặc một loại workflow, thay đổi từ đường triển khai khác có thể không được kiểm tra.

### Quyền sửa policy quá rộng

Nếu cùng một người có thể sửa policy, tự phê duyệt và triển khai thay đổi production, lớp kiểm soát có thể mất tác dụng. Policy quan trọng cần review độc lập, bảo vệ branch và phân tách quyền.

### Ngoại lệ không có kiểm soát

Một cơ chế skip hoặc exemption không có lý do, chủ sở hữu và thời hạn có thể biến thành đường bỏ qua vĩnh viễn. Ngoại lệ cần có phạm vi hẹp, phê duyệt, thời hạn và bằng chứng xử lý.

## 9. Kết hợp nhiều lớp policy và kiểm soát

Không có một điểm kiểm tra nào có thể nhìn thấy mọi rủi ro. Một kiến trúc kiểm soát tốt đặt các lớp ở thời điểm phù hợp:

| Lớp | Ví dụ kiểm tra | Giới hạn chính |
|---|---|---|
| Review mã nguồn | Module được phép, biến bắt buộc, quy ước cấu hình | Không chứng minh trạng thái thực tế hoặc hành vi runtime |
| Plan policy | Resource sắp tạo/cập nhật/xóa, vùng, mã hóa, nhãn | Phụ thuộc dữ liệu plan và phạm vi state |
| Admission/platform policy | Yêu cầu của nền tảng khi tạo hoặc cập nhật resource | Có thể không kiểm tra thiết kế tổng thể hoặc ứng dụng |
| Posture/configuration monitoring | Cấu hình tài nguyên đang tồn tại và drift | Thường phát hiện sau khi thay đổi đã xảy ra |
| Runtime security/observability | Hành vi, quyền truy cập, lưu lượng, log và sự kiện | Cần cấu hình giám sát, dữ liệu và năng lực phản ứng |
| Kiểm thử và diễn tập | Tích hợp, tải, backup restore, failover | Chỉ bao phủ kịch bản đã được kiểm thử |

Ví dụ, policy trên plan có thể chặn database production không bật mã hóa; policy nền tảng tiếp tục ngăn tạo database không đáp ứng yêu cầu; công cụ posture phát hiện thay đổi thủ công; audit log ghi lại actor; kiểm thử định kỳ xác minh backup có thể phục hồi. Các lớp này bổ sung nhau.

## 10. Chọn mức enforcement phù hợp

Policy không nhất thiết phải từ chối mọi trường hợp ngay từ đầu. Mức enforcement cần tương ứng với độ chắc chắn của rule và mức độ nghiêm trọng của rủi ro.

Một số mức thường dùng:

- **Informational:** ghi nhận hoặc cảnh báo để nhóm hiểu hiện trạng.
- **Advisory/warn:** hiển thị vi phạm nhưng chưa chặn pipeline.
- **Review required:** yêu cầu người có thẩm quyền xem xét ngoại lệ hoặc tác động.
- **Hard deny:** từ chối thay đổi khi vi phạm quy tắc bắt buộc.

Các quy tắc rõ ràng và có rủi ro cao, chẳng hạn cấm public access cho loại dữ liệu nhạy cảm, có thể dùng hard deny. Quy tắc phụ thuộc ngữ cảnh hoặc chưa đủ dữ liệu có thể bắt đầu bằng cảnh báo và yêu cầu review, sau đó nâng mức khi đã được kiểm chứng.

Không nên hạ policy quan trọng xuống mức cảnh báo chỉ để pipeline luôn xanh. Ngược lại, hard deny cho một rule chưa được kiểm thử có thể chặn hoạt động hợp lệ và khuyến khích bypass. Cần đo lường tác động, kiểm thử trước và xác định đường xử lý sự cố.

## 11. Quản lý ngoại lệ có trách nhiệm

Một số trường hợp cần ngoại lệ tạm thời, ví dụ ứng cứu sự cố, thử nghiệm một dịch vụ mới hoặc di chuyển tài nguyên cũ chưa thể đáp ứng ngay chuẩn mới.

Một ngoại lệ nên ghi rõ:

1. Policy nào được miễn hoặc điều kiện nào được phép khác.
2. Tài nguyên, môi trường và phạm vi cụ thể.
3. Lý do nghiệp vụ hoặc kỹ thuật.
4. Rủi ro còn lại và biện pháp giảm thiểu.
5. Người yêu cầu và người phê duyệt.
6. Thời điểm hết hạn và người chịu trách nhiệm xử lý.
7. Bằng chứng hoặc ticket liên quan.

Exemption nên được lưu trong hệ thống quản lý có kiểm soát phiên bản hoặc workflow được phê duyệt. Không nên thêm một biến `skip_policy = true` chung cho mọi môi trường nếu không có ràng buộc quyền và audit. Ngoại lệ hết hạn cần tự động được rà soát hoặc thu hồi.

## 12. Kiểm thử và duy trì policy

Policy cần được phát triển, review và phát hành như mã nguồn sản xuất. Quy trình nên bao gồm:

1. Mô tả rủi ro hoặc yêu cầu mà policy cần kiểm soát.
2. Xác định nguồn dữ liệu, thời điểm chạy và phạm vi đánh giá.
3. Viết rule với thông báo lỗi có thể hành động.
4. Tạo test cho trường hợp đạt, vi phạm, biên, unknown và thiếu dữ liệu.
5. Chạy thử trên plan đại diện của nhiều môi trường và loại resource.
6. Đánh giá false positive/false negative và tác động đến pipeline.
7. Review độc lập, version policy và phát hành theo quy trình.
8. Theo dõi kết quả, ngoại lệ, drift và thay đổi của provider/API.
9. Rà soát định kỳ xem rule còn phản ánh đúng yêu cầu và rủi ro không.

Mỗi policy nên có owner, mục đích, nguồn yêu cầu, mức enforcement, phạm vi, test case và hướng dẫn xử lý vi phạm. Khi policy thay đổi, cần biết pipeline nào sử dụng phiên bản mới và có thể quay lại phiên bản trước ra sao nếu xảy ra lỗi.

## 13. Tình huống thực tế

Một nhóm triển khai storage cho ứng dụng trên cloud. Policy trong pull request kiểm tra resource plan và từ chối bucket production nếu không khai báo mã hóa, versioning hoặc nhãn owner. Một policy khác giới hạn vùng triển khai. Pipeline hiển thị thông báo cụ thể và yêu cầu reviewer xác nhận kế hoạch.

Sau khi triển khai, dịch vụ posture management tiếp tục kiểm tra bucket đang tồn tại. Audit log ghi nhận thay đổi cấu hình và actor. Một cảnh báo phát hiện bucket bị thay đổi thủ công để tắt versioning. Nhóm xác định đây là thao tác khẩn cấp hay thay đổi trái phép, sau đó cập nhật IaC hoặc khôi phục cấu hình theo quy trình.

Tuy nhiên, những policy này vẫn không chứng minh dữ liệu có thể phục hồi. Nhóm cần chạy thử restore định kỳ, kiểm tra quyền truy cập ứng dụng, rà soát log và xác minh retention. Nếu ứng dụng có thể chia sẻ dữ liệu ra ngoài qua một API khác, cần đánh giá luồng dữ liệu và quyền ở lớp ứng dụng.

Tình huống cho thấy policy IaC giúp chặn một số cấu hình sai trước triển khai, posture monitoring phát hiện drift sau triển khai, còn kiểm thử và quan sát runtime đánh giá hành vi thực tế. Kết quả đạt ở một lớp không thay thế bằng chứng của các lớp còn lại.

## 14. Những điểm cần ghi nhớ

- Policy chỉ đánh giá dữ liệu, phạm vi và thời điểm mà nó được cung cấp.
- Plan policy không tự chứng minh thiết kế tổng thể an toàn hoặc hành vi runtime đúng.
- Một thuộc tính được khai báo không bảo đảm dịch vụ đã hoàn tất cấu hình hay đang vận hành đúng.
- Cần phân biệt kiểm tra mã, plan, admission, posture sau triển khai và runtime monitoring.
- Dữ liệu unknown, missing hoặc ngoài phạm vi có thể làm policy bỏ sót rủi ro; cần quy định cách xử lý rõ ràng.
- Kiểm thử policy để giảm false positive, false negative và nguy cơ bypass.
- Gắn policy vào đúng điểm thực thi, bảo vệ quyền sửa và phê duyệt độc lập.
- Ngoại lệ cần có lý do, phạm vi, người phê duyệt, biện pháp giảm thiểu và thời hạn.
- Kết hợp policy với architecture review, test, audit log, drift detection và runtime security.
- Duy trì policy theo thay đổi của nền tảng, provider, yêu cầu bảo mật và mô hình rủi ro.

Policy enforcement tạo ra các hàng rào tự động có giá trị, nhưng chỉ trong phạm vi những điều kiện đã được mô hình hóa và dữ liệu có thể quan sát. Muốn đánh giá thiết kế và hành vi thực tế, nhóm cần kết hợp policy với review kiến trúc, kiểm thử, phân quyền, giám sát runtime và quy trình xử lý drift. Cách tiếp cận nhiều lớp giúp tránh cảm giác an toàn giả từ một pipeline xanh và tạo bằng chứng rõ ràng hơn về mức độ kiểm soát của hệ thống.
