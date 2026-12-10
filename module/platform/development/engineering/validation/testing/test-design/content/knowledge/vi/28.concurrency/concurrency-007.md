# Phân biệt nhiều kết quả hợp lệ với kết quả vi phạm hợp đồng

Khi nhiều thao tác chạy đồng thời, thứ tự thực thi có thể thay đổi giữa các lần chạy. Hai request cùng đọc và cập nhật một tài nguyên có thể được xử lý theo nhiều lịch xen kẽ khác nhau. Vì vậy, một test concurrency tốt không nhất thiết mong đợi một kết quả duy nhất. Nó cần xác định tập kết quả được hợp đồng cho phép, rồi kiểm tra mọi kết quả quan sát được có thuộc tập đó hay không.

Thách thức là phân biệt tính không xác định hợp lệ với lỗi. Hai thao tác có thể hoàn tất theo thứ tự khác nhau mà vẫn đúng; nhưng hệ thống không được làm mất cập nhật, tạo dữ liệu trùng, vượt giới hạn tồn kho hoặc để trạng thái vi phạm bất biến. Nếu test chỉ so sánh với một kết quả cố định, nó có thể báo lỗi giả khi một lịch hợp lệ xảy ra. Nếu test chấp nhận quá rộng, nó có thể bỏ lọt race condition.

Bài học này hướng dẫn cách mô tả hợp đồng cho thao tác đồng thời, xác định nhiều kết quả hợp lệ, phân tích lịch thực thi và thiết kế oracle kiểm tra tính đúng đắn. Trọng tâm là dùng lịch sử thao tác, quan hệ thứ tự, bất biến và mô hình nhất quán để chấp nhận tính không xác định có căn cứ, đồng thời phát hiện các kết quả không thể xảy ra theo hợp đồng.

## 1. Vì sao một thao tác đồng thời có thể có nhiều kết quả hợp lệ?

Concurrency xảy ra khi nhiều thao tác có khoảng thời gian thực thi chồng lấn. Hệ điều hành, runtime, database hoặc dịch vụ phân tán có thể xen kẽ các bước theo nhiều cách.

Ví dụ, hai người dùng cùng đọc số chỗ còn lại của một lớp là 1, rồi cùng gửi yêu cầu đăng ký. Nếu hệ thống xử lý mỗi request theo một giao dịch nguyên tử, chỉ một đăng ký được thành công. Người dùng thắng cuộc có thể thay đổi giữa các lần chạy; kết quả về danh tính người thắng không xác định trước, nhưng số đăng ký thành công phải đúng một.

Đây là điểm cần tách biệt:

- **Kết quả không xác định trước:** thao tác nào thắng, ID nào được cấp, request nào hoàn tất trước.
- **Kết quả không được phép:** cả hai cùng chiếm chỗ cuối cùng, số chỗ thành âm hoặc có hai bản ghi cho cùng một đăng ký.

Một test không nên cố định người dùng nào phải thắng nếu hợp đồng không quy định ưu tiên. Nó phải kiểm tra những thuộc tính luôn đúng bất kể lịch thực thi.

### 1.1. Lịch thực thi (schedule)

Lịch thực thi là cách các bước của nhiều luồng hoặc thao tác được xen kẽ. Giả sử hai thao tác cùng tăng một bộ đếm:

~~~text
Luồng A                 Luồng B
------                  ------
Đọc counter = 0
                        Đọc counter = 0
Tính 0 + 1
                        Tính 0 + 1
Ghi counter = 1
                        Ghi counter = 1
~~~

Kết quả cuối là 1 dù có hai lần tăng. Đây là lost update: một cập nhật bị ghi đè. Nếu hợp đồng yêu cầu mỗi thao tác tăng được tính đúng một lần, kết quả này là vi phạm.

Với thao tác tăng nguyên tử, hệ thống có thể sắp xếp hai lần tăng theo một trong hai thứ tự:

~~~text
counter = 0
A: increment -> 1
B: increment -> 2
~~~

hoặc:

~~~text
counter = 0
B: increment -> 1
A: increment -> 2
~~~

Cả hai lịch đều hợp lệ. Giá trị cuối phải là 2.

### 1.2. Race condition và data race

Hai khái niệm liên quan nhưng không đồng nghĩa:

- **Race condition:** tính đúng đắn phụ thuộc vào thứ tự hoặc thời điểm các thao tác.
- **Data race:** trong mô hình bộ nhớ của một ngôn ngữ/runtime, nhiều luồng truy cập cùng vị trí nhớ đồng thời, có ít nhất một thao tác ghi và thiếu đồng bộ cần thiết.

Một chương trình có data race thường là lỗi, nhưng race condition có thể xảy ra ngay cả khi không có data race ở mức bộ nhớ, ví dụ hai giao dịch database cùng kiểm tra điều kiện rồi cập nhật tài nguyên. Ngược lại, một race condition nghiệp vụ có thể xuất hiện qua nhiều service và queue mà không có truy cập bộ nhớ dùng chung.

Test cần kiểm tra cả tính an toàn ở mức dữ liệu và tính đúng đắn nghiệp vụ.

## 2. Bắt đầu từ hợp đồng đồng thời

Không thể quyết định kết quả nào hợp lệ nếu hợp đồng chỉ nói chung chung rằng API “hỗ trợ nhiều request cùng lúc”. Cần xác định hành vi phải được bảo đảm khi thao tác chồng lấn.

Một hợp đồng đồng thời nên mô tả:

- Trạng thái ban đầu và miền dữ liệu.
- Các thao tác có thể chạy đồng thời.
- Tiền điều kiện và quyền thực hiện.
- Kết quả hoặc tác động của từng thao tác.
- Tính nguyên tử của thao tác.
- Quy tắc thứ tự hoặc ưu tiên nếu có.
- Mức nhất quán được cam kết khi đọc.
- Các bất biến phải luôn được giữ.
- Cách xử lý retry, timeout và request trùng.
- Thời hạn hội tụ nếu dữ liệu được cập nhật bất đồng bộ.

### 2.1. Bất biến là điều kiện đúng với mọi lịch hợp lệ

Bất biến (invariant) là thuộc tính phải giữ trong mọi trạng thái mà hợp đồng cho phép.

Ví dụ với lớp học có sức chứa N:

- Số chỗ đã đăng ký không vượt N.
- Số chỗ còn lại không âm.
- Một học viên không có hai đăng ký active cho cùng lớp.
- Một request được xác nhận tương ứng với đúng một bản ghi đăng ký.
- Số chỗ còn lại bằng sức chứa trừ số đăng ký đang chiếm chỗ, theo quy tắc trạng thái.

Bất biến mạnh hơn một expected value đơn lẻ vì nó áp dụng cho nhiều lịch và nhiều bộ dữ liệu.

### 2.2. Phân biệt kết quả và thứ tự

Hợp đồng có thể quy định kết quả nhưng không quy định thứ tự hoàn tất. Ví dụ, hai request độc lập có thể hoàn tất theo bất kỳ thứ tự nào.

Hợp đồng khác có thể yêu cầu thứ tự cụ thể:

