# Hiển thị quyền, chi phí dự kiến và phạm vi tác động trước thao tác

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một giao diện self-service tốt cần giúp người dùng hiểu điều gì sẽ xảy ra trước khi họ xác nhận một thao tác có ảnh hưởng đến hệ thống. Ba nhóm thông tin quan trọng cần được trình bày là **quyền thực hiện**, **chi phí dự kiến** và **phạm vi tác động**.

Nếu giao diện chỉ hiển thị một nút “Tạo”, “Deploy” hoặc “Xóa”, người dùng có thể không biết thao tác sẽ dùng danh tính nào, tạo chi phí bao nhiêu, ảnh hưởng tới những dịch vụ nào hoặc có cần phê duyệt hay không. IDP nên biến các thông tin này thành một phần của bước xem trước (preview) để người dùng đưa ra quyết định có hiểu biết.

Việc hiển thị thông tin không thay thế kiểm tra ở backend. Quyền phải được đánh giá lại khi thực thi; chi phí chỉ là ước tính theo giả định và dữ liệu giá; phạm vi tác động phụ thuộc vào độ đầy đủ, độ mới của metadata và quan hệ phụ thuộc. Giao diện cần công bố những giới hạn đó để người dùng hiểu mức độ chắc chắn của preview.

## 1. Mục tiêu của bước xem trước

Trước khi thực hiện một hành động, người dùng cần trả lời được các câu hỏi:

- **Ai đang thực hiện?** Yêu cầu chạy dưới danh tính cá nhân, nhóm hay workload identity nào?
- **Có quyền gì?** Người gọi được phép làm gì trên tài nguyên nào, trong môi trường nào và theo điều kiện nào?
- **Điều gì sẽ thay đổi?** Tài nguyên nào được tạo, sửa, triển khai hoặc xóa? Những giá trị nào sẽ thay đổi?
- **Chi phí ra sao?** Chi phí một lần và chi phí định kỳ dự kiến là bao nhiêu, theo giả định nào?
- **Ai hoặc điều gì bị ảnh hưởng?** Dịch vụ phụ thuộc, môi trường, dữ liệu, người dùng và workload nào có thể chịu tác động?
- **Có cần phê duyệt hoặc thời gian gián đoạn không?** Điều kiện nào cần được đáp ứng trước khi thao tác bắt đầu?
- **Có thể phục hồi thế nào?** Có phương án rollback, restore hoặc hành động bù trừ nào và giới hạn của chúng là gì?

Mục tiêu là giúp người dùng hiểu hậu quả quan trọng và chọn đúng hành động. Mức chi tiết cần tương xứng với rủi ro: tạo repository development có thể chỉ cần preview ngắn; xóa database production cần xác nhận rõ tài nguyên, dữ liệu, phụ thuộc, backup, chi phí và người phê duyệt.

## 2. Một preview nhất quán cho mọi điểm truy cập

IDP có thể cung cấp portal, CLI, plugin IDE và API. Các điểm truy cập này nên dùng chung mô hình preview và cùng nguồn quyết định. Nếu portal hiển thị quyền và chi phí nhưng CLI bỏ qua, người dùng có thể thực hiện cùng một hành động với mức thông tin khác nhau.

Một luồng tổng quát:

```mermaid
flowchart TB
    USER["Người dùng chọn thao tác"] --> INPUT["Nhập tham số và tài nguyên mục tiêu"]
    INPUT --> PREVIEW["Tạo preview / execution plan"]
    PREVIEW --> ID["Xác định principal và quyền hiệu lực"]
    PREVIEW --> COST["Ước tính chi phí và giả định"]
    PREVIEW --> IMPACT["Phân tích thay đổi và phụ thuộc"]
    ID --> SUMMARY["Tổng hợp quyền · chi phí · tác động"]
    COST --> SUMMARY
    IMPACT --> SUMMARY
    SUMMARY --> DECISION{"Người dùng quyết định?"}
    DECISION -->|Hủy| CANCEL["Đóng preview"]
    DECISION -->|Xác nhận| RECHECK["Kiểm tra lại quyền, policy và phiên bản"]
    RECHECK -->|Không còn hợp lệ| UPDATE["Yêu cầu preview mới / báo lỗi"]
    RECHECK -->|Hợp lệ| EXEC["Thực thi workflow"]
    EXEC --> RESULT["Trả trạng thái và kết quả"]
```

