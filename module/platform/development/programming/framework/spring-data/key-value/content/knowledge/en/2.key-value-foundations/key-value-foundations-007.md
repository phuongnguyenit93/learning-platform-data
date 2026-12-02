# Tính bền vững, tính nhất quán và tính sẵn sàng trong lựa chọn kho lưu trữ

Khi chọn một kho lưu trữ key–value cho ứng dụng Spring, việc lưu được một cặp khóa–giá trị mới chỉ là điều kiện ban đầu. Ứng dụng còn phải biết dữ liệu có tồn tại sau sự cố hay không, các lần đọc có nhìn thấy cập nhật mới nhất hay không và hệ thống có tiếp tục phục vụ yêu cầu khi một thành phần gặp lỗi hay không. Ba câu hỏi này tương ứng với tính bền vững (durability), tính nhất quán (consistency) và tính sẵn sàng (availability).

Spring Data KeyValue cung cấp các abstraction như repository, `KeyValueTemplate` và `KeyValueAdapter` để mã ứng dụng thao tác với entity theo mô hình key–value. Những abstraction này giúp thống nhất cách truy cập dữ liệu, nhưng không tự quyết định dữ liệu được ghi xuống đĩa, được nhân bản, được đồng bộ hay được phục hồi ra sao. Các bảo đảm đó đến từ adapter, backend, cấu hình triển khai và cả cách ứng dụng xử lý lỗi.

## Ba thuộc tính cần đánh giá

### Tính bền vững: dữ liệu có còn sau khi ghi thành công?

Tính bền vững mô tả khả năng giữ lại một cập nhật đã được xác nhận ngay cả khi xảy ra sự cố. Cần làm rõ “sự cố” ở mức nào:

- Tiến trình ứng dụng dừng hoặc khởi động lại.
- Máy chủ hoặc container bị thay thế.
- Hệ điều hành hoặc máy chủ gặp lỗi trước khi dữ liệu được ghi hoàn tất.
- Một ổ đĩa hoặc một vùng triển khai bị mất.
- Nhiều bản sao dữ liệu gặp sự cố trong cùng một khoảng thời gian.

Một thao tác `save` trả về thành công chỉ cho biết lời gọi đã hoàn tất theo hợp đồng của thành phần đang dùng. Nó không tự chứng minh dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ. Backend có thể xác nhận sau khi ghi vào bộ nhớ, sau khi ghi vào log, sau khi flush xuống đĩa hoặc sau khi một số bản sao đã nhận dữ liệu. Mỗi chính sách tạo ra mức bảo vệ và độ trễ khác nhau.

Sao lưu cũng là một phần của chiến lược bảo vệ dữ liệu, nhưng sao lưu không đồng nghĩa với durability của từng lần ghi. Một bản sao lưu được tạo định kỳ có thể giúp phục hồi sau thảm họa, song các cập nhật sau thời điểm sao lưu có thể bị mất. Cần biết rõ tần suất sao lưu, thời gian lưu bản sao và quy trình phục hồi.