- Một thao tác đọc sau khi thao tác ghi đã hoàn tất phải nhìn thấy giá trị mới.
- Lệnh hủy sau lệnh tạo không được làm tài nguyên trở lại trạng thái đã tạo.
- Sự kiện có cùng khóa phải được xử lý theo thứ tự phát sinh.
- Một giao dịch đã commit phải không bị một thao tác cũ ghi đè.

Test phải phân biệt điều gì được cam kết và điều gì được để cho scheduler quyết định.

## 3. Xác định tập kết quả hợp lệ

Thay vì viết một expected result duy nhất, hãy mô tả tập kết quả hoặc điều kiện chấp nhận. Tập này có thể là:

- Một tập giá trị hữu hạn.
- Một tập trạng thái cuối.
- Một điều kiện logic.
- Một tập lịch sử có thể được giải thích bằng mô hình tuần tự.
- Một miền kết quả kèm giới hạn thời gian.
- Một tổ hợp giữa kết quả, trạng thái lưu và tác động phụ.

Ví dụ, hai request cùng tạo tài nguyên với mã tự sinh. ID cụ thể không biết trước, nhưng hợp đồng yêu cầu:

- Cả hai request thành công nếu không có ràng buộc xung đột.
- Hai ID khác nhau.
- Hai tài nguyên tồn tại và gắn đúng người tạo.
- Không có bản ghi thứ ba.
- Mỗi response chứa ID tương ứng với tài nguyên đã tạo.

### 3.1. Ví dụ bộ đếm nguyên tử

Giả sử counter ban đầu là 10 và hai thao tác increment chạy đồng thời. Hợp đồng quy định mỗi thao tác tăng đúng 1 và trả về giá trị sau khi tăng.

Các kết quả response hợp lệ là:

| Thao tác | Response có thể nhận |
|---|---:|
| A | 11 |
| B | 12 |

hoặc:

| Thao tác | Response có thể nhận |
|---|---:|
| A | 12 |
| B | 11 |

Tập kết quả hợp lệ là hai hoán vị của 11 và 12, với điều kiện:

- Hai response khác nhau.
- Giá trị cuối là 12.
- Không có thao tác tăng nào bị mất.
- Mỗi thao tác chỉ được tính một lần.

Kết quả A=11, B=11 và counter cuối=11 là vi phạm, dù từng response riêng lẻ có vẻ hợp lý.

### 3.2. Ví dụ thao tác độc lập

Hai request cập nhật hai hồ sơ khác nhau. Nếu không có ràng buộc chung, thứ tự hoàn tất không quan trọng. Kết quả hợp lệ là cả hai cập nhật được lưu đúng.

Test không cần ép A hoàn tất trước B. Nó cần xác minh cả hai thay đổi tồn tại và không ghi đè nhầm lên nhau.

### 3.3. Ví dụ một trong hai thao tác được phép thắng

Hai request cùng đặt tên duy nhất là `course-code-01`. Hợp đồng quy định giá trị phải duy nhất.

Có thể có hai kết quả hợp lệ:

- Request A thành công, B nhận lỗi conflict.
- Request B thành công, A nhận lỗi conflict.

Trong cả hai trường hợp:

- Chỉ một bản ghi mang mã đó tồn tại.
- Không có bản ghi trùng.
- Request thất bại không tạo dữ liệu một phần.
- Lỗi conflict có cấu trúc theo hợp đồng.

Không nên yêu cầu A luôn thắng trừ khi có quy tắc ưu tiên cụ thể.

## 4. Kết quả hợp lệ và vi phạm hợp đồng

Một cách hữu ích là lập bảng phân biệt theo từng thuộc tính được quan sát.

| Tình huống | Có thể hợp lệ khi | Vi phạm khi |
|---|---|---|
| Request A hoàn tất trước B | Hai thao tác không có thứ tự bắt buộc | Hợp đồng yêu cầu B phụ thuộc A đã commit |
| A hoặc B thắng cuộc | Hợp đồng không quy định ưu tiên | Có quy tắc ưu tiên nhưng hệ thống chọn sai |
| Đọc thấy giá trị cũ | Hợp đồng cho phép eventual consistency trong khoảng thời gian xác định | Đã vượt SLA hoặc yêu cầu read-your-writes |
| Hai response có thứ tự khác nhau | Các thao tác chồng lấn và không có thứ tự cam kết | Thao tác không chồng lấn bị đảo thứ tự trái hợp đồng |
| Một request nhận conflict | Ràng buộc duy nhất chỉ cho phép một thao tác thành công | Cả hai thành công tạo duplicate |
| Retry nhận response đã xử lý | Idempotency key yêu cầu trả lại kết quả cũ | Retry tạo thêm tác động nghiệp vụ |
| Deadlock khiến một giao dịch retry | Hợp đồng cho phép retry có kiểm soát | Giao dịch mất dữ liệu hoặc lỗi không được xử lý |

Không có một kết quả “đúng” cho mọi hệ thống. Điều kiện chấp nhận phải bắt nguồn từ hợp đồng API, mức nhất quán database, quy tắc nghiệp vụ và giới hạn vận hành.

## 5. Dùng lịch sử thao tác để đánh giá tính đúng đắn

Khi kiểm thử concurrency, chỉ nhìn trạng thái cuối đôi khi chưa đủ. Hai lịch sử khác nhau có thể kết thúc ở cùng một giá trị nhưng một lịch sử đã trả response sai tại thời điểm thao tác.

Một lịch sử (history) ghi nhận các thao tác gọi và phản hồi, thường gồm:

- Client hoặc thread thực hiện.
- Tên thao tác.
- Đối số.
- Thời điểm bắt đầu gọi.
- Thời điểm nhận phản hồi.
- Kết quả hoặc lỗi.
- Mã request, transaction hoặc idempotency key nếu có.

Ví dụ:

~~~text
A: invoke readBalance(account-1)
B: invoke deposit(account-1, 50)
B: return success
A: return 100
~~~

Nếu số dư ban đầu là 100 và deposit đã hoàn tất trước khi readBalance trả về, kết quả đọc 100 có thể vi phạm hợp đồng linearizable. Nếu hai thao tác chồng lấn và readBalance hoàn tất trước deposit, kết quả 100 có thể hợp lệ. Cần xem thời điểm gọi và trả về, không chỉ thứ tự log được ghi.

### 5.1. Thời gian gọi và thời gian hoàn tất

Một thao tác có:

- Invocation: thời điểm client bắt đầu gọi.
- Response: thời điểm client nhận kết quả.

Nếu response của A xảy ra trước invocation của B, A hoàn tất trước khi B bắt đầu. Một hợp đồng linearizable yêu cầu thứ tự tuần tự hóa phải giữ quan hệ thời gian thực này.

Nếu khoảng thời gian hai thao tác chồng lấn, hệ thống có thể chọn một thứ tự tuần tự hóa phù hợp với hợp đồng.

### 5.2. Lịch sử hoàn tất và thao tác đang chạy

Khi test kết thúc, một số thao tác có thể vẫn đang chạy hoặc timeout. Không được tự xem timeout là thất bại hay thành công nghiệp vụ.

Cần ghi:

- Client có nhận response không?
- Server có commit trước timeout không?
- Retry có dùng cùng idempotency key không?
- Có thể tra cứu trạng thái giao dịch không?
- Hợp đồng định nghĩa timeout là trạng thái không xác định hay lỗi chắc chắn chưa commit?

Một timeout ở phía client không chứng minh server chưa thực hiện thao tác. Đây là lý do test retry và idempotency cần kiểm tra trạng thái lưu thực tế.

## 6. Linearizability: mỗi thao tác như thể xảy ra tại một thời điểm nguyên tử

Linearizability là một tiêu chí nhất quán mạnh cho các thao tác đồng thời. Mỗi thao tác có thể được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc gọi và lúc trả về, và thứ tự đó phải giữ quan hệ thời gian thực của các thao tác không chồng lấn.

Nói cách khác, một lịch sử concurrent phải tương đương với một thứ tự tuần tự hợp lệ, đồng thời không được đảo thứ tự của hai thao tác mà thao tác trước đã hoàn tất trước khi thao tác sau bắt đầu.

### 6.1. Ví dụ hợp lệ

Ban đầu counter=0. Hai thao tác increment nguyên tử A và B chạy chồng lấn.

Lịch sử:

~~~text
A: invoke increment()
B: invoke increment()
A: return 1
B: return 2
~~~

Có thể giải thích bằng thứ tự tuần tự A rồi B. Nếu response đổi thành B trả 1 và A trả 2, có thể giải thích bằng B rồi A. Cả hai hợp lệ vì thao tác chồng lấn.

### 6.2. Ví dụ vi phạm

~~~text
A: invoke increment()
A: return 1
B: invoke increment()
B: return 1
~~~

Nếu counter ban đầu bằng 0 và increment phải tăng nguyên tử, không có thứ tự tuần tự nào giải thích được cả hai response. B bắt đầu sau khi A đã hoàn tất nhưng vẫn nhận giá trị 1. Đây là vi phạm.

### 6.3. Linearizability không phải yêu cầu mặc định cho mọi hệ thống

Một số hệ thống chấp nhận đọc dữ liệu cũ trong một khoảng thời gian, hoặc chỉ bảo đảm eventual consistency. Không nên áp dụng oracle linearizability cho hệ thống không cam kết mức nhất quán đó.

Trước khi dùng linearizability checker, cần xác định:

- Operation nào được cam kết linearizable?
- Phạm vi tài nguyên hoặc khóa nào?
- Read và write có cùng mức nhất quán không?
- Có cache hoặc replica đọc trễ không?
- Thao tác bất đồng bộ được xem là hoàn tất ở thời điểm nào?

## 7. Serializability và isolation của database

Serializability là thuộc tính của các giao dịch: kết quả thực thi đồng thời tương đương với một thứ tự tuần tự nào đó. Nó thường được dùng để mô tả mức cô lập giao dịch database.

Linearizability và serializability có liên quan nhưng khác nhau:

- Serializability tập trung vào tính tương đương với thứ tự tuần tự của giao dịch.
- Linearizability còn yêu cầu giữ thứ tự thời gian thực giữa các thao tác không chồng lấn.
- Một database có serializable transaction không tự động có nghĩa mọi cache hoặc API đọc đều linearizable.

Test cần theo mức isolation và semantics thực tế mà hệ thống cam kết.

### 7.1. Các anomaly thường cần kiểm tra

| Anomaly | Mô tả | Rủi ro |
|---|---|---|
| Dirty read | Đọc dữ liệu chưa commit từ giao dịch khác | Sử dụng trạng thái có thể bị rollback |
| Non-repeatable read | Đọc cùng hàng hai lần thấy giá trị khác | Tính toán dựa trên snapshot không ổn định |
| Phantom read | Cùng truy vấn điều kiện trả tập hàng khác | Tổng hợp hoặc kiểm tra điều kiện bị thay đổi |
| Lost update | Một cập nhật ghi đè cập nhật khác | Mất thay đổi |
| Write skew | Các giao dịch cập nhật các hàng khác nhau nhưng cùng phá invariant | Vi phạm quy tắc liên kết |
| Read skew | Đọc các giá trị từ những thời điểm không nhất quán | Tạo quyết định từ trạng thái không đồng bộ |

Mức isolation cụ thể có thể ngăn một số anomaly và cho phép một số anomaly khác. Cần đọc tài liệu của database, cấu hình và cách ứng dụng sử dụng transaction; không suy luận chỉ từ tên mức isolation.

### 7.2. Ví dụ write skew

Giả sử một ca trực cần ít nhất một bác sĩ trực. Có hai bác sĩ A và B, cả hai đang trực.

Hai giao dịch cùng kiểm tra số người trực là 2:

- Giao dịch A tắt trạng thái trực của A.
- Giao dịch B tắt trạng thái trực của B.

Nếu cả hai đọc cùng snapshot rồi cập nhật hai hàng khác nhau, cả hai có thể commit, khiến số người trực bằng 0. Mỗi giao dịch riêng lẻ đã thấy điều kiện hợp lệ, nhưng kết quả tổng thể vi phạm invariant.

Test cần tạo đồng thời hai giao dịch và kiểm tra invariant cuối: luôn còn ít nhất một người trực. Chỉ kiểm tra từng response thành công hoặc từng hàng được cập nhật sẽ bỏ lọt lỗi.

### 7.3. Deadlock và retry

Deadlock có thể xảy ra khi các giao dịch giữ khóa theo thứ tự khác nhau. Database thường chọn một giao dịch làm nạn nhân và rollback giao dịch đó.

Một kết quả hợp lệ có thể gồm:

- Một giao dịch commit.
- Giao dịch còn lại nhận lỗi deadlock và được retry.
- Sau retry, cả hai tác động nghiệp vụ cuối cùng được áp dụng đúng một lần.

Test cần xác minh:

- Deadlock được nhận diện và phân loại.
- Retry chỉ áp dụng cho lỗi phù hợp.
- Transaction bị rollback không để lại dữ liệu một phần.
- Retry không nhân đôi tác động.
- Có giới hạn retry và cách báo lỗi cuối cùng.

Không nên yêu cầu mọi request concurrent đều thành công ngay lần đầu nếu hợp đồng cho phép deadlock retry.

## 8. Mô hình nhất quán trong hệ thống phân tán

Trong hệ thống phân tán, dữ liệu có thể được sao chép giữa nhiều node hoặc cập nhật bất đồng bộ. Một lần đọc có thể thấy giá trị cũ trong một khoảng thời gian mà vẫn phù hợp hợp đồng.

Cần phân biệt các mức bảo đảm:

- **Strong consistency / linearizable read:** đọc phản ánh thứ tự cập nhật theo cam kết mạnh.
- **Eventual consistency:** nếu không có cập nhật mới và hệ thống tiếp tục hoạt động, các replica cuối cùng hội tụ.
- **Read-your-writes:** client nhìn thấy cập nhật của chính mình sau khi ghi thành công theo điều kiện hợp đồng.
- **Monotonic reads:** một client không nhìn thấy dữ liệu lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới hơn.
- **Causal consistency:** các thao tác có quan hệ nhân quả được quan sát theo thứ tự tương ứng.

