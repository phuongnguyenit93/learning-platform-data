# Khảo sát hành trình từ tạo dự án đến vận hành và ngừng dịch vụ

## 1. Nhìn Internal Developer Platform qua toàn bộ vòng đời dịch vụ

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp các đội phát triển tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn, đồng thời duy trì yêu cầu về bảo mật, độ tin cậy và khả năng vận hành. Để thiết kế IDP hữu ích, đội platform phải hiểu **hành trình thực tế** mà một dịch vụ trải qua: từ lúc đội sản phẩm quyết định xây dựng chức năng đến khi dịch vụ được ngừng sử dụng và tài nguyên liên quan được thu hồi.

Một trải nghiệm “tạo dự án trong một phút” chưa bảo đảm trải nghiệm của người phát triển tốt. Dịch vụ có thể được tạo nhanh nhưng sau đó mất nhiều ngày để có môi trường, không ai biết ai sở hữu cảnh báo, phải yêu cầu hỗ trợ cho mỗi lần triển khai, hoặc không thể ngừng dịch vụ vì không rõ phụ thuộc dữ liệu. Những trở ngại này thường nằm **giữa** nhiều công cụ và nhiều đội, chứ không chỉ trong giao diện portal.

Khảo sát hành trình (*journey research*) trả lời bốn câu hỏi:

1. **Người dùng đang cố hoàn thành công việc gì ở từng thời điểm?** Ví dụ: đưa API đầu tiên chạy được, xử lý sự cố hoặc thu hồi tài nguyên sau khi thay thế dịch vụ.
2. **Họ thực sự đi qua những bước và hệ thống nào?** Ví dụ: service catalog, repository, ticket, CI/CD, cloud console, dashboard, chat hỗ trợ.
3. **Điểm nào gây chờ đợi, sai sót, chuyển ngữ cảnh hoặc mất tự chủ?** Ai là người ra quyết định, và bằng chứng xác nhận hoàn thành là gì?
4. **Lộ trình chuẩn của IDP nên thay đổi hành trình ra sao?** Năng lực nào cần chuẩn hóa, tự phục vụ, tự động hóa, hướng dẫn hoặc giữ quy trình phê duyệt rõ ràng?

Kết quả mong đợi sau bài học là một **bản đồ hành trình đầu cuối có bằng chứng**, liên kết với những cơ hội cải thiện IDP, ranh giới trách nhiệm và chỉ số đánh giá kết quả.

## 2. Xác định đơn vị khảo sát: dự án, dịch vụ và vòng đời

Trước khi phỏng vấn, cần thống nhất các đối tượng để tránh đo nhầm:

| Khái niệm | Ý nghĩa trong khảo sát | Ví dụ |
| --- | --- | --- |
| **Dự án (project)** | Nỗ lực hoặc nhóm công việc để tạo giá trị, có thể tạo nhiều thành phần | Dự án xây dựng quy trình xử lý đơn hàng |
| **Dịch vụ (service)** | Đơn vị phần mềm có vòng đời, owner, phụ thuộc và đặc tính vận hành | `order-api` nhận yêu cầu và trả kết quả |
| **Workload** | Đơn vị thực thi trong môi trường nhất định | Deployment HTTP API, worker, batch job |
| **Môi trường** | Ngữ cảnh chạy với quyền, dữ liệu, độ tin cậy và chính sách cụ thể | Development, staging, production |
| **Tài nguyên phụ thuộc** | Hạ tầng và dịch vụ được workload sử dụng | Database, queue, secret, storage, DNS |
| **Chủ sở hữu (owner)** | Người hoặc đội có trách nhiệm xác định và duy trì vòng đời | Đội thanh toán sở hữu `payment-api` |

Một dự án có thể chứa nhiều dịch vụ; một dịch vụ chạy ở nhiều môi trường; một môi trường dùng nhiều tài nguyên. Không nên đồng nhất “tạo repository” với “tạo dịch vụ sẵn sàng vận hành”, hoặc “xóa deployment” với “ngừng hoàn toàn một dịch vụ”.

### 2.1. Những giai đoạn cần khảo sát

Có thể dùng bản đồ vòng đời sau làm khung ban đầu. Đây là **mô hình khám phá**, không phải quy định mọi dịch vụ phải qua các bước theo một thứ tự duy nhất.

```mermaid
flowchart TD
    A[Phát sinh nhu cầu và chọn hướng xây dựng] --> B[Khởi tạo dự án, repository và đăng ký owner]
    B --> C[Cấp môi trường, quyền và tài nguyên phụ thuộc]
    C --> D[Phát triển, kiểm tra và tích hợp]
    D --> E[Triển khai và xác nhận sẵn sàng]
    E --> F[Vận hành, quan sát và ứng phó sự cố]
    F --> G[Thay đổi, nâng cấp và mở rộng]
    G --> F
    F --> H{Còn cần dịch vụ?}
    H -->|Có| F
    H -->|Không| I[Ngừng tiếp nhận lưu lượng và xử lý phụ thuộc]
    I --> J[Lưu trữ, thu hồi tài nguyên và đóng hồ sơ]
```

Trong thực tế, vòng đời có nhiều nhánh: thử nghiệm bị hủy sớm; dịch vụ được chuyển cho đội khác; dịch vụ được chuyển vùng; một ứng dụng được tách thành nhiều service; sự cố khẩn cấp dẫn đến quay lui; hoặc dữ liệu cần giữ lại sau khi hệ thống đã ngừng hoạt động. Vì vậy, bản đồ cần chứa cả **luồng thường gặp** và **các nhánh ngoại lệ quan trọng**.

### 2.2. Xác định điểm bắt đầu và điểm kết thúc của hành trình

Hãy diễn tả phạm vi dưới dạng sự kiện quan sát được:

- **Bắt đầu khảo sát khởi tạo:** khi một đội đã quyết định cần dịch vụ mới và bắt đầu tìm cách tạo nó.
- **Kết thúc khởi tạo:** khi workload đầu tiên chạy thành công trong môi trường mục tiêu, có owner và tín hiệu vận hành tối thiểu, không chỉ khi repository được tạo.
- **Bắt đầu một chu kỳ thay đổi:** khi đội bắt đầu thay đổi đã được xác định, ví dụ cập nhật runtime hoặc điều chỉnh cấu hình.
- **Kết thúc chu kỳ thay đổi:** khi thay đổi được áp dụng hoặc hoàn tác và tình trạng hệ thống được xác nhận.
- **Bắt đầu ngừng dịch vụ:** khi có quyết định được phê duyệt để dừng cung cấp chức năng và lập kế hoạch xử lý phụ thuộc.
- **Kết thúc ngừng dịch vụ:** khi traffic đã được chuyển hoặc dừng, dữ liệu được xử lý theo chính sách, tài nguyên và quyền thích hợp đã thu hồi, catalog/inventory phản ánh trạng thái cuối, và bằng chứng được lưu.

Các định nghĩa này giúp đo thời gian mà không che giấu những bước chờ trước hoặc sau khi sử dụng IDP.

## 3. Lập kế hoạch khảo sát từ công việc thật