Preview nên được tạo từ dữ liệu backend đã xác thực, có thời điểm tạo, định danh yêu cầu và phiên bản của các đầu vào quan trọng. Khi người dùng thay đổi tham số hoặc tài nguyên mục tiêu, preview cũ cần được tính lại. Khi xác nhận, backend phải kiểm tra quyền và điều kiện một lần nữa vì policy, quota, giá hoặc quan hệ phụ thuộc có thể đã thay đổi.

## 3. Hiển thị quyền trước khi thao tác

Thông tin quyền cần giúp người dùng hiểu danh tính đang được sử dụng và cơ sở cho quyết định cho phép hoặc từ chối. Giao diện không cần phơi bày toàn bộ cấu hình IAM, nhưng phải trình bày đủ thông tin để người dùng biết hành động có phù hợp với vai trò và phạm vi của họ hay không.

### Danh tính và phạm vi quyền

Một bản xem trước quyền có thể hiển thị:

- Người hoặc workload đang gửi yêu cầu.
- Team hoặc service owner liên quan.
- Hành động cụ thể: tạo, đọc, cập nhật, triển khai, xóa hoặc cấp quyền.
- Tài nguyên và môi trường chịu tác động.
- Vai trò hoặc nhóm quyền được dùng để đánh giá.
- Trạng thái quyết định: được phép, bị từ chối hoặc cần phê duyệt.
- Điều kiện bổ sung, chẳng hạn quota, cửa sổ thay đổi hoặc phê duyệt của owner.

Ví dụ:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Người yêu cầu | `an.nguyen` |
| Team | `team-commerce` |
| Hành động | Cập nhật cấu hình deployment |
| Tài nguyên | `orders-api` |
| Môi trường | `staging` |
| Cơ sở quyền | Vai trò Developer của team sở hữu service |
| Quyết định | Được phép |
| Điều kiện | Pipeline phải vượt qua kiểm tra bảo mật |

Nếu hành động cần quyền cao hơn, giao diện nên nói rõ cần ai phê duyệt và bước tiếp theo là gì. Không nên hiển thị một thông báo chung như “Không đủ quyền” nếu có thể giải thích an toàn rằng người dùng cần được thêm vào team owner hoặc cần approval từ nhóm vận hành.

### Phân biệt quyền hiện có và quyền sẽ được cấp

Hai nội dung này rất dễ bị nhầm:

- **Quyền để thực hiện thao tác:** quyền hiện tại của principal trên tài nguyên mục tiêu.
- **Quyền được tạo hoặc thay đổi bởi thao tác:** quyền mới mà workflow sẽ cấp cho người dùng, service account hoặc workload.

Ví dụ, một workflow tạo service có thể cấp quyền đọc repository cho team và quyền triển khai namespace cho pipeline identity. Preview cần nêu rõ các thay đổi quyền này, kể cả khi người yêu cầu vốn đã có quyền khởi chạy workflow.

Khi hiển thị quyền, tránh tiết lộ thông tin về nhóm, tài nguyên hoặc vai trò mà người xem không được phép biết. Nếu cần, giao diện có thể trả lời ở mức tổng quát và cung cấp đường dẫn yêu cầu truy cập.

### Quyền cần được kiểm tra lại khi thực thi

Preview là kết quả tại một thời điểm. Giữa lúc xem trước và lúc xác nhận, người dùng có thể bị thu hồi quyền, tài nguyên đổi owner hoặc policy thay đổi. Backend phải xác thực token, đánh giá authorization và thực thi policy ở thời điểm chấp nhận hành động. Một preview cũ không phải là giấy phép vĩnh viễn.

Với hành động rủi ro cao, có thể yêu cầu xác thực lại, phê duyệt độc lập hoặc xác nhận của service owner. Phê duyệt cần gắn với đúng tài nguyên, thao tác, tham số và phiên bản preview để tránh việc một người duyệt nội dung khác với nội dung được thực thi.