Không phải mọi hệ thống hỗ trợ tất cả các bảo đảm này. Test phải chọn đúng oracle.

### 8.1. Eventual consistency cần có giới hạn kiểm chứng

Câu “dữ liệu sẽ đồng bộ sau một lúc” quá mơ hồ để làm expected result.

Hợp đồng cần xác định:

- Điều kiện bắt đầu tính thời gian hội tụ.
- Tài nguyên hoặc loại cập nhật được áp dụng.
- SLA hoặc ngưỡng thời gian mục tiêu.
- Cách quan sát trạng thái hội tụ.
- Hành vi khi vượt thời hạn.
- Replica hoặc endpoint nào được dùng để xác minh.

Test có thể poll trong một khoảng thời gian giới hạn, nhưng không nên dùng một sleep cố định rồi giả định mọi môi trường đều đồng bộ đúng lúc đó.

### 8.2. Đọc cũ có thể hợp lệ trong một số thời điểm

Ví dụ, sau khi cập nhật hồ sơ thành công ở primary, một truy vấn đọc từ replica có thể trả phiên bản cũ nếu API không cam kết read-your-writes.

Điều đó chỉ hợp lệ trong phạm vi consistency contract. Nếu client dùng response thành công để điều hướng sang màn hình cần đọc lại giá trị mới, sản phẩm có thể cần bảo đảm mạnh hơn hoặc cung cấp token phiên bản để client chờ.

### 8.3. Causal order

Giả sử người dùng tạo một khóa học rồi gửi yêu cầu đăng ký vào khóa đó. Thao tác đăng ký có quan hệ nhân quả với thao tác tạo khóa học.

Nếu hệ thống cho phép đọc replica, nó không nên báo “khóa học không tồn tại” sau khi client đã nhận xác nhận tạo thành công nếu hợp đồng bảo đảm read-your-writes hoặc causal consistency cho phiên đó.

Test cần lưu correlation ID hoặc version token để xác minh chuỗi nhân quả thay vì chỉ dựa vào timestamp của các máy khác nhau.

## 9. Thiết kế oracle chấp nhận nhiều kết quả

Oracle cho concurrency nên mô tả điều kiện chấp nhận thay vì so sánh cứng một kết quả cụ thể khi thứ tự không được quy định.

Một oracle có thể gồm nhiều lớp:

1. **Response:** mỗi request nhận kết quả thuộc tập được phép.
2. **State:** trạng thái cuối thỏa bất biến.
3. **Uniqueness:** không có bản ghi hoặc tác động trùng.
4. **Ordering:** quan hệ thứ tự bắt buộc được giữ.
5. **Atomicity:** không có trạng thái một phần.
6. **Consistency:** dữ liệu được đọc theo mức cam kết.
7. **Timing:** thao tác hoàn tất trong giới hạn được quy định.
8. **Traceability:** có thể nối response với tác động tương ứng.

### 9.1. Dùng predicate thay cho expected value cố định

Giả sử N request cùng đặt chỗ cho một lớp còn K chỗ, với K nhỏ hơn N. Oracle có thể kiểm tra:

- Số request thành công bằng K nếu tất cả request hợp lệ và không có điều kiện phụ.
- Số request từ chối vì hết chỗ bằng N-K.
- Số đăng ký active mới bằng K.
- Không có học viên nào có đăng ký trùng.
- Số chỗ còn lại bằng 0.
- Không có số chỗ âm.

Nếu hợp đồng cho phép một số request bị từ chối vì lý do khác, cần phân loại lỗi thay vì áp đặt N-K cho riêng lỗi hết chỗ.

### 9.2. Chấp nhận mọi hoán vị được phép

Nếu một tập thao tác độc lập không có thứ tự bắt buộc, oracle có thể so sánh tập kết quả thay vì danh sách theo thứ tự.

Ví dụ, ba thao tác tạo ba bản ghi độc lập có thể trả về ID theo thứ tự bất kỳ. Test nên kiểm tra:

- Tập ID response có ba phần tử duy nhất.
- Mỗi ID tồn tại.
- Mỗi bản ghi có payload tương ứng.
- Không có bản ghi thừa.
- Không gắn chéo dữ liệu giữa các request.

Không nên sort response rồi so sánh nếu thứ tự thực sự là một phần của hợp đồng.

### 9.3. Chỉ bỏ qua phần không xác định đã được chỉ rõ

Có thể cần chuẩn hóa ID tự sinh hoặc timestamp trong assertion. Nhưng không được bỏ qua toàn bộ response hoặc so sánh quá lỏng.

Ví dụ, nếu ID không xác định trước, vẫn cần kiểm tra ID không rỗng, duy nhất, đúng định dạng và trỏ tới tài nguyên đúng. Nếu timestamp có sai số cho phép, vẫn cần kiểm tra timezone, miền thời gian và quan hệ thứ tự nếu có.

## 10. Ví dụ thực hành: đăng ký chỗ cuối cùng

Giả sử lớp học còn một chỗ. Hai học viên A và B cùng gửi yêu cầu đăng ký.

Hợp đồng:

- Chỉ học viên đủ điều kiện được đăng ký.
- Mỗi học viên chỉ có một đăng ký active cho lớp.
- Sức chứa không được vượt quá giới hạn.
- Đăng ký và giảm số chỗ là một thao tác nguyên tử.
- Request thắng nhận thành công; request còn lại nhận lỗi hết chỗ hoặc conflict theo API.
- Không quy định học viên nào được ưu tiên.

### 10.1. Các kết quả hợp lệ

| Kết quả | A | B | Số đăng ký mới |
|---|---|---|---:|
| Hợp lệ 1 | Thành công | Hết chỗ | 1 |
| Hợp lệ 2 | Hết chỗ | Thành công | 1 |

### 10.2. Các kết quả vi phạm

- Cả A và B đều thành công nhưng chỉ còn một chỗ.
- Số đăng ký mới bằng 2.
- Số chỗ còn lại là -1.
- Một request trả thành công nhưng không có bản ghi tương ứng.
- Một request thất bại nhưng vẫn tạo đăng ký.
- Hai bản ghi được tạo cho cùng một học viên.
- Có bản ghi đăng ký nhưng bộ đếm chỗ không được cập nhật.
- Bộ đếm chỗ giảm hai lần cho một đăng ký.

### 10.3. Test case chi tiết

**TC-CONC-BOOK-01 — Hai request tranh chỗ cuối**

- **Mục tiêu:** Xác minh chỉ một request chiếm được chỗ cuối.
- **Tiền điều kiện:** Lớp có sức chứa 20, đã có 19 đăng ký active; A và B đủ điều kiện, chưa đăng ký.
- **Hành động:** Dùng barrier để phát hai request gần như đồng thời.
- **Kết quả response:** Một thành công; một bị từ chối do hết chỗ hoặc conflict theo hợp đồng.
- **Assertion trạng thái:** Tổng đăng ký active là 20; số chỗ còn lại bằng 0; không có đăng ký trùng.
- **Assertion liên kết:** Request thành công ánh xạ tới đúng một bản ghi; request thất bại không tạo bản ghi.
- **Không yêu cầu:** A hoặc B phải là người thắng.
- **Bằng chứng:** Request ID, response, bản ghi đăng ký, số chỗ trước và sau.