**Không bắt đầu bằng câu hỏi “Anh/chị muốn nút nào trong portal?”**. Hãy bắt đầu từ một công việc người tham gia đã thực hiện và xác định hoàn cảnh, mục tiêu cùng những hành động thật.

### 3.1. Chọn nhóm và trường hợp khảo sát

Một vòng khảo sát nên có sự đa dạng có chủ đích ở hai chiều:

| Chiều | Những trường hợp nên đưa vào | Vì sao cần |
| --- | --- | --- |
| Người dùng | Developer mới, developer nhiều kinh nghiệm, tech lead, SRE/on-call, platform engineer, security hoặc data owner khi liên quan | Mỗi vai trò nhìn thấy các đoạn khác nhau của hành trình và điều kiện thành công khác nhau |
| Vòng đời | Tạo dịch vụ gần đây, triển khai thường xuyên, vận hành có sự cố, nâng cấp/di chuyển, ngừng dịch vụ hoặc thu hồi tài nguyên | Tránh thiên lệch về ngày đầu tiên và bỏ quên trách nhiệm vận hành |
| Workload | API, worker xử lý nền, event consumer, batch và loại khác có giá trị thực tế | Kiểm tra giới hạn của các template và golden path |
| Rủi ro | Thử nghiệm, dịch vụ nội bộ, dịch vụ xử lý dữ liệu nhạy cảm hoặc có yêu cầu độ tin cậy cao | Xem khác biệt của policy, quyền và phê duyệt |
| Mức sử dụng nền tảng | Người dùng portal, CLI/API, người dùng script riêng, người chủ yếu gửi ticket, người bỏ dở | Tìm được cả người chưa nhận giá trị từ IDP |

Không có số lượng người phỏng vấn cố định phù hợp mọi tổ chức. Có thể bắt đầu bằng một nhóm nhỏ có trải nghiệm khác nhau, sau đó bổ sung cho đến khi các rào cản quan trọng được làm rõ hoặc xuất hiện nhóm chưa được đại diện. Ghi rõ cách chọn mẫu; **một số buổi phỏng vấn không tự động đại diện cho toàn bộ công ty**.

### 3.2. Chuẩn bị bằng chứng trước buổi quan sát

Với sự cho phép và giới hạn truy cập phù hợp, có thể đối chiếu:

- Ticket tạo môi trường, yêu cầu quyền, cấp database, DNS, certificate hoặc secret.
- Pull request và commit liên quan đến template, pipeline, cấu hình deployment.
- Log CI/CD, lịch sử triển khai và trạng thái request của API cấp phát.
- Dashboard, cảnh báo, runbook, bản ghi sự cố và post-incident review.
- Service catalog, metadata owner, quan hệ phụ thuộc và báo cáo tài nguyên.
- Quy trình ngừng dịch vụ, quyết định giữ/xóa dữ liệu và bằng chứng thu hồi.

Khi quan sát, **không thu thập token, private key, secret hoặc dữ liệu khách hàng**. Nên ghi mốc thời gian, trạng thái, loại lỗi và bước thao tác; với log nhạy cảm chỉ dùng định danh đã được ẩn hoặc dữ liệu tổng hợp theo quy định tổ chức.

### 3.3. Bộ câu hỏi theo sự kiện

Một cuộc phỏng vấn có thể bắt đầu bằng: “Hãy kể lại lần gần nhất anh/chị thực hiện việc này từ lúc phát sinh nhu cầu đến lúc xác nhận xong.” Sau đó đi sâu:

1. Điều gì khiến công việc phát sinh? Ai quyết định thực hiện, mức khẩn cấp ra sao?
2. Bước đầu tiên là gì? Bạn tìm hướng dẫn, template, thông tin owner hoặc công cụ ở đâu?
3. Bạn đã dùng những hệ thống nào? Có phải sao chép thông tin giữa các công cụ không?
4. Ở bước nào bạn phải chờ hoặc hỏi người khác? Chờ vì thiếu quyền, chưa được duyệt hay hệ thống đang xử lý?
5. Bạn đã gặp thông báo lỗi nào? Bạn tự khắc phục ra sao? Có quay về một cách làm không chính thức không?
6. Bằng chứng nào khiến bạn tin rằng việc đã hoàn thành và hệ thống an toàn để sử dụng?
7. Sau khi giao việc, ai nhận trách nhiệm giám sát, nâng cấp, khôi phục và chi phí?
8. Nếu hệ thống không còn cần thiết, ai có thể ngừng nó? Những phụ thuộc nào khiến việc đó khó?

Các câu hỏi nên được nối với một tác vụ cụ thể đã diễn ra gần đây, thay vì chỉ hỏi người tham gia tưởng tượng các tính năng lý tưởng.

## 4. Kỹ thuật ghi nhận hành trình hiện tại (*as-is journey*)

Một bản đồ hành trình có ích cần mô tả những gì người dùng **thật sự làm**, kể cả bước ngoài phạm vi của nhóm platform. Với mỗi giai đoạn, ghi các trường sau:

| Trường cần ghi | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Trigger | Việc gì khiến bước này bắt đầu? | Cần API mới cho một tính năng |
| Người và trách nhiệm | Ai thực hiện, ai chịu trách nhiệm cuối cùng? | Developer tạo service, tech lead xác nhận owner |
| Hành động | Người dùng làm gì trên thực tế? | Copy repository cũ, sửa pipeline, mở ticket |
| Touchpoint | Dùng hệ thống hoặc kênh nào? | Git, portal, chat, service desk, cloud console |
| Đầu vào/đầu ra | Cần gì và làm thế nào biết đã xong? | Metadata owner, URL endpoint, dashboard |
| Thời gian | Thời gian thực hiện, chờ đợi, sửa lỗi? | Chờ ticket lâu hơn thời gian cấu hình |
| Điểm đau / rủi ro | Mắc kẹt, không rõ quyền, bước dễ lỗi? | Không xác định được ai cấp secret |
| Bằng chứng | Từ quan sát, log, ticket hay phỏng vấn? | Mốc log và ticket tương ứng |
| Cảm nhận | Người dùng tự tin, bối rối hay lo ngại? | Ngại deploy vì không rõ cách rollback |

Phải phân biệt **thời gian thực thi**, **thời gian chờ**, **thời gian làm lại** và **thời gian chờ phê duyệt**. Nếu một quy trình mất 2 ngày nhưng thời gian thao tác chỉ 20 phút, cải tiến tập trung vào tự động hóa tác vụ chưa chắc giải quyết được điểm nghẽn.

### 4.1. Tách luồng hiển thị và quá trình hậu trường

Lập trình viên có thể thấy nút “Request environment”, trong khi phía sau có kiểm tra policy, cấp quota, tạo project cloud, cấp quyền IAM, cấu hình mạng, tạo namespace, gắn theo dõi chi phí và thông báo kết quả. Đây là lúc nên vẽ **service blueprint** với các làn:

```mermaid
flowchart LR
    A[Developer: yêu cầu môi trường] --> B[Portal hoặc CLI: xác nhận đầu vào]
    B --> C[Self-service API: tạo request_id]
    C --> D[Policy và quota: kiểm tra]
    D --> E{Đủ điều kiện?}
    E -->|Có| F[Provisioner: tạo tài nguyên]
    E -->|Ngoại lệ| G[Quy trình xem xét và phê duyệt]
    G -->|Được duyệt| F
    G -->|Từ chối| H[Thông báo lý do và lựa chọn tiếp theo]
    F --> I[Catalog, telemetry và audit: cập nhật]
    I --> J[Developer: kiểm tra kết quả]
```

Khi lập blueprint, mỗi bước hậu trường cần có hệ thống phụ trách, người sở hữu lỗi, hợp đồng đầu ra và cách xử lý khi chỉ hoàn tất một phần. Trải nghiệm tốt đòi hỏi người dùng **nhìn thấy tiến trình có ý nghĩa** và biết phải làm gì khi quy trình bị từ chối hoặc gặp lỗi.

## 5. Giai đoạn khởi tạo: từ ý tưởng đến dịch vụ có chủ sở hữu

Ở giai đoạn đầu, developer cần xác định loại dịch vụ phù hợp và khởi tạo các thành phần cần thiết. Điểm bắt đầu có thể là một yêu cầu nghiệp vụ, một sự kiện tích hợp mới, hoặc nhu cầu tách chức năng khỏi hệ thống hiện tại.

### 5.1. Công việc người dùng muốn hoàn thành

> Khi bắt đầu xây dựng một chức năng mới cần dịch vụ riêng, tôi muốn tìm đúng lộ trình được hỗ trợ và tạo một nền tảng dịch vụ có owner rõ ràng, để nhóm có thể phát triển mà không phải tự suy đoán các tiêu chuẩn vận hành.

Nghiên cứu các thao tác sau:

| Bước | Câu hỏi khảo sát | Dấu hiệu trải nghiệm kém |
| --- | --- | --- |
| Tìm chuẩn phù hợp | Người dùng quyết định chọn API, worker hay batch bằng cách nào? | Hỏi qua chat, tìm nhiều tài liệu cũ, copy service không tương thích |
| Chọn template | Mẫu nào được khuyến nghị và có phiên bản, owner, lịch sử hỗ trợ không? | Không rõ mẫu nào còn hoạt động; mẫu thiếu các kiểm tra cần thiết |
| Tạo repository | Tên, quyền truy cập, cấu trúc và pipeline được khởi tạo ra sao? | Phải tạo từng thành phần thủ công hoặc sửa nhiều chỗ lặp lại |
| Đăng ký service catalog | Metadata owner, nhóm, runtime, mức quan trọng và liên kết nào được ghi nhận? | Repository tồn tại nhưng không ai tìm được service hoặc owner |
| Xác nhận kết quả | Người dùng chạy được test, truy cập tài liệu và biết bước tiếp theo không? | “Tạo thành công” nhưng không biết cách triển khai |

### 5.2. Đầu ra mong đợi của giai đoạn

Đầu ra không chỉ là repository. Một dịch vụ được khởi tạo hợp lý thường có: định danh nhất quán, owner, tài liệu cách chạy, template hoặc baseline được hỗ trợ, kiểm tra đầu tiên hoạt động, vị trí tìm pipeline và hướng dẫn yêu cầu môi trường. Yêu cầu cụ thể khác nhau theo workload, nhưng phải rõ trước khi người dùng bấm tạo.

**Thử nghiệm discovery:** yêu cầu một người mới tạo dịch vụ theo một yêu cầu mô phỏng đã chuẩn bị. Quan sát họ tìm hướng dẫn ở đâu, có hiểu các tùy chọn hay không, có gặp quyền bị từ chối và lúc nào họ xác định tác vụ hoàn tất. Đừng hướng dẫn thay nếu mục tiêu là đo khả năng tự khám phá.

## 6. Giai đoạn cấp tài nguyên: tự phục vụ có giới hạn an toàn

Dịch vụ mới thường cần môi trường, database, queue, storage, secret, identity, mạng hoặc DNS. Tình huống điển hình là developer biết mình cần phụ thuộc nhưng không biết ai có thể cấp, quyền nào phù hợp và làm sao kiểm tra trạng thái.

### 6.1. Công việc và các nhánh hành trình

> Khi một dịch vụ cần tài nguyên để chạy ở môi trường được phép, tôi muốn yêu cầu tài nguyên phù hợp và biết kết quả cùng trạng thái bảo vệ của nó, để tiếp tục phát triển mà không phải phụ thuộc vào các trao đổi thủ công khó truy vết.

Ghi rõ ba nhánh:

1. **Đường chuẩn:** yêu cầu nằm trong quota và policy, được tự động cấp và trả kết quả có thể kiểm chứng.
2. **Đường bị từ chối hợp lệ:** thông tin không đúng hoặc quyền không đủ; người dùng nhận lý do và hướng sửa cụ thể.
3. **Đường ngoại lệ:** nhu cầu có lý do nhưng vượt cấu hình chuẩn; có đầu mối duyệt, thời hạn và dấu vết quyết định.

Các câu hỏi quan trọng: Ai xác nhận quyền sở hữu workload? Khi cần tăng quota thì ai xử lý? Nếu cấp phát một phần bị lỗi, có thu hồi hoặc thử lại an toàn không? Người dùng có thể yêu cầu hủy không? Tài nguyên được gắn nhãn chi phí và thời hạn giữ lại không?

### 6.2. Quan sát trạng thái và khả năng phục hồi

Một API self-service đáng tin cần làm rõ trạng thái thao tác bất đồng bộ. Ví dụ minh họa về **hợp đồng trạng thái của một request**, không phải schema bắt buộc:

```json
{
  "request_id": "req-demo-042",
  "service": "checkout-api",
  "environment": "staging",
  "resource_type": "managed_database",
  "status": "IN_PROGRESS",
  "step": "VALIDATING_POLICY",
  "requested_by": "team-checkout",
  "next_action": "none",
  "status_url": "/requests/req-demo-042"
}
```

Khi quan sát người dùng, kiểm tra họ có hiểu trạng thái, biết yêu cầu nào được phép thử lại, biết kết quả nằm ở đâu và có thể liên hệ người chịu trách nhiệm khi request quá hạn hay không. Nếu portal chỉ báo “Đã gửi yêu cầu” rồi ngừng cập nhật, nền tảng vẫn chuyển gánh nặng theo dõi sang người dùng.

### 6.3. Những chỉ số riêng của cấp phát

Đo thời gian từ yêu cầu hợp lệ đến tài nguyên **sẵn sàng sử dụng**, tỷ lệ yêu cầu thành công, tỷ lệ thử lại, tỷ lệ tự hoàn thành không cần hỗ trợ và các nguyên nhân từ chối. Phân nhóm theo loại tài nguyên và mức rủi ro; một database production có cơ chế bảo vệ khác với queue thử nghiệm.

## 7. Giai đoạn phát triển, kiểm tra và triển khai