## 4. Hiển thị chi phí dự kiến

Chi phí là yếu tố quan trọng khi người dùng tự cấp tài nguyên. Nếu IDP chỉ cho phép chọn loại máy, database hoặc storage mà không hiển thị hệ quả tài chính, người dùng khó đưa ra lựa chọn phù hợp và tổ chức có nguy cơ phát sinh tài nguyên vượt nhu cầu.

### Những thành phần cần thể hiện

Tùy loại tài nguyên, preview có thể trình bày:

- Chi phí một lần, ví dụ phí tạo hoặc chuyển dữ liệu nếu provider có áp dụng.
- Chi phí định kỳ theo giờ, ngày hoặc tháng.
- Chi phí theo mức sử dụng, ví dụ request, I/O, lưu lượng mạng hoặc dung lượng lưu trữ.
- Chi phí của tài nguyên phụ trợ, chẳng hạn load balancer, IP, snapshot, backup hoặc log retention.
- Chi phí phát sinh khi tăng tải, lưu trữ hoặc thời gian tồn tại.
- Hạn mức ngân sách, quota hoặc tag cần thiết để phân bổ chi phí cho team.

Không nên chỉ hiển thị giá của tài nguyên chính nếu các tài nguyên phụ trợ chiếm phần đáng kể. Ví dụ, một database có thể phát sinh phí compute, storage, backup, I/O và truyền dữ liệu. Giao diện cần cho biết phần nào đã được tính và phần nào chưa thể ước lượng.

### Công khai giả định của ước tính

Một con số chi phí chỉ có ý nghĩa khi đi kèm đơn vị và giả định. Preview nên cho biết:

- Đơn vị tiền tệ và khu vực giá được sử dụng.
- Cấu hình kích thước, số lượng, thời lượng và môi trường.
- Giả định về mức sử dụng, ví dụ chạy liên tục 730 giờ mỗi tháng.
- Các thành phần đã tính và chưa tính.
- Thời điểm hoặc phiên bản bảng giá được truy vấn.
- Khoảng sai số hoặc lý do chưa thể tính chính xác.

Ví dụ minh họa, không phải báo giá của nhà cung cấp:

| Thành phần | Giả định | Chi phí dự kiến / tháng |
|---|---|---:|
| Compute | 2 instance, chạy liên tục | 120 USD |
| Storage | 100 GB | 10 USD |
| Backup | 100 GB, retention 7 ngày | 8 USD |
| Network | Lưu lượng outbound chưa biết chính xác | Chưa tính |
| **Tổng phần đã ước tính** | Chưa gồm network và thuế | **138 USD** |

Con số này cần được hiểu là ước tính phần đã biết theo giả định nêu trên. Nếu workload chạy theo tải, có autoscaling hoặc phát sinh egress, chi phí thực tế có thể khác. Giao diện không nên trình bày tổng ước tính như một mức giá cố định hoặc cam kết thanh toán.

### Phân biệt chi phí dự kiến, giới hạn và chi phí thực tế

- **Chi phí dự kiến:** tính từ cấu hình và giả định tại thời điểm preview.
- **Giới hạn ngân sách/quota:** ngưỡng kiểm soát do tổ chức hoặc team đặt ra.
- **Chi phí thực tế:** dữ liệu billing hoặc metering ghi nhận sau khi tài nguyên được sử dụng.

Ba dữ liệu này có mục đích khác nhau. Một cấu hình có chi phí dự kiến thấp vẫn có thể vượt ngân sách nếu mức sử dụng tăng. Ngược lại, quota tài nguyên không phải lúc nào cũng tương đương giới hạn tiền tệ. IDP nên liên kết với dữ liệu billing và cảnh báo khi mức tiêu thụ thực tế lệch đáng kể so với ước tính.

### Làm rõ phần chưa được tính