Test cần lặp với nhiều lịch hoặc nhiều lượt chạy để tăng cơ hội kích hoạt interleaving. Một lần Pass không chứng minh mọi lịch đều an toàn.

## 11. Ví dụ thực hành: chuyển tiền đồng thời

Giả sử hai tài khoản A và B có số dư ban đầu lần lượt là 100 và 50. Hai giao dịch chuyển tiền chạy đồng thời:

- T1 chuyển 30 từ A sang B.
- T2 chuyển 20 từ B sang A.

Nếu cả hai giao dịch thành công và mỗi giao dịch là nguyên tử, trạng thái cuối phải là:

- A = 90.
- B = 60.
- Tổng số dư = 150.

Nếu hệ thống có thể từ chối một giao dịch do chính sách hoặc khóa, các trạng thái hợp lệ cần được mô tả theo kết quả commit thực tế. Nhưng không được có tình trạng trừ tiền ở tài khoản nguồn mà không cộng vào tài khoản đích nếu hợp đồng yêu cầu chuyển khoản nguyên tử.

### 11.1. Các invariant

- Tổng tiền giữa hai tài khoản được bảo toàn nếu không có phí hoặc tạo/hủy tiền.
- Không tài khoản nào âm nếu overdraft bị cấm.
- Mỗi giao dịch đã commit có một debit và một credit tương ứng.
- Giao dịch bị rollback không để lại một nửa tác động.
- Retry không chuyển tiền lần hai.
- Ledger và balance nhất quán theo quy tắc hệ thống.

### 11.2. Test lịch xen kẽ

Có thể tạo điểm đồng bộ để cả hai giao dịch cùng đọc số dư trước khi tiếp tục. Sau đó cho chúng cạnh tranh cập nhật.

Test phải xác minh kết quả cuối thỏa invariant và từng giao dịch có trạng thái commit hoặc rollback rõ ràng. Nếu chỉ kiểm tra tổng số dư, có thể bỏ sót việc chuyển nhầm giữa hai tài khoản; cần kiểm tra từng tài khoản và ledger.

## 12. Điều khiển interleaving trong test

Concurrency bug thường khó tái hiện nếu chỉ khởi chạy nhiều thread và hy vọng scheduler tạo đúng lịch. Có thể dùng cơ chế đồng bộ để điều khiển các điểm quan trọng.

Các công cụ thường gặp:

- Barrier: chờ nhiều worker đến cùng một điểm rồi cho tiếp tục.
- Latch: một worker chờ tín hiệu từ worker khác.
- Semaphore: giới hạn số worker được vào vùng xử lý.
- Channel hoặc queue: điều phối trao đổi thông điệp.
- Test hook: tạm dừng tại một điểm nội bộ có kiểm soát.
- Fake scheduler: điều khiển thứ tự chạy task trong môi trường hỗ trợ.
- Database lock hoặc transaction hook: tạo lịch giao dịch có chủ đích.

### 12.1. Ví dụ dùng barrier

Pseudocode:

~~~python
barrier = Barrier(2)

def book(user_id):
    available = read_available_slots()
    barrier.wait()
    return create_booking_if_available(user_id, available)
~~~

Ví dụ này chỉ minh họa cách đồng bộ hai worker sau bước đọc. Một triển khai thật cần bảo đảm thao tác kiểm tra và cập nhật được bảo vệ đúng cách. Barrier giúp tạo lịch cạnh tranh lặp lại được, nhưng không tự sửa race condition.

### 12.2. Không dùng sleep để ép thứ tự

Một test gọi sleep một khoảng thời gian rồi giả định thread kia đã tới điểm cần thiết thường không ổn định:

- Máy nhanh và chậm có hành vi khác.
- CI chịu tải làm thời gian thay đổi.
- Sleep dài làm suite chậm.
- Sleep ngắn có thể không tạo được lịch mong muốn.
- Lỗi có thể biến mất hoặc xuất hiện ngẫu nhiên.

Ưu tiên barrier, latch, event hoặc hook để xác định chính xác khi nào worker đã tới điểm đồng bộ.

### 12.3. Kiểm soát test hook

Test hook có thể giúp tái hiện race bằng cách tạm dừng trước hoặc sau một thao tác. Cần bảo đảm:

- Hook chỉ được bật trong test.
- Không thay đổi semantics production.
- Có timeout để test không treo vô hạn.
- Cleanup được thực hiện kể cả khi assertion thất bại.
- Hook không làm che khuất chính lỗi đang tìm.

## 13. Stress testing và lặp lịch

Một lịch điều khiển cụ thể giúp tái hiện lỗi đã biết. Stress testing giúp khám phá những interleaving chưa dự đoán trước bằng cách tăng số worker, số lần chạy và độ đa dạng dữ liệu.

Có thể thay đổi:

- Số worker.
- Số thao tác mỗi worker.
- Thứ tự bắt đầu.
- Kích thước batch.
- Độ trễ mạng.
- Thời gian xử lý database.
- Tần suất retry.
- Thời điểm timeout.
- Số replica.
- Mức tải nền.

### 13.1. Stress test không thay thế oracle

Một test chạy 100.000 lần mà chỉ kiểm tra chương trình không crash có thể bỏ lọt lost update hoặc duplicate. Cần kiểm tra invariant và đối soát sau mỗi vòng hoặc theo checkpoint.

Ví dụ với counter:

- Khởi tạo counter = 0.
- Chạy W worker, mỗi worker tăng M lần.
- Kết quả mong đợi là W nhân M nếu mỗi increment thành công đúng một lần.
- Đối chiếu số response thành công với giá trị cuối.
- Nếu có retry, xác định một request logic có thể tạo bao nhiêu lần tác động.

### 13.2. Ghi lại seed và lịch lỗi

Nếu test dùng dữ liệu hoặc thứ tự ngẫu nhiên, hãy lưu:

- Random seed.
- Số worker.
- Số vòng.
- Cấu hình timeout.
- Phiên bản build.
- Lịch hoặc trace nếu công cụ hỗ trợ.
- Request ID và correlation ID.
- Snapshot trạng thái trước khi chạy.
- Kết quả và invariant thất bại.

Nếu không lưu seed và cấu hình, lỗi ngẫu nhiên khó tái hiện và phân tích.

## 14. Kiểm tra thứ tự và quan hệ happens-before

Không phải mọi thao tác cần một thứ tự toàn phần. Nhiều hợp đồng chỉ yêu cầu một số quan hệ trước-sau.

Quan hệ happens-before biểu diễn thứ tự nhân quả hoặc đồng bộ giữa các thao tác. Nếu A happens-before B, B phải quan sát được những hiệu ứng được bảo đảm bởi A theo mô hình bộ nhớ hoặc hợp đồng hệ thống.

Ví dụ:

- Ghi cấu hình rồi phát tín hiệu cho worker đọc cấu hình.
- Commit giao dịch rồi trả response thành công.
- Tạo tài nguyên rồi gửi event chứa ID tài nguyên.
- Ghi file tạm hoàn tất rồi mới đổi tên thành file chính thức.

Test có thể kiểm tra các quan hệ này mà không áp đặt thứ tự giữa các thao tác độc lập.

### 14.1. Phân biệt thứ tự bắt buộc và thứ tự tùy ý

| Quan hệ | Kỳ vọng |
|---|---|
| A và B độc lập, chạy chồng lấn | Có thể hoàn tất theo bất kỳ thứ tự nào |
| A hoàn tất trước khi B bắt đầu | B phải tuân thủ trạng thái sau A nếu hợp đồng yêu cầu |
| A tạo tài nguyên, B dùng ID từ response A | B không được xử lý trước khi tài nguyên sẵn sàng |
| Hai event cùng partition có thứ tự | Consumer giữ thứ tự trong phạm vi partition |
| Event ở hai partition độc lập | Không nhất thiết có thứ tự toàn cục |

### 14.2. Không dùng timestamp đơn thuần để suy ra thứ tự

Đồng hồ trên nhiều máy có thể lệch. Timestamp ghi log không nhất thiết là thứ tự nhân quả chính xác.

Dùng sequence number, version, transaction ID, offset, correlation ID hoặc quan hệ đồng bộ nếu hệ thống cung cấp. Nếu cần so sánh timestamp, phải biết nguồn đồng hồ và sai số cho phép.

## 15. Kiểm tra queue, worker và xử lý thông điệp

Trong hệ thống bất đồng bộ, một message có thể được giao lại, xử lý song song hoặc hoàn tất ngoài thứ tự.

Hợp đồng cần quy định:

- Delivery semantics: at-most-once, at-least-once hoặc cơ chế khác.
- Idempotency của consumer.
- Thứ tự trong queue hoặc partition.
- Chính sách retry và dead-letter.
- Thời gian visibility hoặc lease.
- Cách ghi nhận offset/checkpoint.
- Tác động khi worker crash sau khi xử lý nhưng trước khi ack.

### 15.1. At-least-once và duplicate delivery

Với at-least-once, một message có thể được giao nhiều lần. Consumer cần tránh áp dụng tác động nghiệp vụ nhiều lần nếu message đại diện cho một lệnh idempotent.

Test có thể:

1. Gửi một message có ID ổn định.
2. Cho worker xử lý và commit tác động.
3. Giả lập crash trước ack.
4. Giao lại cùng message.
5. Xác minh tác động chỉ xảy ra một lần theo khóa idempotency.
6. Xác minh message cuối cùng được ack hoặc đưa vào dead-letter theo chính sách.

### 15.2. Thứ tự trong queue

Nếu hợp đồng bảo đảm thứ tự trong một partition, test gửi các event có sequence 1, 2, 3 và xác minh consumer áp dụng theo thứ tự đó.

Nếu chỉ bảo đảm thứ tự trong partition, không nên yêu cầu thứ tự giữa các partition độc lập. Test cần kiểm tra phạm vi của bảo đảm, tránh giả định thứ tự toàn cục.

### 15.3. Worker xử lý song song

Với nhiều worker, test cần kiểm tra:

- Một message không bị hai worker cùng commit tác động.
- Lease hết hạn và giao lại không gây duplicate.
- Worker chậm không làm mất message.
- Checkpoint không nhảy qua message chưa xử lý.
- Dead-letter chứa đúng message và lý do.
- Một message lỗi không chặn vô hạn các message độc lập nếu chính sách cho phép tiếp tục.

## 16. Timeout, cancellation và kết quả không xác định

Timeout là trạng thái đặc biệt trong concurrency. Client có thể không biết thao tác đã commit hay chưa.

Ví dụ, server commit thanh toán rồi response bị mất trên mạng. Client timeout và retry. Nếu server không hỗ trợ idempotency, có thể tạo thanh toán hai lần.

### 16.1. Phân biệt timeout trước và sau commit

Các trường hợp cần test:

- Timeout trước khi server bắt đầu xử lý.
- Timeout trong khi xử lý nhưng trước commit.
- Timeout sau commit nhưng trước khi gửi response.
- Client hủy request nhưng server vẫn hoàn tất.
- Worker crash sau khi commit nhưng trước khi ack.
- Retry đến trong khi request đầu vẫn đang chạy.

Expected result phải dựa trên hợp đồng. Có thể là:

- Request chưa được thực hiện.
- Request đang xử lý.
- Request đã hoàn tất và có thể tra cứu.
- Retry trả kết quả cũ.
- Retry nhận conflict hoặc trạng thái in-progress.

### 16.2. Idempotency key

Với thao tác tạo giao dịch, client có thể gửi idempotency key. Test cần xác minh:

- Cùng key và cùng payload không tạo tác động lần hai.
- Cùng key nhưng payload khác được xử lý theo hợp đồng, thường là conflict.
- Hai request cùng key chạy đồng thời chỉ tạo một kết quả nghiệp vụ.
- Request retry nhận lại kết quả tương ứng.
- Key hết hạn theo chính sách và không gây trùng trong thời gian cần bảo vệ.

### 16.3. Cancellation không đồng nghĩa rollback

Client hủy chờ không nhất thiết hủy được thao tác ở server. Test cần phân biệt cancellation ở phía client, cancellation được server xác nhận và rollback giao dịch.

Không nên kỳ vọng dữ liệu không thay đổi chỉ vì client đã đóng kết nối.

## 17. Tính nguyên tử và trạng thái trung gian

Một thao tác có thể gồm nhiều bước nội bộ nhưng hợp đồng yêu cầu tác động được quan sát như một đơn vị.

Ví dụ tạo đơn hàng gồm:

- Tạo order.
- Giữ tồn kho.
- Ghi payment intent.
- Phát event.

Nếu một bước thất bại, hệ thống cần rollback hoặc dùng saga/compensation theo thiết kế.

Test nên kiểm tra:

- Trạng thái cuối sau thành công.
- Trạng thái cuối sau thất bại.
- Không có tác động một phần trái hợp đồng.
- Compensation được thực hiện đúng.
- Retry không lặp tác động đã commit.
- Trạng thái trung gian chỉ được quan sát nếu hợp đồng cho phép.

### 17.1. Transaction nguyên tử và saga

Một transaction database có thể bảo đảm atomicity trong phạm vi database. Một workflow qua nhiều service thường không có một transaction phân tán duy nhất; nó có thể dùng saga với các bước bù trừ.

Test saga cần mô tả:

- Các bước tiến.
- Điểm lỗi có thể xảy ra.
- Trạng thái đã commit ở mỗi service.
- Hành động bù trừ.
- Kết quả cuối khi bù trừ thành công.
- Cách xử lý nếu bù trừ cũng thất bại.

Không nên áp đặt “mọi thứ rollback tức thì” nếu kiến trúc cam kết eventual compensation. Nhưng trạng thái cuối và SLA phục hồi phải được quy định.

## 18. Kiểm thử bằng model và kiểm tra lịch sử