Sau khi khởi tạo và cấp phụ thuộc, người dùng chuyển sang viết mã, chạy kiểm tra, tạo artifact và triển khai. Một hành trình chỉ dừng ở “pipeline chạy xanh” sẽ bỏ qua kết quả quan trọng: **dịch vụ được xác nhận hoạt động đúng trong môi trường mục tiêu**.

### 7.1. Các mốc cần quan sát

| Mốc | Người dùng cần làm xong điều gì? | Bằng chứng hoàn tất |
| --- | --- | --- |
| Phát triển cục bộ | Chạy được ứng dụng và phụ thuộc cần thiết | Hướng dẫn có thể làm theo, test chạy được |
| Kiểm tra thay đổi | Biết cần test, scan và review nào | Báo cáo kiểm tra, phản hồi lỗi có thể sửa |
| Build artifact | Tạo artifact gắn được với commit và cấu hình | Artifact/version có định danh, nguồn gốc rõ ràng |
| Triển khai | Chọn môi trường, thực thi quy trình hợp lệ | Deployment có trạng thái, lịch sử và người thực hiện |
| Xác nhận | Kiểm tra sức khỏe, endpoint, metrics và lỗi | Tín hiệu xác nhận sẵn sàng theo tiêu chí định trước |
| Khôi phục khi lỗi | Dừng, thử lại hoặc quay lui có kiểm soát | Biết phiên bản trước, kết quả rollback và người phụ trách |

Hỏi developer cách họ biết “có thể deploy”, “deploy đã xong” và “deploy đã an toàn”. Quan sát các lần thất bại do permissions, secret, biến môi trường, cấu hình không đồng nhất hoặc sự khác biệt giữa pipeline mẫu và pipeline thật.

### 7.2. Golden path và trường hợp lệch chuẩn

**Golden path** là lộ trình được hỗ trợ, có các mặc định tốt và giảm công việc lặp lại cho một lớp workload thường gặp. Ví dụ: service template → CI kiểm tra → artifact được định danh → deployment pipeline → liên kết dashboard. Golden path tốt không chỉ là template tạo file; nó giúp người dùng hoàn thành công việc liên tục qua các bước.

Khi khảo sát, phân biệt:

- Bước đang làm thủ công vì **thiếu năng lực** nền tảng.
- Bước làm thủ công vì **mặc định không phù hợp** workload.
- Bước được giữ có chủ đích vì **cần phê duyệt hoặc trách nhiệm con người**.
- Bước bị bỏ qua vì **hướng dẫn kém khả năng khám phá**, dù năng lực đã có.

Phân loại đúng giúp đội platform lựa chọn cải tiến phù hợp: API, template, tài liệu, policy, UI phản hồi hay hỗ trợ vận hành.

## 8. Giai đoạn vận hành: hành trình sau lần deploy đầu tiên

Vòng đời của một dịch vụ phần lớn diễn ra **sau** khi triển khai lần đầu. Developer và SRE phải theo dõi, điều tra, thay đổi cấu hình, khắc phục cảnh báo, cập nhật dependency, diễn tập khôi phục và điều chỉnh năng lực. Nếu IDP chỉ tối ưu phần tạo mới, platform rất dễ trở thành tập hợp template ban đầu mà không hỗ trợ vận hành bền vững.

### 8.1. Bàn giao trách nhiệm vận hành

Người khảo sát cần xác định rõ mô hình trách nhiệm của tổ chức: đội ứng dụng chịu trách nhiệm những gì, platform team vận hành hạ tầng chung ở mức nào, SRE có tham gia trực và ứng phó đến đâu. Không giả định rằng “có platform thì platform xử lý mọi sự cố”.

| Tình huống | Người dùng cần biết | Điểm nghẽn thường gặp |
| --- | --- | --- |
| Cảnh báo xảy ra | Dịch vụ nào, môi trường nào, ảnh hưởng ra sao, ai trực? | Alert không gắn owner hoặc thiếu runbook |
| Lỗi sau deploy | Thay đổi nào vừa lên, log/trace/metric nằm ở đâu? | Phải tự ghép CI, catalog và observability |
| Hết quota / tăng tải | Giới hạn hiện tại, cách yêu cầu thay đổi và rủi ro chi phí? | Cần ticket gấp; không biết trạng thái |
| Secret hoặc chứng chỉ sắp hết hạn | Ai được thông báo, quy trình thay thế và xác nhận? | Sở hữu mơ hồ, cảnh báo chỉ gửi cho một cá nhân |
| Sự cố hạ tầng dùng chung | Kênh trạng thái, phạm vi ảnh hưởng, thời gian cập nhật? | Không phân biệt lỗi service và lỗi platform |
| Bổ sung dashboard hoặc log | Có baseline cần thiết, quyền truy cập và retention nào? | Tạo thủ công thiếu chuẩn hoặc không đủ dữ liệu |

### 8.2. Một hành trình xử lý sự cố

Tập trung vào hành trình từ **tín hiệu ban đầu đến phục hồi và học hỏi**, thay vì chỉ đếm số dashboard. Ví dụ:

```mermaid
flowchart TD
    A[Nhận cảnh báo hoặc phản ánh lỗi] --> B[Xác định service, owner và mức ảnh hưởng]
    B --> C[Mở dashboard, log, trace, thay đổi gần đây]
    C --> D{Đã xác định hành động khắc phục?}
    D -->|Có| E[Thực hiện thao tác hoặc rollback có kiểm soát]
    D -->|Chưa| F[Phối hợp SRE, platform hoặc đội phụ thuộc]
    F --> C
    E --> G[Xác nhận dịch vụ phục hồi]
    G --> H[Ghi nhận sự cố, hành động phòng ngừa và cập nhật runbook]
```

Trong nghiên cứu, hãy quan sát ai chuyển ngữ cảnh, mốc nào phải xin quyền, dashboard nào thiếu nhãn môi trường, runbook có còn đúng hay không và người dùng có biết khi nào cần chuyển cấp hỗ trợ. Đo thời gian tìm owner, thời gian tìm dữ liệu chẩn đoán, thời gian chờ quyền và thời gian xác nhận phục hồi. Các chỉ số xử lý sự cố cần xét cùng mức nghiêm trọng và loại sự cố để tránh so sánh không tương đương.

### 8.3. Mục tiêu độ tin cậy và sức khỏe vận hành

Với workload phù hợp, catalog có thể liên kết SLI/SLO, runbook, dashboard, lịch sử triển khai, người trực và cách escalation. Tuy nhiên, **không phải mọi service đều cần cùng một SLO hoặc cùng quy trình trực 24/7**. Hãy khảo sát mức quan trọng của dịch vụ và yêu cầu nghiệp vụ trước khi áp dụng chuẩn.

## 9. Giai đoạn thay đổi, nâng cấp và chuyển giao sở hữu

Hành trình vận hành còn chứa các tác vụ định kỳ và sự kiện ít gặp nhưng có rủi ro cao: nâng runtime, thay database, đổi vùng triển khai, thay đổi kiến trúc, luân chuyển secret, chuyển service sang đội khác hoặc nâng yêu cầu bảo mật.

### 9.1. Khảo sát nâng cấp template và runtime