Nếu một thành phần không thể ước lượng do thiếu dữ liệu, hãy ghi “chưa tính” hoặc hiển thị khoảng dự kiến có cơ sở. Không nên hiển thị `0` cho thành phần chưa biết. Người dùng cần hiểu liệu phần chưa tính có thể đáng kể và cần làm gì để có ước tính tốt hơn, chẳng hạn khai báo lưu lượng hoặc thời gian lưu trữ.

## 5. Hiển thị phạm vi tác động

Phạm vi tác động (blast radius) là tập hợp tài nguyên, dịch vụ, môi trường hoặc người dùng có thể bị ảnh hưởng bởi một hành động. Khi tạo tài nguyên mới, tác động có thể chủ yếu là chi phí và quyền mới. Khi sửa hoặc xóa tài nguyên dùng chung, tác động có thể lan sang nhiều dịch vụ phụ thuộc.

### Dữ liệu để phân tích tác động

IDP có thể kết hợp:

- Quan hệ phụ thuộc trong service catalog.
- Owner và team chịu trách nhiệm.
- Môi trường và mức độ quan trọng của dịch vụ.
- Kết nối mạng, database, queue và secret reference.
- Lịch triển khai, traffic route hoặc consumer đã đăng ký.
- Trạng thái tài nguyên và dữ liệu quan sát gần nhất.
- Chính sách bảo vệ và quy tắc thay đổi.

Preview cần phân biệt tài nguyên bị thay đổi trực tiếp với thành phần có thể bị ảnh hưởng gián tiếp. Ví dụ, nâng cấp một database là thay đổi trực tiếp; các API service đang truy cập database đó là đối tượng chịu ảnh hưởng tiềm tàng.

### Ví dụ đồ thị phụ thuộc

```mermaid
flowchart LR
    DB["Database: orders-db"] --> API["orders-api"]
    DB --> WORKER["order-worker"]
    API --> WEB["checkout-web"]
    API --> REPORT["sales-report"]
    WORKER --> EVENT["order-events queue"]
    EVENT --> NOTIFY["notification-service"]
```

Nếu thao tác thay đổi schema hoặc xóa `orders-db`, tác động trực tiếp nằm ở database, nhưng các consumer `orders-api` và `order-worker` có thể bị ảnh hưởng; các thành phần ở phía sau như `checkout-web`, `sales-report` và `notification-service` có thể chịu ảnh hưởng gián tiếp tùy luồng dữ liệu. Giao diện nên cho người dùng xem các phụ thuộc liên quan, owner và mức độ tác động thay vì chỉ báo “database sẽ được cập nhật”.

### Mức độ tác động

Một phân loại đơn giản có thể gồm:

| Mức | Đặc điểm | Cách trình bày gợi ý |
|---|---|---|
| Thấp | Tác động trong phạm vi cá nhân hoặc tài nguyên development độc lập | Nêu tài nguyên trực tiếp và chi phí phát sinh |
| Trung bình | Ảnh hưởng một team hoặc một số dịch vụ phụ thuộc | Hiển thị danh sách owner, phụ thuộc và thời gian dự kiến |
| Cao | Ảnh hưởng production, dữ liệu quan trọng hoặc nhiều team | Hiển thị sơ đồ phụ thuộc, kế hoạch thay đổi, phê duyệt và phục hồi |
| Chưa xác định | Metadata thiếu, quan hệ phụ thuộc không đầy đủ hoặc dữ liệu đã cũ | Nêu rõ điều chưa biết và yêu cầu kiểm tra bổ sung |

Không nên gán mức “thấp” chỉ vì hệ thống không tìm thấy dependency. Thiếu dữ liệu phải được biểu diễn là chưa xác định, vì không có thông tin không đồng nghĩa với không có tác động.

### Thời gian và khả năng phục hồi

Phạm vi tác động không chỉ là danh sách dịch vụ. Người dùng cần biết thao tác có thể gây downtime, mất kết nối, gián đoạn xử lý hay thay đổi dữ liệu hay không. Preview nên nêu:

- Cửa sổ thực hiện hoặc thời gian dự kiến.
- Khả năng có gián đoạn và nhóm người dùng chịu ảnh hưởng.
- Có cần drain traffic, pause consumer hoặc chuyển đổi từng bước không.
- Có backup, snapshot hoặc phương án rollback nào đã xác minh.
- Điều kiện để rollback và giới hạn của việc phục hồi.