Với các thao tác phức tạp, có thể mô tả hệ thống bằng state machine hoặc mô hình tuần tự đơn giản rồi kiểm tra lịch sử concurrent có phù hợp với mô hình hay không.

Mô hình gồm:

- State ban đầu.
- Các operation.
- Điều kiện được gọi.
- Chuyển trạng thái.
- Response hợp lệ.
- Invariant.
- Quy tắc đồng thời.

Ví dụ bộ đếm:

~~~text
State: counter = n

Operation increment:
  precondition: none
  effect: counter = counter + 1
  response: new counter

Invariant:
  counter = initial + số increment đã commit
~~~

Một history checker có thể tìm xem có thứ tự tuần tự nào của các operation chồng lấn giải thích được kết quả quan sát hay không, đồng thời giữ thứ tự real-time của các thao tác không chồng lấn.

### 18.1. Model-based testing

Model-based testing giúp sinh chuỗi thao tác và so sánh hệ thống thật với mô hình. Với concurrency, mô hình có thể dùng nhiều actor và trạng thái chung.

Ví dụ:

- Actor A tạo đăng ký.
- Actor B hủy đăng ký.
- Actor C đọc trạng thái.
- Các thao tác có thể chồng lấn.
- Mô hình quy định trạng thái cuối và response được phép.

Không cần mô hình hóa mọi chi tiết triển khai. Mô hình nên tập trung vào hợp đồng quan sát được.

### 18.2. Bounded schedule exploration

Số lịch có thể tăng rất nhanh theo số worker và số bước. Có thể giới hạn:

- Số actor.
- Số thao tác.
- Số điểm đồng bộ.
- Độ sâu lịch.
- Các interleaving rủi ro cao.
- Các trạng thái ban đầu đại diện.

Các công cụ model checking hoặc deterministic scheduler có thể giúp khám phá lịch có hệ thống. Stress testing ngẫu nhiên bổ sung cho việc này nhưng không chứng minh đã xét mọi lịch.

## 19. Công cụ phát hiện lỗi concurrency

Có nhiều loại công cụ hỗ trợ, mỗi loại quan sát một khía cạnh.

| Loại công cụ | Có thể phát hiện | Không tự chứng minh |
|---|---|---|
| Thread/data race detector | Truy cập bộ nhớ không đồng bộ theo mô hình công cụ | Quy tắc nghiệp vụ đúng |
| Lock/monitor profiler | Contention, deadlock hoặc thời gian chờ | Không có lost update ở mọi lịch |
| Database transaction log | Lock, deadlock, retry và commit | API response luôn đúng |
| Stress harness | Lỗi xuất hiện dưới tải hoặc lịch đa dạng | Mọi lịch đều được thử |
| History checker | Lịch sử có phù hợp mô hình nhất quán không | Oracle nghiệp vụ được định nghĩa đúng |
| Model checker | Vi phạm trong mô hình và giới hạn đã xét | Mọi hành vi production đều nằm trong mô hình |
| Distributed tracing | Quan hệ và độ trễ giữa các service | Đồng hồ và thứ tự log luôn chính xác |

Kết hợp nhiều nguồn bằng chứng sẽ giúp phân loại lỗi chính xác hơn. Một race detector sạch không chứng minh hệ thống không có race condition nghiệp vụ.

## 20. Phân loại lỗi và tránh false positive

Khi một test concurrency thất bại, cần xác định loại sai lệch:

- Kết quả ngoài tập được phép.
- Vi phạm invariant.
- Vi phạm thứ tự bắt buộc.
- Vi phạm consistency guarantee.
- Timeout hoặc deadlock ngoài giới hạn.
- Duplicate do retry.
- Test setup tạo lịch không đúng dự kiến.
- Oracle quá chặt hoặc giả định thứ tự không được cam kết.
- Môi trường test thiếu tài nguyên hoặc không ổn định.

### 20.1. False positive do expected result quá chặt

Ví dụ, test yêu cầu request A luôn nhận ID nhỏ hơn B dù hai request độc lập và hợp đồng không quy định thứ tự cấp ID. Một lần chạy B nhận ID trước không phải lỗi.

Cách sửa là kiểm tra:

- Hai ID đều hợp lệ.
- Hai ID duy nhất.
- Mỗi ID gắn với payload đúng.
- Không có bản ghi bị mất hoặc thừa.

### 20.2. False negative do assertion quá rộng

Ví dụ, test chỉ kiểm tra tổng số bản ghi bằng 2 sau hai request. Hai bản ghi có thể cùng gắn với người dùng A trong khi B không có dữ liệu.

Cần kiểm tra quan hệ và nội dung từng bản ghi, không chỉ count.

### 20.3. Phân biệt flaky test và flaky product

Test có thể flaky do:

- Dùng sleep và timing không ổn định.
- Không reset trạng thái.
- Chia sẻ fixture giữa các test.
- Không chờ worker kết thúc.
- Timeout quá ngắn.
- Oracle dựa trên thứ tự log.
- Cleanup chạy trong khi worker còn hoạt động.

Sản phẩm có thể có race thật nhưng test không tạo được lịch tái hiện. Cần lưu trace, seed và trạng thái để phân biệt hai vấn đề.

## 21. Thiết kế test case và bằng chứng

Một test concurrency cần ghi rõ lịch hoặc điều kiện đồng bộ để người khác có thể tái hiện.

Mẫu test case:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| Requirement / Contract ID | Quy tắc nguồn |
| Resource | Tài nguyên hoặc khóa dùng chung |
| Initial state | Trạng thái ban đầu |
| Actors | Các worker hoặc client |
| Operations | Thao tác của từng actor |
| Synchronization | Barrier, latch, hook hoặc scheduler |
| Allowed outcomes | Tập kết quả được phép |
| Forbidden outcomes | Kết quả vi phạm |
| Invariants | Thuộc tính phải giữ |
| Consistency guarantee | Mức nhất quán được cam kết |
| Timeout / retry | Giới hạn và chính sách |
| Evidence | History, response, trace và trạng thái cuối |

### 21.1. Ví dụ bảng kiểm tra kết quả

Giả sử hai request cùng đặt một mã tài nguyên duy nhất:

| Thuộc tính | Điều kiện chấp nhận |
|---|---|
| Response | Một success và một conflict |
| Số bản ghi | Chính xác một |
| Unique key | Không có duplicate |
| Request thắng | Có thể là A hoặc B |
| Request thua | Không tạo dữ liệu |
| Audit | Chỉ ghi một sự kiện tạo thành công |
| Retry cùng key | Không tạo thêm bản ghi |

### 21.2. Ghi nhận lịch sử

Một bản ghi evidence có thể dùng cấu trúc:

~~~text
run_id: RUN-2027-0042
test_id: TC-CONC-BOOK-01
initial_available_slots: 1

A invoke: 10:00:00.100
B invoke: 10:00:00.101
B response: 201 Created, booking_id=BK-02
A response: 409 CapacityFull

final_active_bookings: 20
final_available_slots: 0
duplicate_booking_count: 0
result: PASS
~~~

Thời gian trong ví dụ chỉ minh họa. Trong hệ thống phân tán, nên lưu timestamp cùng nguồn đồng hồ và correlation ID; không dùng timestamp không đồng bộ làm bằng chứng duy nhất cho thứ tự nhân quả.