Một template tốt ở ngày tạo service vẫn có thể trở nên lỗi thời. Cần hỏi: Các đội biết phiên bản được hỗ trợ từ đâu? Có kiểm tra lệch chuẩn? Ai cung cấp hướng dẫn migration? Có thể chạy thay đổi thử trên staging và quay lui không? Việc cập nhật có kéo theo quyền, policy hay schema dữ liệu nào không?

Ví dụ, một service được tạo từ template `http-api` phiên bản cũ. IDP có thể có scorecard hoặc thông báo về thay đổi cần thực hiện. Nhưng chỉ số thành công không phải số lượng thông báo; đó là **tỷ lệ người dùng hoàn thành nâng cấp an toàn** và thời gian cần thiết, cùng số lỗi phát sinh sau khi thay đổi.

### 9.2. Bàn giao owner là một hành trình riêng

Khi đội tái tổ chức, dịch vụ không tự động đổi trách nhiệm chỉ vì tên đội trong repository thay đổi. Hành trình bàn giao có thể gồm:

1. Xác định owner cũ, owner mới và dịch vụ/phụ thuộc trong phạm vi.
2. Kiểm tra quyền truy cập repository, pipeline, môi trường, secrets, alert và kênh trực.
3. Chuyển runbook, lịch sử sự cố, SLO và trách nhiệm chi phí.
4. Cập nhật catalog, đội chịu trách nhiệm phê duyệt và đường chuyển cấp hỗ trợ.
5. Xác minh owner mới có thể thực hiện một tác vụ vận hành cần thiết.

Nếu bước cuối chưa được kiểm chứng, “catalog đã đổi owner” vẫn có thể là một trạng thái chưa bàn giao hoàn tất. Đây là ví dụ điển hình về khoảng cách giữa **thay đổi metadata** và **hoàn thành công việc người dùng**.

## 10. Giai đoạn ngừng dịch vụ (*decommissioning*)

Ngừng dịch vụ thường là giai đoạn bị bỏ quên, dù nó quyết định khả năng giảm chi phí, giảm diện tấn công và giữ dữ liệu theo chính sách. **Ngừng tiếp nhận lưu lượng, xóa workload và xóa toàn bộ dữ liệu là các hành động khác nhau**. Không thể áp dụng một nút “Delete” cho mọi trường hợp.

### 10.1. Công việc cần hoàn thành

> Khi một dịch vụ đã được thay thế hoặc không còn phục vụ nhu cầu, tôi muốn dừng nó có kiểm soát, xử lý phụ thuộc và dữ liệu đúng chính sách, thu hồi tài nguyên và cập nhật trách nhiệm, để không gây gián đoạn ngoài ý muốn hoặc giữ lại rủi ro và chi phí không cần thiết.

Đối tượng khảo sát không chỉ là người dùng portal: service owner, đội phụ thuộc, SRE, security, data owner và nhóm phụ trách retention có thể cùng tham gia.

### 10.2. Những câu hỏi tối thiểu trước khi ngừng

| Chủ đề | Câu hỏi cần xác minh | Bằng chứng/kết quả |
| --- | --- | --- |
| Quyết định | Ai có thẩm quyền xác nhận dịch vụ không còn cần thiết? | Quyết định và owner chịu trách nhiệm |
| Phụ thuộc | Những client, event consumer, job, DNS hoặc service nào còn dùng? | Bản đồ phụ thuộc, kết quả thông báo/chuyển hướng |
| Lưu lượng | Có thể giảm traffic, đặt chế độ read-only, canary hoặc chuyển hướng trước không? | Số liệu lưu lượng và xác nhận không còn client cần thiết |
| Dữ liệu | Dữ liệu phải lưu, di chuyển, xuất hoặc xóa theo chính sách nào? | Quyết định retention, xác nhận từ chủ sở hữu dữ liệu |
| Khả năng phục hồi | Trong khoảng thời gian chuyển tiếp có cần rollback hoặc backup? | Kế hoạch khôi phục và thời hạn giữ |
| Tài nguyên | Compute, database, queue, storage, DNS, secret và identity nào cần thu hồi? | Inventory đối chiếu trạng thái thực tế |
| Truy cập và bảo mật | Có token, account, role hay pipeline còn quyền sau khi ngừng không? | Biên bản thu hồi/đóng quyền và trạng thái policy |
| Theo dõi và chi phí | Cảnh báo, dashboard, on-call, budget và nhãn cost được xử lý ra sao? | Dữ liệu vận hành/chi phí sau khi đóng |
| Catalog và hồ sơ | Service có được đánh dấu ngừng và giữ liên kết lịch sử cần thiết? | Metadata vòng đời, owner và hồ sơ quyết định |

### 10.3. Quy trình ngừng dịch vụ an toàn

Một hành trình mẫu gồm các cột mốc sau. Từng công ty có thể bổ sung hoặc đổi thứ tự theo mức quan trọng và chính sách dữ liệu:

```mermaid
flowchart TD
    A[Đề xuất và phê duyệt kế hoạch ngừng] --> B[Kiểm tra owner, phụ thuộc, dữ liệu và thời hạn giữ]
    B --> C[Thông báo cho các bên liên quan và lập phương án quay lui]
    C --> D[Ngừng tạo traffic mới hoặc chuyển client sang dịch vụ thay thế]
    D --> E{Còn phụ thuộc/traffic cần xử lý?}
    E -->|Có| F[Điều tra và xử lý phụ thuộc còn lại]
    F --> E
    E -->|Không| G[Dừng workload theo kế hoạch]
    G --> H[Lưu giữ, chuyển hoặc xóa dữ liệu theo quyết định được phê duyệt]
    H --> I[Thu hồi resource, quyền và cấu hình còn lại]
    I --> J[Đối soát inventory, cảnh báo, chi phí và cập nhật catalog]
    J --> K[Lưu bằng chứng và đóng yêu cầu]
```

**Không dùng tự động hóa để tự quyết định xóa dữ liệu không thể khôi phục.** IDP có thể hướng dẫn, kiểm tra phụ thuộc, phối hợp phê duyệt và thực thi những thao tác đã được ủy quyền. Các chính sách retention, backup, legal hold hoặc yêu cầu nghiệp vụ phải được xác minh trước các hành động không thể đảo ngược.

### 10.4. Xử lý trường hợp bất thường

Các nhánh cần nghiên cứu gồm: chủ sở hữu cũ đã rời tổ chức; client không có trong catalog vẫn gọi API; database dùng chung; queue còn message chưa xử lý; storage cần lưu theo quy định; bí mật dùng chung giữa hai workload; workload không còn chạy nhưng IAM vẫn còn quyền; hoặc tài nguyên bị tạo ngoài IDP. Với mỗi nhánh, xác định **ai quyết định, cách chứng minh an toàn và đường quay lui**.

Không đo thành công bằng “số service bị xóa” đơn thuần. Một lần ngừng hoàn chỉnh cần đạt mục tiêu kinh doanh, bảo vệ dữ liệu và đối soát được tài nguyên thực.