Rollback không phải lúc nào cũng đảo ngược được thao tác. Ví dụ, xóa dữ liệu hoặc migration schema có thể không thể hoàn tác đơn giản. Giao diện cần phân biệt “có thể rollback”, “có thể restore từ backup” và “không có phương án phục hồi tự động”.

## 6. Tổng hợp preview thành quyết định dễ hiểu

Một trang preview hiệu quả nên ưu tiên thông tin theo rủi ro và quyết định cần đưa ra. Người dùng cần thấy rõ hành động, tài nguyên, môi trường, danh tính, kết quả, chi phí, phạm vi tác động và điều kiện xác nhận.

Ví dụ nội dung preview cho thao tác mở rộng database staging:

```text
Thao tác: Tăng dung lượng orders-db
Môi trường: staging
Người thực hiện: an.nguyen (team-commerce)

Quyền:
  Được phép cập nhật tài nguyên staging theo vai trò Service Owner.
  Không thay đổi quyền truy cập của người dùng khác.

Thay đổi:
  Storage: 100 GB -> 200 GB
  Backup retention: giữ nguyên 7 ngày

Chi phí dự kiến:
  Tăng khoảng 12 USD/tháng theo bảng giá khu vực hiện tại.
  Chưa tính lưu lượng truyền dữ liệu và thuế.

Phạm vi tác động:
  Trực tiếp: orders-db
  Phụ thuộc: orders-api, order-worker
  Dự kiến không cần downtime theo phương thức mở rộng đã chọn;
  cần xác nhận từ provider khi thực thi.

Phục hồi:
  Có thể giảm dung lượng nếu provider hỗ trợ và dữ liệu cho phép.
  Không thể tự động hoàn tác chi phí đã phát sinh.

Trạng thái preview: còn hiệu lực đến thời điểm hết hạn được công bố.
```

Ví dụ này minh họa cấu trúc và nội dung, các giá trị không phải dữ liệu thật của hệ thống. Trong sản phẩm, mỗi phần nên có liên kết đến chi tiết policy, bảng giá, service catalog hoặc tài liệu thay đổi tương ứng.

### Dùng mức độ chi tiết theo rủi ro

Một thao tác đơn giản có thể hiển thị preview gọn với quyền, cấu hình và chi phí. Một thao tác production có thể cần trang xác nhận chuyên biệt, sơ đồ phụ thuộc, kế hoạch thực hiện, approval và mã change request. Giao diện nên đưa thông tin quan trọng lên trước, cho phép mở rộng chi tiết khi người dùng cần và tránh làm người dùng bỏ qua cảnh báo vì quá nhiều nội dung không liên quan.

## 7. Tạo preview có thể kiểm chứng và tránh dữ liệu lỗi thời

Preview cần gắn với phiên bản cụ thể của đầu vào. Nếu người dùng xem trước cấu hình A nhưng sau đó sửa thành cấu hình B, việc xác nhận phải tạo preview mới. Tương tự, nếu policy, quota, owner hoặc trạng thái phụ thuộc thay đổi, backend cần xác định preview cũ còn hợp lệ hay không.

Một preview record có thể chứa:

```json
{
  "previewId": "prv-6c21",
  "requestId": "req-8f31",
  "principal": "user-184",
  "action": "database.resize",
  "resourceId": "orders-db-staging",
  "inputHash": "sha256:example",
  "policyVersion": "db-policy-v4",
  "catalogRevision": "catalog-2026-12-01-09",
  "pricingTimestamp": "2026-12-01T09:00:00Z",
  "createdAt": "2026-12-01T09:00:10Z",
  "expiresAt": "2026-12-01T09:10:10Z"
}
```

Các trường trên là ví dụ. `inputHash` giúp ràng buộc preview với tham số; policy và catalog revision cho biết dữ liệu đã dùng; pricing timestamp cho biết thời điểm lấy giá; expiry giới hạn khoảng thời gian có thể xác nhận. Không nên xem hash là bằng chứng duy nhất về tính toàn vẹn nếu chưa có cơ chế xác thực và lưu trữ phù hợp.