Với `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ của tiến trình. Khi tiến trình kết thúc và map được tạo lại, dữ liệu trong map cũ không được khôi phục tự động. Adapter này phù hợp khi dữ liệu có thể tái tạo hoặc chỉ cần tồn tại trong vòng đời tiến trình; nó không đáp ứng yêu cầu lưu trữ bền vững qua lần khởi động lại.

### Tính nhất quán: các lần đọc nhìn thấy dữ liệu như thế nào?

Tính nhất quán mô tả quan hệ giữa các thao tác đọc và ghi, đặc biệt khi có nhiều yêu cầu đồng thời hoặc nhiều bản sao backend. Khi thiết kế, cần hỏi một lần đọc sau khi ghi có phải nhìn thấy giá trị vừa ghi hay không, và hai người dùng cập nhật cùng một key thì kết quả được quyết định như thế nào.

Một số cách diễn đạt thường gặp:

- **Read-after-write:** sau khi một client ghi thành công, lần đọc tiếp theo của client đó nhìn thấy cập nhật vừa ghi.
- **Strong consistency / linearizability:** các thao tác được quan sát như thể chúng xảy ra theo một thứ tự tuần tự duy nhất, phù hợp với thứ tự thực tế của các thao tác không chồng lấn.
- **Eventual consistency:** nếu không có cập nhật mới và hệ thống tiếp tục hoạt động, các bản sao cuối cùng sẽ hội tụ về cùng một giá trị; trong thời gian hội tụ, một lần đọc có thể nhận giá trị cũ.

Không phải mọi hệ thống đều cung cấp cùng một mức nhất quán cho mọi thao tác. Một số backend có thể bảo đảm mạnh khi đọc ghi trên một node, nhưng có độ trễ đồng bộ giữa các replica. Một số backend ưu tiên tiếp tục nhận yêu cầu ở nhiều node và chấp nhận việc đọc tạm thời thấy dữ liệu cũ.

Với mô hình key–value, việc ghi một key thường dễ mô tả hơn một quy tắc nghiệp vụ liên quan đến nhiều key. Ví dụ, cập nhật số dư và ghi một giao dịch chuyển tiền là hai thay đổi cần được phối hợp. Nếu ứng dụng ghi hai key riêng biệt mà backend không cung cấp transaction hoặc cơ chế nguyên tử phù hợp, lỗi giữa hai lần ghi có thể để lại trạng thái một phần. Repository hay `KeyValueTemplate` không tự tạo ra transaction xuyên nhiều key nếu adapter/backend không hỗ trợ.

Khi nhiều yêu cầu cùng cập nhật một key, cần xác định chính sách xử lý xung đột: ghi sau cùng thắng, kiểm tra phiên bản trước khi ghi, dùng thao tác compare-and-set, khóa hoặc một cơ chế nguyên tử khác. Nếu chỉ đọc giá trị rồi ghi giá trị mới, hai yêu cầu đồng thời có thể cùng đọc một phiên bản và ghi đè kết quả của nhau (lost update).

### Tính sẵn sàng: hệ thống có thể tiếp tục trả lời yêu cầu?

Tính sẵn sàng phản ánh khả năng hệ thống đáp ứng yêu cầu trong giới hạn thời gian đã định, kể cả khi một thành phần bị lỗi. Một tiến trình đang chạy không đồng nghĩa toàn bộ dịch vụ có tính sẵn sàng cao: backend có thể mất kết nối, node có thể quá tải, mạng có thể bị phân vùng hoặc thao tác có thể vượt thời gian chờ.

Các biện pháp như nhiều replica, tự động chuyển node, cân bằng tải, timeout hợp lý và phục hồi sau lỗi có thể cải thiện khả năng phục vụ. Tuy nhiên, nhân bản dữ liệu cũng đặt ra câu hỏi về tính nhất quán: replica có thể chưa nhận cập nhật mới nhất khi một node khác xác nhận ghi.

Một `MapKeyValueAdapter` trong mỗi tiến trình có thể tiếp tục phục vụ thao tác cục bộ khi tiến trình đó còn hoạt động. Nhưng hai instance ứng dụng sẽ có hai vùng map riêng; một instance không tự nhìn thấy cập nhật của instance kia. Nếu instance khởi động lại, dữ liệu cục bộ cũng mất. Vì vậy, tăng số replica của ứng dụng không biến map cục bộ thành một kho key–value phân tán có tính sẵn sàng cao.

## Đặt ba thuộc tính cạnh nhau

| Thuộc tính | Câu hỏi cần trả lời | Bằng chứng cần tìm |
|---|---|---|
| Tính bền vững | Ghi thành công rồi gặp sự cố thì dữ liệu còn không? | Cơ chế ghi bền vững, nhân bản, sao lưu và kết quả phục hồi |
| Tính nhất quán | Các client nhìn thấy cập nhật theo quy tắc nào? | Mức nhất quán, hành vi đọc/ghi, xử lý cập nhật đồng thời |
| Tính sẵn sàng | Khi node hoặc mạng gặp lỗi, yêu cầu còn được xử lý không? | Replica, failover, timeout, mục tiêu phục hồi và kết quả kiểm thử lỗi |

Ba thuộc tính có liên hệ nhưng không thể thay thế cho nhau. Một backend có thể giữ dữ liệu rất bền vững nhưng tạm thời không thể truy cập. Một dịch vụ có thể phản hồi nhanh và liên tục nhưng xác nhận ghi trước khi dữ liệu được lưu bền vững. Một hệ thống có thể duy trì phục vụ trong lúc mạng bị phân vùng nhưng một số lần đọc nhận dữ liệu chưa cập nhật.

## CAP và sự đánh đổi khi có phân vùng mạng

CAP thường được dùng để thảo luận về hệ thống dữ liệu phân tán. Ba khái niệm trong CAP là:

- **Consistency:** trong ngữ cảnh CAP, tính nhất quán thường được hiểu là bảo đảm nhất quán mạnh theo mô hình linearizability.
- **Availability:** mọi yêu cầu gửi đến một node không bị lỗi đều nhận được phản hồi hợp lệ trong thời gian hữu hạn.
- **Partition tolerance:** hệ thống tiếp tục vận hành khi các node không thể liên lạc với nhau do lỗi mạng.

Khi một hệ thống phân tán gặp phân vùng mạng, nó phải lựa chọn cách xử lý yêu cầu để cân bằng giữa tính nhất quán mạnh và tính sẵn sàng. Một phía có thể từ chối hoặc chờ một số yêu cầu để tránh trả về dữ liệu không nhất quán; phía kia có thể tiếp tục nhận yêu cầu và chấp nhận rằng các replica tạm thời có giá trị khác nhau.

Không nên rút gọn CAP thành câu “mọi hệ thống chỉ chọn được hai trong ba thuộc tính” rồi áp dụng máy móc cho mọi tình huống. Điểm cần xem xét là hành vi của hệ thống khi phân vùng mạng thực sự xảy ra. CAP cũng không mô tả đầy đủ durability, hiệu năng, transaction, khả năng phục hồi hay mọi mức nhất quán mà một backend có thể cung cấp.

Đối với ứng dụng dùng Spring Data KeyValue, CAP không phải thuộc tính do repository hoặc template lựa chọn. Đây là hệ quả của kiến trúc phân tán và chính sách của backend. Cần đọc hợp đồng của adapter và hệ thống lưu trữ được triển khai để biết yêu cầu nào được tiếp tục, yêu cầu nào bị từ chối và dữ liệu nào có thể tạm thời chưa đồng bộ.

## Spring Data KeyValue bảo đảm điều gì?

Có thể xem các lớp trong Spring Data KeyValue như các tầng có trách nhiệm khác nhau:

| Tầng | Trách nhiệm chính | Điều cần kiểm tra thêm |
|---|---|---|
| Entity và mapping metadata | Xác định kiểu entity, ID và keyspace | Quy tắc ID, thay đổi schema và ánh xạ |
| Repository | Cung cấp API thao tác ở mức domain | Cách truy vấn được hỗ trợ và ngoại lệ được trả về |
| `KeyValueTemplate` | Điều phối thao tác qua `KeyValueOperations` | Ngữ nghĩa của từng thao tác và cách xử lý lỗi |
| `KeyValueAdapter` | Kết nối abstraction với backend | Khả năng nguyên tử, transaction, truy vấn và đồng thời |
| Backend | Thực hiện lưu trữ và phục vụ dữ liệu | Durability, consistency, availability, backup và recovery |

Ví dụ, một repository có thể khai báo thao tác lưu và tìm entity:

```java
public interface SessionRepository
        extends KeyValueRepository<Session, String> {
}
```

Mã ứng dụng có thể gọi `save(session)` rồi `findById(session.getId())`. Giao diện này không cho biết bản ghi đã được flush xuống đĩa, đã được nhân bản đến bao nhiêu node hay một lần đọc từ replica khác sẽ thấy giá trị nào. Muốn trả lời các câu hỏi đó phải xem adapter và backend cụ thể.

Tương tự, việc thay `MapKeyValueAdapter` bằng một adapter khác có thể giữ lại phần lớn cách viết repository, nhưng không có nghĩa các đặc tính vận hành được giữ nguyên. Backend mới có thể có độ trễ khác, cách xử lý xung đột khác, giới hạn kích thước value khác hoặc hỗ trợ transaction khác. Khi đổi adapter, cần đánh giá lại các giả định mà ứng dụng đang dựa vào.

## Chọn kho lưu trữ theo yêu cầu ứng dụng

Không có một lựa chọn phù hợp cho mọi workload. Hãy bắt đầu bằng cách xác định hậu quả nếu dữ liệu bị mất, nếu đọc phải chờ đồng bộ hoặc nếu dịch vụ tạm thời không phản hồi.

| Tình huống | Ưu tiên thường gặp | Hướng lựa chọn |
|---|---|---|
| Dữ liệu mẫu, dữ liệu thử nghiệm hoặc cache có thể tái tạo | Đơn giản, tốc độ và chi phí thấp | Map trong bộ nhớ có thể đủ nếu phạm vi chỉ là một tiến trình |
| Dữ liệu nghiệp vụ phải còn sau khi khởi động lại | Durability và backup | Backend có lưu trữ bền vững, chính sách xác nhận ghi rõ ràng và quy trình phục hồi |
| Nhiều instance cùng đọc ghi một tập dữ liệu | Chia sẻ dữ liệu và kiểm soát cập nhật đồng thời | Backend dùng chung có quy tắc consistency và thao tác nguyên tử đáp ứng workload |
| Dịch vụ cần tiếp tục hoạt động khi một node hỏng | Availability và recovery | Backend có replica, failover được kiểm thử và mục tiêu phục hồi phù hợp |
| Dữ liệu nhạy cảm với thứ tự cập nhật hoặc invariant nghiệp vụ | Consistency và atomicity | Backend cung cấp mức nhất quán, transaction hoặc cơ chế đồng bộ đáp ứng invariant |

Ví dụ, một cache có thể chấp nhận mất dữ liệu khi khởi động lại nếu ứng dụng có thể nạp lại từ nguồn chính. Trong trường hợp đó, Map adapter có thể hữu ích cho kiểm thử hoặc cache cục bộ của một instance. Ngược lại, nếu key–value lưu trạng thái đơn hàng mà mất cập nhật đã xác nhận sẽ gây sai lệch nghiệp vụ, một map trong bộ nhớ không đáp ứng yêu cầu durability. Nếu nhiều instance cùng cập nhật trạng thái đơn hàng, còn phải xem xét consistency và cách giải quyết ghi đồng thời.

Với dữ liệu phiên đăng nhập, quyết định có thể khác tùy việc người dùng có chấp nhận đăng nhập lại khi instance khởi động lại hay không, phiên có cần dùng chung giữa nhiều instance không và hệ thống có yêu cầu thu hồi phiên ngay lập tức không. Cùng một kiểu entity vẫn có thể cần backend khác nhau khi yêu cầu vận hành thay đổi.

## Đánh giá bằng tình huống lỗi

Đọc tài liệu backend là bước đầu; cần xác minh hành vi bằng thử nghiệm có kiểm soát trên cấu hình gần với môi trường triển khai.

| Tình huống thử nghiệm | Điều cần quan sát | Thuộc tính được kiểm tra |
|---|---|---|
| Ghi một key, nhận xác nhận, rồi khởi động lại tiến trình | Giá trị có còn sau khi khởi động không? | Durability |
| Ghi dữ liệu rồi làm mất node đang giữ dữ liệu | Có thể đọc lại từ node khác hay khôi phục từ bản sao lưu không? | Durability và availability |
| Hai client cập nhật cùng một key đồng thời | Kết quả có mất cập nhật hoặc vi phạm quy tắc nghiệp vụ không? | Consistency |
| Đọc từ replica ngay sau khi ghi | Có thể đọc giá trị cũ trong bao lâu? | Consistency |
| Ngắt kết nối mạng giữa các node | Yêu cầu được phục vụ, chờ hay bị từ chối? | Availability và consistency |
| Phục hồi từ bản sao lưu | Dữ liệu mất tối đa bao lâu và dịch vụ cần bao lâu để hoạt động lại? | Recovery và durability |

Khi đánh giá, cần ghi lại phiên bản backend, cấu hình replica, chính sách xác nhận ghi, timeout và cách tạo lỗi. Nếu chỉ thử trên một tiến trình cục bộ, kết quả không thể đại diện cho hành vi khi có nhiều node hoặc phân vùng mạng.

Hai chỉ số phục hồi thường hữu ích là:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được biểu diễn bằng khoảng thời gian giữa thời điểm phục hồi và thời điểm xảy ra sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa có thể chấp nhận để khôi phục dịch vụ sau sự cố.

RPO và RTO là mục tiêu vận hành cần thống nhất với nghiệp vụ. Chúng giúp chuyển yêu cầu chung như “không được mất dữ liệu” hoặc “phải hoạt động liên tục” thành tiêu chí có thể kiểm tra. Một backend có tính năng backup hoặc failover không tự động đáp ứng mục tiêu nếu quy trình phục hồi chưa được diễn tập.

## Checklist trước khi chốt adapter

Trước khi chọn adapter cho một loại dữ liệu, hãy xác định:

1. Dữ liệu có thể tái tạo hay phải tồn tại qua lần khởi động lại và sự cố máy chủ?
2. Ứng dụng cần đọc thấy cập nhật mới nhất ngay lập tức hay có thể chấp nhận dữ liệu cũ trong một khoảng thời gian?
3. Có nhiều client hoặc nhiều instance cùng cập nhật một key không? Cơ chế nào ngăn lost update?
4. Một thao tác nghiệp vụ có cập nhật nhiều key cần tính nguyên tử không?
5. Khi backend hoặc mạng gặp lỗi, ứng dụng cần tiếp tục phục vụ, chờ hay từ chối yêu cầu?
6. RPO, RTO, thời gian phản hồi và chi phí vận hành được chấp nhận là bao nhiêu?
7. Đã thử khởi động lại, mất node, phân vùng mạng, cập nhật đồng thời và phục hồi backup chưa?

Sau khi trả lời, hãy kiểm tra xem adapter có thực sự cung cấp các bảo đảm cần thiết và ứng dụng có xử lý đúng các lỗi còn lại hay không. Không nên suy ra các bảo đảm từ tên repository, template hoặc từ việc một lời gọi `save` đã trả về thành công.

## Kết luận

Tính bền vững trả lời dữ liệu có được giữ lại sau sự cố hay không; tính nhất quán trả lời các client nhìn thấy và cập nhật dữ liệu theo quy tắc nào; tính sẵn sàng trả lời dịch vụ có tiếp tục đáp ứng yêu cầu khi thành phần gặp lỗi hay không. Khi dùng Spring Data KeyValue, repository và `KeyValueTemplate` giúp tổ chức cách truy cập, còn adapter và backend quyết định phần lớn ngữ nghĩa lưu trữ và vận hành. Lựa chọn đúng cần dựa trên hậu quả của mất dữ liệu, độ trễ chấp nhận được, cách xử lý cập nhật đồng thời và mục tiêu phục hồi của ứng dụng.