## 11. Bản đồ hành trình mẫu: một dịch vụ xử lý đơn hàng

Giả sử đội sản phẩm cần tạo `order-events-worker` để nhận sự kiện đơn hàng. Đây là **tình huống giả định**, dùng để minh họa phương pháp khảo sát, không đại diện cho quy trình của một doanh nghiệp cụ thể.

| Giai đoạn | Người dùng và mục tiêu | Hành trình hiện tại giả định | Điểm đau / rủi ro | Cơ hội IDP và dấu hiệu thành công |
| --- | --- | --- | --- | --- |
| Khám phá | Developer chọn kiểu workload | Hỏi đội platform xem nên dùng mẫu nào | Không biết worker nào được hỗ trợ | Catalog công bố loại workload, giới hạn và người hỗ trợ; người dùng tự chọn được lộ trình |
| Tạo | Developer và tech lead lập service | Copy repository cũ, tự sửa CI, không đăng ký owner | Cấu hình cũ, metadata thiếu | Template worker chuẩn, đăng ký owner tự động; test và pipeline đầu tiên hoạt động |
| Cấp phụ thuộc | Developer cần queue và secret | Gửi ticket và hỏi tiến độ qua chat | Không biết SLA, quyền và cấu hình | Self-service request có trạng thái, quota, policy; queue sẵn sàng và kết nối thử thành công |
| Triển khai | Developer triển khai staging | Sửa pipeline riêng, xem log nhiều nơi | Lỗi khó xác định; không rõ rollback | Golden path trả deployment, log và kiểm tra readiness; triển khai có thể truy vết |
| Vận hành | On-call xử lý backlog tăng | Tìm owner, dashboard và runbook ở các hệ thống khác nhau | Chậm xác định queue và phiên bản lỗi | Catalog liên kết owner, backlog dashboard và lịch sử deploy; điều tra nhanh hơn |
| Nâng cấp | Tech lead chuyển runtime | Mỗi service tự lên kế hoạch | Khó biết version nào còn được hỗ trợ | Trạng thái hỗ trợ, hướng dẫn migration, kiểm chứng nâng cấp thành công |
| Ngừng | Owner thay worker bằng nền tảng sự kiện mới | Dừng deployment rồi quên queue và role IAM | Còn message, quyền, chi phí và tài liệu lỗi thời | Workflow kiểm tra consumer/message, xử lý retention, thu hồi, đối soát và cập nhật catalog |

Chính bảng này là **giả thuyết khảo sát**: các điểm đau phải được xác nhận bằng hành vi, ticket, telemetry hoặc quan sát trước khi biến thành ưu tiên phát triển. Tránh gắn nhãn “đau” cho một bước chỉ vì nó trông phức tạp theo đánh giá của đội platform.

## 12. Từ bản đồ hành trình sang thiết kế năng lực IDP

Mỗi cơ hội nên được mô tả theo **kết quả người dùng**, sau đó mới chọn giải pháp kỹ thuật. Ví dụ:

| Phát hiện đã kiểm chứng | Nhu cầu thực | Năng lực có thể cần | Ranh giới cần giữ rõ |
| --- | --- | --- | --- |
| Người mới dùng repository cũ vì không biết mẫu chuẩn | Tìm và bắt đầu một workload được hỗ trợ | Service catalog, template và hướng dẫn | Không tự ý chọn workload sai mục đích |
| Ticket cấp queue không có trạng thái | Biết yêu cầu đang ở đâu và khi nào dùng được | Self-service API và tracking | Quyền, quota và cơ chế ngoại lệ |
| Sau deploy không tìm được tín hiệu sức khỏe | Xác nhận kết quả, điều tra khi có lỗi | Golden path liên kết telemetry và runbook | Owner ứng dụng chịu trách nhiệm hành vi dịch vụ |
| Đội không biết service nào đã lỗi thời | Nâng cấp an toàn và có kế hoạch | Catalog metadata, scorecard, thông báo hỗ trợ | Nâng cấp có thể ảnh hưởng API và dữ liệu |
| Service đã ngừng nhưng tài nguyên còn tồn tại | Đóng vòng đời và đối soát | Decommission workflow, inventory, policy | Chủ sở hữu dữ liệu quyết định retention; không xóa sai dữ liệu |

Khi gán một vấn đề cho IDP, xác định **phân hệ chịu trách nhiệm**: portal hay CLI chỉ là điểm vào; API nhận request; provisioner thực thi; policy kiểm tra; catalog lưu metadata; observability cung cấp tín hiệu; con người xử lý ngoại lệ hoặc quyết định nhạy cảm. Không nên thiết kế một sản phẩm che giấu mọi ranh giới đến mức người dùng không biết liên hệ ai khi lỗi.

### 12.1. Ưu tiên điểm nghẽn theo giá trị và mức rủi ro

Có thể đánh giá mỗi điểm nghẽn theo:

1. **Tần suất và độ phủ:** bao nhiêu đội và lần thực hiện chịu ảnh hưởng?
2. **Thiệt hại/ma sát:** chờ đợi, làm lại, lỗi, chuyển ngữ cảnh hoặc bỏ dở nghiêm trọng đến đâu?
3. **Tác động vận hành và bảo mật:** có làm tăng khả năng mất dữ liệu, gián đoạn hoặc thiếu kiểm soát không?
4. **Khả năng chuẩn hóa:** có thể cung cấp đường đi tái sử dụng cho nhiều trường hợp không?
5. **Chi phí và phụ thuộc:** cần sửa bao nhiêu hệ thống và ai phải vận hành về sau?

Những yêu cầu chính sách bắt buộc là **ràng buộc**, không thể bỏ qua vì tần suất thấp. Điểm ưu tiên định lượng chỉ hỗ trợ trao đổi; không thay thế quyết định có trách nhiệm của các bên liên quan.

## 13. Đo trải nghiệm xuyên suốt vòng đời

Đo hiệu quả của IDP cần kết hợp **kết quả tác vụ**, **cảm nhận**, **độ phủ lộ trình** và **sức khỏe vận hành**. Không thể suy ra developer experience chỉ từ số lần đăng nhập portal hay số lượng service được tạo.

### 13.1. Bảng đo theo giai đoạn

| Giai đoạn | Chỉ số kết quả tham khảo | Dữ liệu cần lấy và điểm cần cẩn trọng |
| --- | --- | --- |
| Khởi tạo | Thời gian tới lần deploy thành công đầu tiên; tỷ lệ hoàn tất onboarding service | Bắt đầu từ lúc người dùng thực sự tạo nhu cầu; kết thúc bằng service chạy và được xác nhận |
| Cấp phát | Thời gian request hợp lệ → tài nguyên dùng được; tỷ lệ self-service thành công | Tách xử lý kỹ thuật với chờ phê duyệt; phân loại tài nguyên |
| Triển khai | Tỷ lệ deploy thành công; thời gian phục hồi sau deploy lỗi; số lần cần trợ giúp | Phân biệt pipeline thành công với kiểm chứng sức khỏe workload |
| Vận hành | Thời gian tìm owner/runbook; thời gian tới dữ liệu chẩn đoán; tỷ lệ incident thiếu metadata | Phân nhóm theo mức nghiêm trọng và giờ trực |
| Nâng cấp | Tỷ lệ workload được nâng cấp khi tới hạn; thời gian nâng cấp; tỷ lệ lỗi sau nâng cấp | Không coi toàn bộ service đều có cùng hạn hỗ trợ |
| Ngừng dịch vụ | Thời gian từ quyết định tới đóng vòng đời; tỷ lệ đối soát đủ tài nguyên/quyền; chi phí dư sau khi đóng | Tách dịch vụ chưa được phép xóa dữ liệu khỏi tồn đọng do quy trình |
| Toàn hành trình | Tỷ lệ tác vụ không cần hỗ trợ; sự hài lòng sau tác vụ; tổng số bước chờ và chuyển giao | Kết hợp dữ liệu đo với phỏng vấn để hiểu nguyên nhân |