Khi người dùng xác nhận, backend cần:

1. Kiểm tra preview tồn tại, chưa hết hạn và thuộc đúng principal hoặc phạm vi được phép.
2. Xác nhận tham số gửi lên khớp với preview đã xem.
3. Đánh giá lại quyền, policy, quota và trạng thái tài nguyên quan trọng.
4. Kiểm tra lại điều kiện approval và dependency nếu chúng có thể thay đổi.
5. Nếu kết quả khác đáng kể, yêu cầu tạo preview mới và người dùng xác nhận lại.
6. Nếu hợp lệ, tạo workflow với idempotency key và lưu liên kết tới preview.

Quy trình này giảm rủi ro TOCTOU (time-of-check to time-of-use), tức dữ liệu thay đổi giữa lúc kiểm tra và lúc thực thi. Với thao tác rủi ro cao, khoảng thời gian hiệu lực của preview nên ngắn và điều kiện xác nhận chặt chẽ hơn.

## 8. Thiết kế thông báo và trải nghiệm xác nhận

Thông báo cần cụ thể, trung lập và có thể hành động. Một cảnh báo hữu ích cho biết tài nguyên nào bị ảnh hưởng, mức độ chắc chắn, lý do và bước tiếp theo. Tránh chỉ dùng màu sắc hoặc biểu tượng để biểu thị rủi ro; nội dung cần đọc được bằng trình đọc màn hình và hiển thị rõ trên thiết bị khác nhau.

Một số nguyên tắc giao diện:

- Đặt tên hành động và tài nguyên mục tiêu ở đầu preview.
- Phân biệt rõ thay đổi trực tiếp và ảnh hưởng gián tiếp.
- Hiển thị đơn vị tiền tệ, chu kỳ tính phí và phần chi phí chưa tính.
- Nêu danh tính và phạm vi quyền đang được sử dụng.
- Hiển thị thời điểm dữ liệu được cập nhật và khi nào preview hết hiệu lực.
- Dùng câu giải thích cụ thể cho policy deny, approval pending và dependency unknown.
- Với hành động không thể đảo ngược, yêu cầu xác nhận có chủ đích và chỉ rõ hậu quả.
- Giữ lựa chọn hủy dễ tìm và không gây áp lực xác nhận.

Ví dụ thông báo:

| Tình huống | Thông báo hữu ích |
|---|---|
| Được phép | “Bạn có quyền cập nhật deployment `orders-api` trong staging.” |
| Cần phê duyệt | “Thao tác ảnh hưởng production và cần service owner phê duyệt trước khi chạy.” |
| Vượt quota | “Yêu cầu cần 6 CPU; quota hiện tại của team còn 4 CPU. Giảm cấu hình hoặc gửi yêu cầu nâng quota.” |
| Chi phí chưa đầy đủ | “Ước tính chưa bao gồm lưu lượng outbound; chi phí thực tế có thể cao hơn.” |
| Dependency chưa rõ | “Catalog chưa có đủ dữ liệu phụ thuộc để xác định đầy đủ phạm vi tác động. Hãy kiểm tra owner và consumer trước khi tiếp tục.” |
| Preview hết hạn | “Quyền hoặc cấu hình có thể đã thay đổi. Hãy tạo preview mới trước khi xác nhận.” |

## 9. Rủi ro và cách xử lý