## 22. Quy trình thiết kế và thực thi test concurrency

Có thể áp dụng quy trình sau:

1. **Xác định thao tác cạnh tranh:** chọn các operation cùng đọc hoặc ghi một tài nguyên, khóa hoặc invariant.
2. **Đọc hợp đồng:** ghi tính nguyên tử, thứ tự, uniqueness, consistency và retry.
3. **Xác định bất biến:** viết điều kiện phải đúng với mọi lịch hợp lệ.
4. **Mô tả tập kết quả:** xác định response và trạng thái cuối được phép.
5. **Xác định kết quả cấm:** liệt kê lost update, duplicate, oversell hoặc thứ tự bất hợp lệ.
6. **Tạo dữ liệu ban đầu:** chọn trạng thái biên dễ kích hoạt cạnh tranh.
7. **Điều khiển interleaving:** dùng barrier, latch, hook hoặc scheduler.
8. **Thu thập history:** ghi invocation, response, transaction và correlation ID.
9. **Đánh giá oracle:** kiểm tra response, state, ordering và invariant.
10. **Lặp lịch:** tăng worker, số vòng và biến thể timing có kiểm soát.
11. **Tiêm lỗi:** thử timeout, retry, crash hoặc deadlock ở các điểm quan trọng.
12. **Tái hiện lỗi:** lưu seed, trace, trạng thái ban đầu và lịch gây lỗi.
13. **Kiểm tra hồi quy:** giữ lịch tái hiện làm test regression.
14. **Báo cáo giới hạn:** nêu mức nhất quán đã kiểm tra, số lịch và phạm vi chưa xét.

### 22.1. Chọn ưu tiên theo rủi ro

Ưu tiên test concurrency cho:

- Số dư, thanh toán và chuyển tiền.
- Tồn kho, sức chứa và đặt chỗ.
- Giới hạn sử dụng hoặc quota.
- Cập nhật trạng thái đơn hàng.
- Phân quyền và quyền sở hữu.
- Tạo ID hoặc khóa duy nhất.
- Queue consumer và xử lý event.
- Retry sau timeout.
- Dữ liệu có nhiều writer.
- Các invariant liên quan nhiều bản ghi.

Thao tác chỉ đọc hoặc dữ liệu độc lập có thể có mức ưu tiên khác, nhưng vẫn cần kiểm tra consistency nếu hợp đồng cam kết.

## 23. Những sai sót thường gặp

**Mong đợi một thứ tự duy nhất khi hợp đồng không quy định:** Test sẽ báo lỗi giả khi scheduler chọn thứ tự hợp lệ khác. Hãy mô tả tập kết quả hoặc predicate.

**Chấp nhận mọi kết quả vì “concurrent vốn không xác định”:** Không xác định thứ tự không có nghĩa được phép mất dữ liệu hoặc phá invariant. Hãy liệt kê kết quả cấm.

**Chỉ kiểm tra trạng thái cuối:** Response từng request có thể sai dù trạng thái cuối trông đúng. Hãy lưu và đánh giá history.

**Chỉ kiểm tra response:** Response thành công không chứng minh dữ liệu đã commit hoặc không bị duplicate. Hãy kiểm tra trạng thái lưu có thẩm quyền.

**Dùng sleep để điều khiển lịch:** Timing phụ thuộc máy và tải. Hãy dùng barrier, latch hoặc hook.

**Chỉ chạy một lần:** Một lịch duy nhất không bao phủ các interleaving khác. Hãy lặp với lịch có chủ đích và stress có ghi seed.

**Nhầm linearizability với serializability:** Hai tiêu chí có khác biệt về thứ tự thời gian thực. Hãy chọn mô hình đúng với hợp đồng.

**Áp đặt linearizability cho hệ thống eventual consistency:** Đọc cũ có thể hợp lệ trong SLA. Hãy kiểm tra đúng consistency guarantee.

**Coi timeout là chắc chắn chưa commit:** Server có thể đã commit nhưng response bị mất. Hãy kiểm tra trạng thái và idempotency.

**Không kiểm tra retry đồng thời:** Hai request cùng idempotency key có thể cùng tạo tác động nếu xử lý cạnh tranh sai. Hãy test cùng key chạy đồng thời.

**Chỉ kiểm tra count:** Count đúng vẫn có thể gắn nhầm bản ghi. Hãy kiểm tra khóa, quan hệ và nội dung.

**Bỏ qua deadlock và cancellation:** Một thao tác có thể bị rollback hoặc tiếp tục sau khi client hủy chờ. Hãy xác minh trạng thái cuối và chính sách retry.

**Tin rằng race detector sạch là đủ:** Công cụ bộ nhớ không chứng minh invariant nghiệp vụ được bảo toàn. Hãy kết hợp model và oracle nghiệp vụ.

**Không lưu trace:** Lỗi không tái hiện được sẽ khó sửa. Hãy lưu seed, history, version, trạng thái và cấu hình.

## 24. Checklist nghiệm thu test concurrency

- Các thao tác có thể chạy đồng thời đã được xác định chưa?
- Tài nguyên hoặc invariant dùng chung đã rõ chưa?
- Hợp đồng quy định mức atomicity và consistency nào?
- Có phân biệt thứ tự bắt buộc với thứ tự tùy ý không?
- Tập kết quả hợp lệ đã được mô tả chưa?
- Kết quả vi phạm đã được liệt kê chưa?
- Test có kiểm tra bất biến sau nhiều lịch không?
- Có kiểm tra response của từng request không?
- Có ghi invocation và response history không?
- Có điều khiển interleaving bằng cơ chế đồng bộ không?
- Có tránh phụ thuộc vào sleep cố định không?
- Timeout và retry có được kiểm tra không?
- Có kiểm tra duplicate, lost update và tác động một phần không?
- Có xác minh deadlock và rollback theo chính sách không?
- Với eventual consistency, SLA hội tụ đã rõ chưa?
- Với queue, delivery semantics và ordering scope đã rõ chưa?
- Random seed và trace có được lưu để tái hiện không?
- Test có phân biệt lỗi sản phẩm với lỗi môi trường không?
- Giới hạn phạm vi và các lịch chưa xét có được báo cáo không?

## Kết luận

Kiểm thử concurrency cần xác định tập kết quả mà hợp đồng cho phép thay vì mặc định chỉ có một kết quả đúng. Người thiết kế phải mô tả thao tác, thứ tự bắt buộc, bất biến, atomicity và consistency guarantee; sau đó dùng history, oracle dạng predicate và lịch đồng bộ để đánh giá từng lần chạy. Thứ tự hoàn tất có thể thay đổi hợp lệ, nhưng lost update, duplicate, oversell, trạng thái một phần hoặc vi phạm quan hệ nhân quả vẫn phải bị phát hiện. Khi kết hợp lịch có chủ đích, stress test, history checking và bằng chứng có thể tái hiện, bộ test sẽ chấp nhận đúng tính không xác định của concurrency mà vẫn bảo vệ được hợp đồng nghiệp vụ.