**Chú ý mẫu số:** “80% dịch vụ dùng template” có thể gây hiểu lầm nếu phần lớn workload không được template hỗ trợ. Cần đo độ phủ đủ điều kiện của golden path, số người bắt đầu tác vụ, số người bỏ dở và nguyên nhân thất bại.

### 13.2. Định nghĩa event để có thể đo phễu

Tùy kiến trúc, IDP có thể ghi những sự kiện ở mức tác vụ; dưới đây là ví dụ phân loại mang tính tham khảo:

```yaml
journey: service_creation
events:
  - name: service_creation_started
    fields: [journey_id, service_type, team_id, timestamp]
  - name: service_template_selected
    fields: [journey_id, template_id, template_version, timestamp]
  - name: service_registered
    fields: [journey_id, service_id, owner_id, timestamp]
  - name: first_deploy_verified
    fields: [journey_id, service_id, environment, timestamp]
  - name: service_creation_abandoned
    fields: [journey_id, reason_category, timestamp]
```

Sử dụng `journey_id` để liên kết các bước ở nhiều hệ thống khi được phép. Ghi dữ liệu tối thiểu, áp dụng chính sách truy cập và lưu giữ phù hợp; không đưa secrets hoặc payload nghiệp vụ vào telemetry hành trình. Nếu không thể đo toàn bộ bằng event, có thể bổ sung quan sát theo mẫu và log/ticket được tổng hợp.

Tỷ lệ hoàn tất có thể định nghĩa như sau:

\[
\text{Tỷ lệ hoàn tất} = \frac{\text{Số hành trình bắt đầu hợp lệ và đạt mốc hoàn tất}}{\text{Số hành trình bắt đầu hợp lệ}} \times 100\%.
\]

Phải xác định cách xử lý hành trình chưa kết thúc, bị hủy có chủ đích, lặp lại vì thử nghiệm, hoặc nằm ngoài thời hạn quan sát. Nếu bỏ tất cả hành trình thất bại khỏi mẫu số, số đo sẽ đẹp lên nhưng mất ý nghĩa.

### 13.3. Đo trước và sau một thay đổi

Để đánh giá một cải tiến, xác định baseline cho cùng loại workload, cùng nhóm người dùng và cùng tiêu chí hoàn tất. Theo dõi trung vị và phân vị cao của thời lượng (ví dụ P50/P90) cùng tỷ lệ thành công. Nếu tự phục vụ rút ngắn thời gian cấp queue nhưng tỷ lệ cấp sai quota tăng, cần điều chỉnh thiết kế trước khi mở rộng.

Chỉ số về thời gian triển khai hoặc thời gian phục hồi có thể chịu tác động của tổ chức, quy mô workload và quy trình review; không nên gán toàn bộ thay đổi cho IDP khi chưa xem xét bối cảnh.

## 14. Kiểm chứng thiết kế hành trình tương lai (*to-be journey*)

Sau khi hiểu hành trình hiện tại, đội platform có thể vẽ một hành trình mục tiêu. Bản đồ mới phải làm rõ **điểm vào, bước tự phục vụ, kiểm soát, phản hồi trạng thái, đường xử lý ngoại lệ và trách nhiệm** ở từng giai đoạn.

### 14.1. Ví dụ chuyển đổi trước và sau

| Điểm chạm | Hiện tại giả định | Hành trình mục tiêu | Cách kiểm chứng |
| --- | --- | --- | --- |
| Tạo service | Copy code và hỏi nơi đăng ký owner | Chọn template phù hợp, tạo repository và catalog entry | Người mới hoàn tất và owner chính xác |
| Cấp tài nguyên | Gửi ticket rồi hỏi qua chat | API tự phục vụ có trạng thái và hướng khắc phục lỗi | Ít thời gian chờ và ít yêu cầu hỏi tiến độ |
| Deploy | Pipeline riêng, khó tìm log | Lộ trình có kiểm tra, kết quả và đường rollback | Deploy/test hoàn tất, lỗi có thể chẩn đoán |
| On-call | Tìm owner bằng hỏi đồng nghiệp | Catalog liên kết owner, runbook, dashboard và deploy | Người trực tìm đúng nơi và thao tác được |
| Ngừng | Xóa workload, để sót tài nguyên | Workflow kiểm tra phụ thuộc, dữ liệu, thu hồi và đóng hồ sơ | Đối soát không còn tài nguyên/quyền ngoài chính sách |

### 14.2. Thử nghiệm với người dùng trước khi mở rộng

Một quy trình thử nghiệm có thể gồm: chọn một JTBD ưu tiên, tạo bản mô phỏng hoặc prototype, mời người dùng đại diện thực hiện nhiệm vụ, quan sát hành vi, ghi chướng ngại và điều chỉnh. Nếu chạy pilot thực tế, xác định đường hỗ trợ và điều kiện rollback, cùng người chịu trách nhiệm vận hành lộ trình sau khi ra mắt.

Ví dụ, thử nghiệm ngừng dịch vụ trong **môi trường thử nghiệm với dữ liệu không nhạy cảm** sẽ giúp kiểm tra khả năng tìm dependency và phân biệt hành động có thể đảo ngược với hành động cần phê duyệt. Không dùng dữ liệu sản xuất để chứng minh một prototype chưa được kiểm chứng.

### 14.3. Chấp nhận hành trình dựa trên kết quả

Một hành trình mục tiêu chỉ nên được coi là cải thiện khi:

- Nhóm người dùng mục tiêu tự hoàn thành công việc dưới điều kiện quyền thực tế.
- Các bước và thông báo lỗi đủ rõ để người dùng biết trạng thái và hành động tiếp theo.
- Quyền, policy, quota, audit, retention và trách nhiệm vận hành được thực thi đúng nơi cần.
- Hệ thống chịu được các nhánh lỗi quan trọng hoặc đưa ra đường hỗ trợ/ngoại lệ rõ ràng.
- Kết quả cải thiện được xác nhận bằng dữ liệu tác vụ và phản hồi người dùng.