| Rủi ro | Hệ quả | Cách giảm thiểu |
|---|---|---|
| Hiển thị quyền dựa trên dữ liệu cache cũ | Người dùng tưởng có quyền nhưng backend từ chối, hoặc ngược lại | Ghi thời điểm và kiểm tra lại quyền khi thực thi |
| Preview không ràng buộc với tham số | Người dùng xác nhận một nội dung nhưng backend chạy nội dung khác | Gắn preview với input hash và kiểm tra payload |
| Chi phí thiếu thành phần phụ trợ | Ước tính thấp hơn chi phí thực tế đáng kể | Công khai assumptions, exclusions và nguồn giá |
| Hiển thị 0 cho chi phí chưa biết | Người dùng hiểu nhầm không phát sinh chi phí | Dùng “chưa tính” hoặc khoảng ước tính có cơ sở |
| Catalog thiếu dependency | Đánh giá thấp blast radius | Thể hiện mức độ đầy đủ dữ liệu và trạng thái chưa xác định |
| Phân loại rủi ro chỉ dựa vào số lượng tài nguyên | Bỏ qua một dịch vụ nhỏ nhưng rất quan trọng | Kết hợp criticality, dữ liệu, môi trường và quan hệ phụ thuộc |
| Preview không kiểm tra lại trước thực thi | Quyền, quota hoặc policy đã thay đổi vẫn bị sử dụng | Revalidate ở backend và hết hạn preview |
| Cảnh báo quá nhiều hoặc khó hiểu | Người dùng bỏ qua cảnh báo quan trọng | Ưu tiên theo rủi ro và cung cấp hướng dẫn cụ thể |
| Ghi lộ thông tin quyền hoặc kiến trúc | Tạo thêm bề mặt rò rỉ dữ liệu | Áp dụng authorization cả với dữ liệu preview và dependency |

## 10. Đo lường chất lượng preview

Nhóm nền tảng cần đo xem preview có giúp người dùng ra quyết định tốt hơn và giảm sự cố hay không. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ preview được tạo thành công | Khả năng tổng hợp dữ liệu từ identity, policy, catalog và pricing |
| Tỷ lệ preview phải tính lại | Mức độ thay đổi dữ liệu hoặc thời gian preview quá dài |
| Tỷ lệ từ chối sau khi xác nhận | Cho biết quyền hoặc policy thay đổi giữa preview và execution |
| Sai số ước tính chi phí | Chênh lệch giữa dự kiến và chi phí thực tế trong cùng phạm vi |
| Số lần tác động bị đánh giá thiếu | Khả năng phát hiện dependency và rủi ro |
| Tỷ lệ hành động cần rollback hoặc remediation | Chất lượng quyết định trước thao tác |
| Thời gian người dùng hoàn tất preview | Mức độ dễ hiểu và dễ sử dụng của giao diện |
| Tỷ lệ hủy sau preview | Có thể cho biết preview giúp người dùng phát hiện lựa chọn chưa phù hợp |

Không nên tối ưu để giảm tỷ lệ hủy bằng mọi giá. Nếu preview giúp người dùng nhận ra thao tác quá tốn kém hoặc ảnh hưởng lớn, việc họ hủy là một kết quả tích cực. Cần kết hợp metric với phản hồi người dùng và phân tích các trường hợp sự cố.

## Câu hỏi tự kiểm tra

1. Vì sao IDP cần hiển thị quyền hiệu lực và danh tính đang dùng trước khi thực hiện thao tác?
2. Quyền hiện có của người yêu cầu khác gì với quyền mới mà workflow sẽ cấp?
3. Một ước tính chi phí cần công bố những giả định và phần chưa tính nào?
4. Vì sao không tìm thấy dependency không có nghĩa là phạm vi tác động bằng không?
5. Khi nào một thao tác cần approval, xác thực lại hoặc xác nhận chuyên biệt?
6. Preview cần gắn với dữ liệu và phiên bản nào để tránh TOCTOU?
7. Backend cần kiểm tra lại những điều kiện nào khi người dùng xác nhận?
8. Làm thế nào để đo preview có giúp quyết định tốt hơn thay vì chỉ làm tăng thời gian thao tác?

Hiển thị quyền, chi phí dự kiến và phạm vi tác động trước thao tác giúp IDP đưa ra một lời hứa rõ ràng hơn với lập trình viên. Khi preview dựa trên dữ liệu có nguồn gốc, nêu rõ giả định và được kiểm tra lại ở backend, người dùng có thể tự phục vụ với hiểu biết tốt hơn về hậu quả, còn nhóm nền tảng có thể giảm thao tác bất ngờ và nâng chất lượng vận hành.