## 15. Lỗi phổ biến khi khảo sát hành trình dịch vụ

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ khảo sát việc tạo repository | Không nhìn thấy việc chờ môi trường, deploy, vận hành và ngừng | Vẽ vòng đời tới khi đóng tài nguyên và trách nhiệm |
| Chỉ hỏi người dùng hiện tại của portal | Bỏ sót người không dùng IDP hoặc đã bỏ dở | Bao gồm CLI/API, ticket, script riêng và người chưa tiếp cận |
| Vẽ quy trình lý tưởng từ tài liệu | Bỏ qua workaround và chuyển giao thực tế | Quan sát trường hợp đã diễn ra; đối chiếu logs/tickets |
| Chỉ thu thập cảm giác mà không ghi bằng chứng | Khó phân biệt trường hợp riêng với vấn đề phổ biến | Ghi nguồn, mốc, bối cảnh và độ tin cậy của phát hiện |
| Chỉ đo thời gian hệ thống xử lý | Bỏ quên thời gian chờ phê duyệt và hỗ trợ | Tách active time, wait time, rework và handoff |
| Đồng nhất self-service với không cần kiểm soát | Tăng nguy cơ sai quyền, tài nguyên và dữ liệu | Phân biệt luồng chuẩn, từ chối và ngoại lệ |
| Tự động xóa service khi không thấy traffic | Có thể mất dữ liệu hoặc làm hỏng phụ thuộc ít dùng | Xác minh owner, dependency, retention và quyền quyết định |
| Chỉ tính số lượng template, catalog entry hoặc nút mới | Không biết người dùng có hoàn thành được việc | Đo đầu cuối, tỷ lệ thành công, thời gian và gánh nặng hỗ trợ |
| Không xác định người chịu trách nhiệm khi lỗi | Ticket chuyển vòng giữa app, SRE và platform | Mô tả owner của từng bước và đường escalation |
| Không theo dõi thay đổi sau ra mắt | Golden path dần lệch nhu cầu và trở thành gánh nặng | Có cơ chế nhận phản hồi, phân tích bỏ dở và cập nhật định kỳ |

## 16. Bộ tài liệu đầu ra và bài tập thực hành

Một vòng khảo sát hoàn chỉnh nên để lại bộ dữ liệu có thể dùng cho quyết định sản phẩm, thay vì chỉ là sơ đồ trình bày:

1. **Phạm vi và nhóm người dùng:** loại workload, môi trường, vai trò, thời điểm bắt đầu và tiêu chí kết thúc.
2. **Bản đồ as-is:** các bước theo vòng đời, tác nhân, điểm chạm, thời gian thực hiện/chờ, sự cố, cảm xúc và bằng chứng.
3. **Service blueprint:** người dùng thấy gì, phía sau hệ thống nào chạy, ai duyệt, ai hỗ trợ và lỗi được truyền như thế nào.
4. **Danh sách điểm nghẽn:** mô tả sự kiện, tác động, tần suất, nhóm bị ảnh hưởng, giả thuyết nguyên nhân và độ tin cậy của chứng cứ.
5. **Bản đồ to-be:** luồng chuẩn, ngoại lệ, policy, phụ thuộc, quyền quyết định và trách nhiệm của platform/service team.
6. **Kế hoạch đo và thử nghiệm:** định nghĩa event, mẫu số, baseline, tiêu chí nghiệm thu và người tham gia pilot.

### Mẫu một bản ghi phát hiện

```yaml
finding_id: journey-deploy-07
phase: deployment
segment: "Developer mới của đội sở hữu HTTP API"
observed_situation: "Triển khai lần đầu vào staging"
observation: >
  Người tham gia phải hỏi người trực platform để tìm
  đúng pipeline và cách đọc lỗi quyền triển khai.
evidence:
  - "Quan sát buổi khảo sát có sự đồng ý"
  - "Ticket hỗ trợ có cùng loại vấn đề"
impact: "Tăng thời gian chờ và phụ thuộc hỗ trợ"
hypothesized_cause: "Thiếu đường đi và phản hồi lỗi dễ hiểu"
proposed_experiment: >
  Liên kết pipeline, quyền cần thiết và hướng xử lý lỗi
  ngay trong service catalog của workload thử nghiệm.
success_signals:
  - "Tăng tỷ lệ triển khai đầu tiên không cần hỗ trợ"
  - "Giảm thời gian từ bắt đầu đến deploy được xác nhận"
guardrail: "Giữ nguyên yêu cầu về quyền và kiểm tra bắt buộc"
```

Đây là mẫu nghiên cứu minh họa. Nếu một nhận định chưa có log hoặc quan sát, hãy đánh dấu là giả thuyết thay vì trình bày như kết quả đã xác nhận.

### Bài tập: khảo sát một dịch vụ từ đầu đến cuối

Chọn một dịch vụ hoặc loại workload quen thuộc trong tổ chức (có thể dùng dịch vụ mô phỏng nếu không có quyền tiếp cận hệ thống thật). Thực hiện các bước:

1. Xác định ba người tham gia đại diện cho **tạo/triển khai**, **vận hành** và **quyết định ngừng**; một người có thể giữ nhiều vai trò nếu phù hợp.
2. Viết ít nhất một công việc cần hoàn thành (*JTBD*) cho khởi tạo, một cho vận hành và một cho ngừng dịch vụ.
3. Vẽ hành trình as-is từ yêu cầu ban đầu tới trạng thái đóng: từng bước, người chịu trách nhiệm, hệ thống, thời gian chờ và bằng chứng. Đánh dấu nhánh thất bại hoặc ngoại lệ.
4. Chọn ba điểm nghẽn đáng kể; với mỗi điểm, ghi nguồn quan sát, giả thuyết nguyên nhân, tác động và rủi ro khi thay đổi.
5. Đề xuất một lát cắt to-be đủ nhỏ để thử nghiệm: năng lực IDP nào được thêm hoặc điều chỉnh, đầu ra nào xác nhận người dùng đã xong việc, ai xử lý ngoại lệ.
6. Xác định **hai chỉ số kết quả** và **một chỉ số bảo vệ**. Ví dụ: thời gian tới deploy đầu tiên, tỷ lệ task tự hoàn tất và tỷ lệ workload thiếu owner/runbook.

**Tự kiểm tra:** Nếu kết quả đo cho thấy tạo dịch vụ nhanh hơn nhưng việc ngừng dịch vụ vẫn để sót tài nguyên, bản đồ hiện tại đã bao phủ vòng đời chưa? Nếu người dùng nói “cấp tài nguyên chậm”, bạn đã phân biệt thời gian máy chạy, chờ quyền và chờ phê duyệt chưa? Nếu catalog đã ghi owner mới, bạn có bằng chứng rằng owner đó thật sự xử lý được một sự cố không?

Trong phạm vi **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, kết quả khảo sát này là cơ sở thiết kế service catalog, software template, self-service API, policy, hoạt động vận hành và trải nghiệm người phát triển. Một Internal Developer Platform được xem là sản phẩm nội bộ hiệu quả khi người dùng có thể **đưa dịch vụ vào hoạt động, duy trì, thay đổi và ngừng dịch vụ** với trách nhiệm rõ ràng, phản hồi minh bạch và các kiểm soát phù hợp trong toàn bộ vòng đời.
