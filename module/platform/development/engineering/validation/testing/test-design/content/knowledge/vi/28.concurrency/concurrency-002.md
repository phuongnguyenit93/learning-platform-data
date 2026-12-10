# Thiết kế tình huống hai thao tác cạnh tranh cùng tài nguyên

Trong hệ thống có nhiều người dùng, request hoặc worker, hai thao tác có thể cùng đọc và thay đổi một tài nguyên trong khoảng thời gian chồng lấn. Nếu thiết kế không kiểm soát được thứ tự đọc, kiểm tra điều kiện và ghi dữ liệu, cả hai thao tác có thể cùng được chấp nhận dù chỉ một thao tác được phép thành công, hoặc một thay đổi có thể ghi đè thay đổi còn lại.

**Kiểm thử cạnh tranh (concurrency testing)** tạo ra các tình huống nhiều thao tác chạy đồng thời trên cùng tài nguyên hoặc trên những tài nguyên có chung một bất biến. Mục tiêu là xác minh hệ thống giữ đúng quy tắc nghiệp vụ dưới những lịch thực thi khác nhau. Một test tốt mô tả tài nguyên chung, trạng thái ban đầu, hai thao tác, điểm có thể xen kẽ, kết quả được phép, invariant và bằng chứng cần thu thập.

Bài học thuộc phạm vi **VALIDATION_TESTING_TEST_DESIGN**: biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Trọng tâm ở đây là thiết kế tình huống hai thao tác cạnh tranh cùng tài nguyên, tạo lịch thực thi có kiểm soát và phân biệt kết quả hợp lệ với race condition.

## 1. Khi nào hai thao tác được xem là cạnh tranh?

Hai thao tác cạnh tranh khi chúng có thể ảnh hưởng đến cùng một trạng thái hoặc cùng một quy tắc nghiệp vụ, và thứ tự thực thi có thể làm thay đổi kết quả.

Ví dụ:

- Hai khách hàng cùng đặt ghế cuối cùng của một chuyến xe.
- Hai đơn hàng cùng trừ số lượng cuối cùng của một SKU.
- Hai giao dịch cùng rút tiền từ một tài khoản.
- Hai nhân viên cùng sửa một hồ sơ.
- Hai worker cùng nhận một công việc từ queue.
- Một worker gia hạn lease trong khi worker khác cố chiếm lease đã hết hạn.
- Hai request cùng tạo một tài nguyên có business key duy nhất.

Không nhất thiết hai thao tác phải ghi cùng một row mới tạo ra cạnh tranh. Chúng có thể ghi hai row khác nhau nhưng cùng ảnh hưởng một invariant tổng thể, ví dụ lịch trực phải luôn có ít nhất một người trực.

### 1.1. Bốn điều kiện để hình thành một tình huống cạnh tranh

1. Có ít nhất hai thao tác độc lập hoặc hai tác nhân có thể chạy chồng lấn.
2. Các thao tác đọc, ghi hoặc phụ thuộc vào cùng tài nguyên hay invariant.
3. Có ít nhất một lịch xen kẽ có thể tạo kết quả khác với thứ tự tuần tự dự kiến.
4. Có một quy tắc hoặc invariant để đánh giá kết quả.

Nếu không xác định được tài nguyên chung hoặc quy tắc cần bảo vệ, test concurrency dễ trở thành một bài chạy nhiều request nhưng không có oracle rõ ràng.

## 2. Xác định tài nguyên cạnh tranh

Trước khi viết test, hãy mô tả tài nguyên mà hai thao tác cùng sử dụng. Tài nguyên có thể là một bản ghi, một số dư, một số lượng tồn kho, một ghế, một khóa phân tán hoặc một giới hạn dùng chung.

| Loại tài nguyên | Hai thao tác cạnh tranh | Quy tắc cần bảo vệ |
|---|---|---|
| Một row dữ liệu | Hai người cùng cập nhật hồ sơ | Không âm thầm mất thay đổi |
| Số lượng tồn kho | Hai đơn cùng xuất hàng | Số lượng không âm, không xuất vượt tồn |
| Sức chứa | Hai khách đặt chỗ cuối | Số chỗ xác nhận không vượt sức chứa |
| Số dư | Hai giao dịch rút tiền | Không vượt hạn mức hoặc tạo số dư sai |
| Business key | Hai request tạo cùng mã đơn | Chỉ một tài nguyên trong scope duy nhất |
| Hàng đợi công việc | Hai worker nhận cùng job | Một job không bị thực hiện trùng ngoài contract |
| Lease hoặc lock | Hai worker cùng chiếm quyền xử lý | Chỉ owner hợp lệ được cập nhật tài nguyên |
| Invariant nhiều row | Hai người cùng tắt trạng thái trực | Luôn còn ít nhất một người trực |

### 2.1. Tài nguyên trực tiếp và invariant dùng chung

Tài nguyên trực tiếp là đối tượng mà thao tác đọc hoặc ghi, chẳng hạn row inventory của SKU-01. Invariant dùng chung là điều kiện có thể phụ thuộc nhiều tài nguyên, chẳng hạn tổng số ghế đã xác nhận của một chuyến.

Khi thiết kế test, cần xác định:

- Khóa định danh tài nguyên.
- Phạm vi chia sẻ: toàn hệ thống, tenant, tài khoản, SKU hay phiên.
- Các trường được đọc và ghi.
- Những thao tác khác có thể thay đổi cùng trạng thái.
- Nguồn dữ liệu có thẩm quyền để kiểm tra kết quả cuối.

Không nên chỉ nhìn vào API endpoint. Hai endpoint khác nhau có thể cùng tác động một tài nguyên trong database hoặc cùng một giới hạn nghiệp vụ.

## 3. Viết invariant trước khi dựng lịch thực thi

Invariant là điều kiện phải luôn đúng ở những trạng thái được contract xác định. Nó là oracle quan trọng nhất trong test cạnh tranh.

Ví dụ:

- Quantity của SKU không âm.
- Số chỗ đã xác nhận không vượt sức chứa.
- Tổng số tiền ghi nợ không vượt số dư và hạn mức.
- Một business key chỉ có một tài nguyên trong scope.
- Một job chỉ có một owner hợp lệ tại một thời điểm.
- Version chỉ tăng theo quy tắc, không quay lùi.
- Nếu hai thao tác đều được chấp nhận, cả hai tác động phải được phản ánh trong trạng thái cuối.

Một invariant tốt cần chỉ rõ:

- Đối tượng hoặc tập dữ liệu được kiểm tra.
- Điều kiện áp dụng.
- Thời điểm kiểm tra: sau mỗi thao tác, sau khi tất cả hoàn tất hay cả hai.
- Nguồn dữ liệu để tính.
- Các trạng thái ngoại lệ được contract cho phép.

Ví dụ, quy tắc tồn kho có thể là: tổng số lượng đã xuất và đang giữ chỗ không vượt số lượng khả dụng theo chính sách reservation. Nếu không tính reservation, test có thể pass dù hệ thống giữ chỗ vượt tồn.

### 3.1. Kết quả hợp lệ không nhất thiết là cả hai request thành công

Khi hai thao tác tranh cùng tài nguyên, hệ thống có thể:

- Chấp nhận cả hai theo thứ tự tuần tự nếu invariant vẫn đúng.
- Chấp nhận một thao tác và từ chối thao tác còn lại.
- Tạm giữ một thao tác rồi xử lý sau.
- Trả conflict để client đọc lại và thử lại.
- Đưa một yêu cầu vào hàng chờ.

Expected result phải theo contract. Không được mặc định concurrency test luôn phải làm cả hai request thành công.

## 4. Mô hình hóa mỗi thao tác

Một thao tác cạnh tranh nên được mô tả bằng chuỗi bước có thể quan sát:

1. Nhận đầu vào.
2. Đọc trạng thái hiện tại.
3. Kiểm tra điều kiện nghiệp vụ.
4. Tính kết quả.
5. Ghi thay đổi.
6. Commit transaction.
7. Phát side effect hoặc trả response.

Hai thao tác có thể xen kẽ tại từng bước. Lỗi thường xuất hiện khi một thao tác kiểm tra trên trạng thái cũ, nhưng thao tác khác thay đổi tài nguyên trước khi thao tác đầu ghi.

### 4.1. Mẫu mô tả thao tác

| Trường | Nội dung cần ghi |
|---|---|
| Operation ID | Định danh thao tác logic |
| Actor | Người dùng, service hoặc worker thực hiện |
| Resource key | Tài nguyên chung |
| Initial state | Trạng thái trước khi chạy |
| Read set | Dữ liệu thao tác đọc |
| Write set | Dữ liệu thao tác có thể ghi |
| Preconditions | Điều kiện để thao tác được chấp nhận |
| Side effects | Event, payment, notification hoặc tác động ngoài |
| Completion point | Thời điểm được xem là hoàn tất |
| Expected outcome | Thành công, conflict, từ chối hoặc chờ |

Mô tả riêng từng thao tác giúp nhận diện chính xác phần nào có thể tranh chấp và dữ liệu nào cần kiểm tra.

## 5. Lịch tuần tự và lịch xen kẽ

Một cách giải thích concurrency là so sánh lịch thực thi tuần tự với lịch xen kẽ.

Giả sử tồn kho ban đầu là 10. A xuất 3 sản phẩm, B xuất 4 sản phẩm.

Lịch tuần tự A rồi B:

~~~text
A đọc 10
A ghi 7
B đọc 7
B ghi 3
Kết quả: 3
~~~

Lịch xen kẽ có lỗi lost update:

~~~text
A đọc 10
B đọc 10
A tính 10 - 3 = 7
B tính 10 - 4 = 6
A ghi 7
B ghi 6
Kết quả: 6
~~~

Kết quả 6 không tương đương với bất kỳ thứ tự tuần tự hợp lệ nào của hai lần xuất. Nếu cả hai request được xác nhận, invariant về tổng lượng xuất bị vi phạm.

### 5.1. Serializability

Một lịch thực thi được xem là serializable nếu kết quả của nó tương đương với một thứ tự tuần tự của các transaction. Đây là một thuộc tính quan trọng khi nhiều transaction cùng thao tác dữ liệu.

Test không nhất thiết phải kiểm chứng thuật toán database bằng chứng minh hình thức. Có thể thiết kế các lịch cụ thể và kiểm tra kết quả cuối có tương đương một thứ tự tuần tự hợp lệ hay không.

Ví dụ nếu A và B cùng xuất hàng, các kết quả tuần tự có thể là:

- A trước B: A xuất 3, B xuất 4, tồn cuối 3.
- B trước A: B xuất 4, A xuất 3, tồn cuối 3.

Nếu hệ thống trả thành công cho cả hai nhưng tồn cuối là 6 hoặc 7, kết quả không khớp với mô hình tuần tự và cần điều tra.

### 5.2. Linearizability

Linearizability là yêu cầu mạnh hơn cho các thao tác đồng thời: mỗi thao tác có thể được xem như xảy ra nguyên tử tại một thời điểm nằm giữa lúc gọi và lúc hoàn tất, đồng thời giữ thứ tự thực tế của các thao tác không chồng lấn.

Ví dụ một API kiểm tra số dư và rút tiền có thể cần hành vi tuyến tính hóa để không chấp nhận hai lần rút dựa trên cùng số dư cũ.

Không phải mọi hệ thống cần linearizability. Một số hệ thống chấp nhận eventual consistency hoặc xử lý bất đồng bộ. Test phải xác định guarantee thực sự được công bố, không áp đặt một mức nhất quán mạnh hơn contract.

## 6. Tạo lịch thực thi có kiểm soát

Concurrency test cần bảo đảm hai thao tác đến đúng điểm tranh chấp. Chỉ gửi hai request gần nhau không có nghĩa chúng đã thực sự cạnh tranh.

Các công cụ điều phối test thường dùng:

- Barrier: nhiều worker chờ cho đến khi tất cả đến cùng một điểm rồi tiếp tục.
- Latch: giữ một worker tại một điểm cho đến khi test cho phép tiếp tục.
- Hook: tạm dừng sau một bước cụ thể như đọc dữ liệu hoặc kiểm tra điều kiện.
- Controlled scheduler: điều khiển thứ tự các bước trong mô hình.
- Test double có callback: cho phép đồng bộ tại ranh giới gọi dependency.

### 6.1. Barrier thay vì sleep

Sleep cố định chỉ trì hoãn một tiến trình trong một khoảng thời gian. Nó không bảo đảm request kia đã đọc dữ liệu hoặc đã đi đến cùng điểm.

Barrier giúp tạo một điều kiện xác định: A và B đều đã đọc trạng thái ban đầu trước khi được phép ghi. Cách này làm test tái hiện tốt hơn giữa máy local và CI.

### 6.2. Ví dụ pseudocode với barrier

~~~python
barrier = Barrier(parties=2)

def reserve(resource_id, quantity):
    current = repository.read(resource_id)
    barrier.wait()
    if current.available >= quantity:
        repository.write_available(
            resource_id,
            current.available - quantity
        )
        return "accepted"
    return "rejected"

start_two_workers(
    lambda: reserve("SKU-01", 6),
    lambda: reserve("SKU-01", 5)
)
~~~

Đoạn mã chỉ minh họa cách buộc hai thao tác cùng đọc trước khi ghi. Nếu repository.write_available ghi đè toàn bộ giá trị mà không có atomic condition, test có thể phát hiện lost update hoặc oversell. Trong test thật, cần kiểm tra transaction boundary và kết quả ở database đang dùng.

### 6.3. Hook cần đặt đúng điểm

Các điểm đồng bộ hữu ích:

- Sau khi đọc version.
- Sau khi kiểm tra business key chưa tồn tại.
- Sau khi kiểm tra số dư hoặc tồn kho.
- Trước câu lệnh cập nhật.
- Sau khi ghi nhưng trước commit.
- Sau commit nhưng trước response.
- Trước khi gửi ACK cho message.

Hook đặt quá sớm hoặc quá muộn có thể không tạo ra race condition cần kiểm tra. Ghi rõ hook nào đại diện cho bước nghiệp vụ nào.

## 7. Test hai thao tác cùng đặt tài nguyên có giới hạn

Một nhóm tình huống phổ biến là hai thao tác cùng chiếm một tài nguyên hữu hạn: ghế cuối, phòng cuối, slot cuối hoặc đơn vị tồn kho cuối.

### 7.1. Ví dụ đặt ghế cuối

Trạng thái ban đầu:

- Chuyến xe có sức chứa 40.
- Đã xác nhận 39 chỗ.
- Còn một chỗ.
- Hai khách A và B gửi yêu cầu đặt một chỗ cùng lúc.

Kết quả hợp lệ theo contract không cho overbooking:

- Một request được xác nhận.
- Request còn lại bị từ chối hoặc vào waitlist.
- Số chỗ xác nhận không vượt 40.
- Chỉ có một booking active cho ghế cuối.

Kết quả không hợp lệ:

- Cả hai booking đều được xác nhận cho cùng ghế.
- Hai booking có hai ghế khác nhau nhưng tổng số chỗ xác nhận thành 41.
- Một request bị báo từ chối nhưng vẫn phát event xác nhận.

### 7.2. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-SEAT-001 |
| Requirement | REQ-BOOK-CAPACITY-01 |
| Tiền điều kiện | Chuyến T-01 có capacity 40, confirmed 39 |
| Đầu vào | Request A và B cùng đặt một chỗ |
| Hành động | Đồng bộ hai request sau bước kiểm tra số chỗ |
| Expected | Tối đa một request được xác nhận; request kia bị từ chối hoặc waitlist |
| Invariant | confirmed seats không vượt 40 |
| Oracle | Booking records, seat assignment, response và event |
| Truy vết | Requirement, risk overbooking và test run |

### 7.3. Biến thể cần kiểm tra

- Cùng một user gửi hai request.
- Hai user khác nhau gửi cùng lúc.
- Hai request cùng idempotency key.
- Hai request có key khác nhau nhưng cùng seat ID.
- Một request hủy chỗ trong khi request khác đặt.
- Reservation hết hạn đúng lúc request mới đến.
- Một request retry sau khi response bị mất.

Mỗi biến thể có thể có expected khác nhau. Đặc biệt, cùng user hoặc cùng key không tự động thay thế kiểm tra sức chứa và uniqueness ở database.

## 8. Test hai thao tác cùng trừ tồn kho

Tồn kho là tài nguyên dùng chung thường gặp trong thương mại điện tử và hệ thống kho.

Giả sử SKU-01 có 10 sản phẩm khả dụng. A đặt 6, B đặt 5.

Nếu không cho phép backorder, cả hai không thể cùng được xác nhận vì tổng nhu cầu là 11. Hệ thống phải bảo đảm một trong các kết quả:

- A được xác nhận, B bị từ chối.
- B được xác nhận, A bị từ chối.
- Một đơn được giữ chỗ, đơn còn lại chờ.

Kết quả nào được chọn phụ thuộc chính sách ưu tiên, nhưng invariant không đổi: tổng reservation và quantity đã xuất không được vượt khả dụng.

### 8.1. Phân biệt available, reserved và on-hand

Một mô hình kho có thể có:

- On-hand: số lượng vật lý.
- Reserved: số lượng đang được giữ cho đơn.
- Available: số lượng có thể nhận đơn mới.

Ví dụ:

\[
\text{Available} = \text{On-hand} - \text{Reserved}
\]

Test cần dùng đúng định nghĩa của sản phẩm. Nếu hệ thống cho phép oversell hoặc backorder, expected result sẽ khác.

### 8.2. Oracle cho tồn kho

- Quantity on-hand không âm nếu chính sách yêu cầu.
- Reserved không vượt on-hand nếu không có backorder.
- Mỗi order chỉ tạo reservation theo đúng số lượng.
- Retry cùng operation không tạo reservation thứ hai.
- Tổng xuất kho bằng tổng các giao dịch đã commit.
- Request bị từ chối không phát event xuất kho.

### 8.3. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-STOCK-002 |
| Requirement | REQ-INVENTORY-AVAILABLE-02 |
| Tiền điều kiện | SKU-01 on-hand 10, reserved 0 |
| Đầu vào | A đặt 6, B đặt 5 |
| Hành động | Hai request cùng đọc available trước khi reserve |
| Expected | Không xác nhận tổng reservation vượt 10; ít nhất một request bị từ chối hoặc chờ |
| Invariant | reserved không vượt on-hand |
| Oracle | Inventory ledger, reservation table, order state |

## 9. Test hai thao tác cùng sử dụng số dư

Một tài khoản có số dư 1.000.000 đồng. Hai giao dịch đồng thời cùng rút 700.000 đồng. Nếu cả hai cùng đọc số dư ban đầu và kiểm tra đủ tiền, hệ thống có thể chấp nhận tổng rút 1.400.000 đồng.

### 9.1. Quy tắc cần bảo vệ

- Số dư không thấp hơn mức cho phép.
- Mỗi giao dịch đã được chấp nhận được ghi nhận đúng một lần.
- Tổng debit không vượt số dư khả dụng và hạn mức.
- Một giao dịch bị từ chối không tạo ledger entry debit.
- Số dư hiển thị khớp với ledger đã commit.

### 9.2. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-BALANCE-003 |
| Requirement | REQ-ACCOUNT-NO-OVERDRAW-01 |
| Tiền điều kiện | Account A-01 có available balance 1.000.000 VND |
| Đầu vào | Hai lệnh rút 700.000 VND với operation ID riêng |
| Hành động | Đồng bộ hai lệnh sau khi đọc số dư và trước khi ghi debit |
| Expected | Không quá một lệnh thành công nếu không có hạn mức bổ sung |
| Invariant | Số dư khả dụng không âm; ledger chỉ có debit của giao dịch được chấp nhận |
| Oracle | Account balance, ledger, transaction status và response |

### 9.3. Phân biệt hai thao tác với retry

Nếu hai lệnh có operation ID khác nhau, chúng là hai ý định riêng và cạnh tranh số dư. Nếu cùng operation ID và cùng payload, chúng có thể là một thao tác bị retry và cần idempotency.

Test nên có cả hai trường hợp để tránh nhầm deduplication với kiểm soát số dư.

## 10. Test hai thao tác cập nhật cùng một bản ghi

Hai client có thể cùng đọc một hồ sơ rồi sửa các trường khác nhau hoặc cùng một trường.

### 10.1. Cùng sửa một trường

Client A và B cùng đọc version 7 của hồ sơ. A đổi địa chỉ thành X, B đổi địa chỉ thành Y.

Với optimistic concurrency ở cấp toàn resource:

- Một update được chấp nhận.
- Update còn lại nhận conflict vì version đã thay đổi.
- Không có cập nhật bị ghi đè âm thầm.
- Client conflict phải đọc lại và xử lý theo chính sách.

### 10.2. Sửa hai trường khác nhau

Client A sửa địa chỉ, B sửa số điện thoại. Nếu contract dùng version toàn resource, một request có thể conflict dù hai field khác nhau. Client cần đọc lại và merge thay đổi nếu nghiệp vụ cho phép.

Nếu contract hỗ trợ field-level merge, có thể chấp nhận cả hai. Test phải xác minh chính sách merge, không tự giả định.

### 10.3. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-RECORD-004 |
| Requirement | REQ-PROFILE-VERSION-01 |
| Tiền điều kiện | Profile P-01 có version 7 |
| Đầu vào | A và B cùng đọc version 7, cùng sửa address |
| Hành động | A ghi trước; B ghi bằng version 7 |
| Expected | A thành công; B nhận conflict; dữ liệu của A còn nguyên |
| Invariant | Version không bị quay lùi; không mất thay đổi đã commit |
| Oracle | Profile representation, version, audit và response |

## 11. Test hai thao tác tạo cùng business key

Hai request có thể cùng tạo một tài nguyên với external reference giống nhau. Nếu ứng dụng chỉ kiểm tra trước khi insert, cả hai có thể cùng thấy chưa tồn tại.

Ví dụ:

1. A kiểm tra external_ref = EXT-100, không tìm thấy.
2. B kiểm tra EXT-100, không tìm thấy.
3. A insert.
4. B insert.

Nếu không có unique constraint hoặc thao tác insert nguyên tử, dữ liệu có thể bị trùng.

Test cần:

- Dùng hai request khác nhau nhưng cùng business key.
- Đồng bộ sau bước kiểm tra trước insert.
- Xác minh chỉ một tài nguyên được tạo.
- Xác minh request còn lại nhận conflict hoặc kết quả đã tồn tại theo contract.
- Xác minh side effect không bị phát hai lần.
- Kiểm tra scope: cùng key ở tenant khác có thể được phép nếu contract quy định.

## 12. Test hai worker cùng nhận một công việc

Trong hệ thống queue, hai worker có thể cạnh tranh nhận cùng một job nếu cơ chế claim không nguyên tử hoặc lease hết hạn trong khi worker cũ vẫn chạy.

### 12.1. Mô hình claim

Một job có thể có trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| READY | Có thể được nhận |
| CLAIMED | Một worker đã nhận |
| RUNNING | Đang xử lý |
| COMPLETED | Hoàn tất |
| FAILED | Thất bại theo contract |
| RETRYABLE | Có thể được nhận lại |

Khi hai worker cùng claim một job READY, chỉ một worker được trở thành owner hợp lệ. Worker còn lại phải nhận biết job đã được claim hoặc nhận một job khác.

### 12.2. Lease và fencing token

Một lease cấp quyền sở hữu trong một khoảng thời gian. Nếu lease hết hạn, worker khác có thể nhận công việc. Tuy nhiên worker cũ có thể vẫn chạy do pause dài hoặc mất kết nối rồi tiếp tục.

Fencing token là một giá trị tăng dần gắn với mỗi lần cấp quyền. Storage hoặc resource đích từ chối thao tác từ token cũ hơn token mới nhất. Cơ chế này giúp ngăn worker đã mất lease tiếp tục ghi dữ liệu.

Test nên mô phỏng:

- Worker A nhận lease token 10.
- Lease A hết hạn.
- Worker B nhận token 11.
- A tiếp tục và cố ghi kết quả bằng token 10.
- B ghi bằng token 11.

Expected: storage từ chối thao tác stale từ A nếu contract dùng fencing token.

### 12.3. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-WORKER-005 |
| Requirement | REQ-JOB-SINGLE-OWNER-01 |
| Tiền điều kiện | Job J-01 ở trạng thái READY |
| Đầu vào | Worker A và B cùng claim J-01 |
| Hành động | Đồng bộ hai worker tại điểm claim |
| Expected | Chỉ một worker nhận quyền sở hữu hợp lệ |
| Invariant | Không có hai owner hiện hành cùng lúc |
| Oracle | Job state, lease owner, token và execution ledger |

## 13. Write skew: hai thao tác ghi khác row nhưng phá cùng invariant

Một số race condition không thể phát hiện bằng cách chỉ kiểm tra cùng row. Hai thao tác có thể đọc cùng điều kiện tổng thể rồi cập nhật các bản ghi khác nhau.

Ví dụ lịch trực có hai bác sĩ A và B, invariant là luôn có ít nhất một bác sĩ trực:

1. Transaction A đọc thấy A và B đều ON_DUTY.
2. Transaction B cũng đọc thấy cả hai đều ON_DUTY.
3. A đổi A thành OFF_DUTY.
4. B đổi B thành OFF_DUTY.
5. Hai transaction ghi hai row khác nhau và cùng commit.
6. Không còn bác sĩ nào trực.

Test phải kiểm tra invariant trên toàn bộ tập dữ liệu sau khi hai transaction hoàn tất. Một test chỉ kiểm tra từng row được cập nhật thành công có thể bỏ sót lỗi.

### 13.1. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-WRITESKEW-006 |
| Requirement | REQ-SCHEDULE-ONCALL-01 |
| Tiền điều kiện | A và B đều ON_DUTY |
| Đầu vào | A yêu cầu nghỉ; B yêu cầu nghỉ |
| Hành động | Đồng bộ hai transaction sau khi đọc tập nhân sự đang trực |
| Expected | Không cho phép trạng thái cuối có 0 người trực |
| Invariant | Số nhân sự ON_DUTY luôn lớn hơn hoặc bằng 1 |
| Oracle | Bảng lịch trực, transaction result và audit |

## 14. Thiết kế test cho lock, timeout và deadlock

Khi hệ thống dùng lock, test cần kiểm tra hành vi khi một thao tác đang giữ tài nguyên và thao tác khác muốn truy cập.

Các trường hợp:

- B chờ trong khi A giữ lock.
- A commit và B tiếp tục với dữ liệu mới.
- A rollback và B tiếp tục.
- B vượt lock timeout.
- Hai transaction lấy nhiều lock theo thứ tự ngược nhau.
- Lock owner bị crash.
- Lease hết hạn nhưng worker cũ chưa dừng.

### 14.1. Lock timeout

Expected result cần xác định:

- Mã lỗi hoặc trạng thái trả về.
- Transaction có rollback hoàn toàn không.
- Client có thể retry không.
- Side effect có được thực hiện trước timeout không.
- Tài nguyên có được giải phóng sau khi owner kết thúc không.

### 14.2. Deadlock

Deadlock có thể xuất hiện khi A khóa tài nguyên X rồi chờ Y, trong khi B khóa Y rồi chờ X.

Test nên tạo thứ tự khóa có kiểm soát và xác minh:

- Database chọn transaction bị rollback theo hành vi được hỗ trợ.
- Transaction còn lại có thể hoàn tất.
- Ứng dụng xử lý deadlock theo chính sách retry.
- Không có một phần dữ liệu được commit sai.
- Side effect ngoài transaction không bị lặp.

Không dùng sleep để cố tạo deadlock. Dùng barrier hoặc hook sau khi mỗi transaction đã lấy lock đầu tiên.

## 15. Test side effect khi hai thao tác cạnh tranh

Một request có thể thay đổi database và đồng thời phát event, gửi email, gọi provider hoặc ghi ledger. Nếu chỉ kiểm tra row chính, test có thể bỏ sót tác động trùng.

Ví dụ khi hai request cùng xác nhận một booking:

- Một booking active.
- Một seat assignment.
- Một event BookingConfirmed theo contract.
- Một email xác nhận nếu chính sách yêu cầu gửi một lần.

Nếu API trả conflict cho một request nhưng vẫn phát event xác nhận, hệ thống vi phạm contract.

### 15.1. Ma trận side effect

| Side effect | Oracle |
|---|---|
| Database row | Số lượng và trạng thái bản ghi |
| Ledger | Tổng debit/credit theo giao dịch đã commit |
| Message | Event ID, operation ID và số lần consumer áp dụng |
| Email/SMS | Số notification được phát theo contract |
| External provider | Transaction reference hoặc idempotency record |
| Audit | Actor, version, request và kết quả |
| Cache | Giá trị sau commit, invalidation và consistency policy |

### 15.2. Kiểm tra ranh giới commit

Test nên mô phỏng:

- Lỗi trước commit.
- Commit thành công nhưng response mất.
- Commit thành công nhưng publish event lỗi.
- Event được publish nhưng worker crash trước ACK.
- Worker retry sau khi side effect đã được commit.

Mỗi điểm lỗi cần expected result riêng. Không gộp mọi lỗi thành “request phải retry thành công”.

## 16. Phân biệt tính đúng của kết quả với tính công bằng

Một hệ thống có thể giữ invariant nhưng vẫn có vấn đề về fairness hoặc starvation. Ví dụ một request luôn bị từ chối vì request khác liên tục chiếm lock trước.

Các thuộc tính có thể cần kiểm tra:

- Không có worker nào bị bỏ đói vô hạn.
- Request chờ lâu được xử lý theo chính sách ưu tiên.
- Lock được giải phóng khi transaction kết thúc.
- Thời gian chờ nằm trong giới hạn được công bố.
- Một actor không thể chiếm tài nguyên vượt quota.

Fairness không phải lúc nào cũng là yêu cầu. Nếu contract không quy định thứ tự ưu tiên, test không nên áp đặt một thứ tự cụ thể. Có thể kiểm tra liveness ở mức hệ thống: thao tác cuối cùng phải hoàn tất hoặc thất bại có kiểm soát trong giới hạn.

## 17. Liveness và safety trong concurrency test

Hai nhóm thuộc tính giúp tổ chức oracle:

- **Safety:** điều xấu không bao giờ xảy ra. Ví dụ không oversell, không debit trùng, không có hai owner hợp lệ cùng lúc.
- **Liveness:** điều tốt cuối cùng xảy ra. Ví dụ request không bị treo vô hạn, lock được giải phóng và worker có thể tiếp tục xử lý.

Một hệ thống có thể thỏa safety nhưng vi phạm liveness: không bán vượt tồn nhưng mọi request đều bị khóa và timeout. Ngược lại, hệ thống có thể có liveness nhưng vi phạm safety: request luôn được xử lý nhanh nhưng tồn kho âm.

Test cần kiểm tra cả hai khi contract yêu cầu.

## 18. Cấu trúc một concurrency test case

Một test case cạnh tranh nên có các trường:

| Trường | Mục đích |
|---|---|
| Test ID | Định danh duy nhất |
| Requirement ID | Quy tắc nguồn |
| Risk | Hậu quả nếu xảy ra lỗi |
| Shared resource | Tài nguyên hoặc invariant chung |
| Initial state | Trạng thái trước test |
| Operation A | Actor, input, read set, write set |
| Operation B | Actor, input, read set, write set |
| Synchronization point | Barrier, hook hoặc điều kiện đồng bộ |
| Execution schedule | Thứ tự các bước cần tạo |
| Expected responses | Kết quả từng request |
| Expected final state | Trạng thái cuối |
| Invariants | Điều kiện phải luôn đúng |
| Side effects | Các tác động cần kiểm tra |
| Evidence | Log, trace, database snapshot, ledger |
| Reproducibility | Seed, worker ID, schedule hoặc cấu hình |

### 18.1. Mẫu test case tổng quát

~~~text
Test ID:
Requirement:
Risk:
Shared resource:
Initial state:
Operation A:
Operation B:
Synchronization point:
Execution schedule:
Expected response A:
Expected response B:
Expected final state:
Invariant:
Side effects:
Evidence:
Reproduction data:
~~~

Nếu thiếu initial state hoặc synchronization point, test có thể không tái tạo được tranh chấp. Nếu thiếu invariant hoặc expected final state, test có thể chỉ chứng minh request đã chạy chứ không chứng minh dữ liệu đúng.

## 19. Ma trận tình huống hai thao tác cạnh tranh

Ma trận dưới đây giúp chọn các tình huống có ý nghĩa. Không cần chạy mọi tổ hợp nếu rủi ro thấp; ưu tiên theo hậu quả và xác suất.

| ID | Tài nguyên | Operation A | Operation B | Rủi ro chính |
|---|---|---|---|---|
| C-01 | Ghế cuối | Đặt ghế | Đặt ghế | Overbooking |
| C-02 | SKU | Xuất 6 | Xuất 5 | Oversell hoặc lost update |
| C-03 | Số dư | Rút 700k | Rút 700k | Overdraw hoặc debit sai |
| C-04 | Hồ sơ | Sửa địa chỉ | Sửa địa chỉ | Ghi đè cập nhật |
| C-05 | Business key | Tạo đơn EXT-1 | Tạo đơn EXT-1 | Duplicate resource |
| C-06 | Job | Worker A claim | Worker B claim | Hai owner cùng xử lý |
| C-07 | Lịch trực | A nghỉ | B nghỉ | Write skew |
| C-08 | Lease | A gia hạn | B chiếm sau TTL | Worker stale ghi dữ liệu |
| C-09 | Tài khoản | Chuyển tiền A→B | Chuyển tiền B→A | Deadlock hoặc sai số dư |
| C-10 | Reservation | Hủy giữ chỗ | Đặt chỗ mới | Tranh chấp thời điểm giải phóng |

## 20. Kiểm soát dữ liệu và môi trường chạy

Concurrency test cần môi trường có thể tạo trạng thái ban đầu chính xác và quan sát kết quả sau tất cả thao tác.

Trước khi chạy:

- Tạo fixture riêng cho mỗi test.
- Dùng resource key không đụng với test khác.
- Kiểm soát transaction và connection pool.
- Xác định database engine và isolation level.
- Đồng bộ đồng hồ nếu timestamp tham gia vào logic.
- Tắt hoặc kiểm soát job nền có thể thay đổi cùng dữ liệu.
- Dọn dữ liệu sau test.
- Thu thập trace và log theo operation ID.

### 20.1. Tránh test can thiệp lẫn nhau

Hai test chạy song song có thể vô tình dùng cùng SKU hoặc account. Khi đó kết quả fail không xuất phát từ hai thao tác trong test case mà do test suite cạnh tranh với chính nó.

Có thể:

- Tạo tenant hoặc resource riêng.
- Dùng namespace theo test run.
- Seed dữ liệu độc lập.
- Dùng transaction rollback khi phù hợp.
- Tuần tự hóa test chỉ khi tài nguyên không thể cô lập.

Không nên dùng một fixture dùng chung rồi kỳ vọng mọi test concurrency chạy độc lập.

### 20.2. Kiểm tra sau cleanup

Sau test, xác minh:

- Không còn transaction mở.
- Lock hoặc lease đã được giải phóng.
- Worker và task nền đã dừng.
- Fixture được xóa hoặc reset.
- Message kiểm thử không còn trong queue ngoài ý muốn.
- Không có side effect thật ở môi trường ngoài.

Cleanup lỗi có thể làm các test sau bị ảnh hưởng và cần được báo riêng.

## 21. Đo lường chất lượng concurrency test

Không nên chỉ đo số request gửi đồng thời. Các chỉ số hữu ích hơn:

- Số lịch xen kẽ có chủ đích đã chạy.
- Số điểm tranh chấp được kích hoạt.
- Tỷ lệ test thực sự đồng bộ tại read/check/write.
- Số invariant được kiểm tra.
- Số trạng thái cuối được đối chiếu với mô hình tuần tự.
- Số request thành công, conflict, timeout và rollback.
- Tỷ lệ tái hiện khi chạy lại cùng lịch.
- Số finding đã chuyển thành regression.
- Thời gian chạy và mức tài nguyên.

Coverage code có thể hỗ trợ, nhưng không chứng minh hai thao tác đã thực sự chồng lấn tại điểm cần kiểm tra. Cần log barrier, hook hoặc trace để chứng minh lịch thực thi.

## 22. Những sai lầm thường gặp

- **Chỉ gửi hai request gần nhau:** chưa bảo đảm chúng cạnh tranh ở điểm đọc/ghi.
- **Dùng sleep cố định:** lịch thực thi không ổn định giữa các môi trường.
- **Chỉ kiểm tra response:** bỏ sót invariant bị phá trong database.
- **Không định nghĩa tài nguyên chung:** test không có mục tiêu rõ.
- **Không tính reservation hoặc side effect:** oracle thiếu một phần trạng thái nghiệp vụ.
- **Giả định cả hai request phải thành công:** bỏ qua conflict là kết quả hợp lệ.
- **Chỉ test cùng một row:** bỏ sót write skew trên nhiều row.
- **Chỉ test tuần tự:** không kích hoạt race condition.
- **Không kiểm tra timeout và deadlock:** bỏ sót lỗi liveness.
- **Dùng fixture chung:** các test tự tạo tranh chấp ngoài dự kiến.
- **Không ghi lịch thực thi:** khó tái hiện lỗi.
- **Không phân biệt retry với thao tác mới:** deduplicate nhầm hoặc tạo side effect trùng.
- **Không kiểm tra sau commit:** response thành công có thể chưa phản ánh side effect cuối.
- **Chỉ dựa vào coverage:** không chứng minh interleaving quan trọng đã xảy ra.

## 23. Checklist review test cạnh tranh

| Nhóm | Câu hỏi |
|---|---|
| Resource | Hai thao tác có thật sự tác động cùng tài nguyên hoặc invariant không? |
| Scope | Tài nguyên được chia sẻ trong phạm vi nào? |
| Initial state | Trạng thái ban đầu có tạo được điều kiện tranh chấp không? |
| Operation A/B | Input, actor, read set và write set đã rõ chưa? |
| Invariant | Có quy tắc cụ thể để đánh giá trạng thái cuối không? |
| Schedule | Lịch xen kẽ có được mô tả và điều khiển không? |
| Synchronization | Barrier hoặc hook đặt đúng điểm tranh chấp chưa? |
| Responses | Expected result của từng request có theo contract không? |
| Final state | Có đọc từ nguồn dữ liệu có thẩm quyền không? |
| Side effects | Ledger, event, notification và provider có được kiểm tra không? |
| Safety | Có ngăn overbooking, oversell, duplicate hoặc mất dữ liệu không? |
| Liveness | Có timeout, deadlock hoặc starvation cần kiểm tra không? |
| Isolation | Test có chạy độc lập với fixture và worker khác không? |
| Reproduction | Có lưu schedule, trace, worker ID và operation ID không? |
| Traceability | Test có liên kết requirement, risk và invariant không? |

## 24. Quy trình thực hành

Khi thiết kế test cho hai thao tác cạnh tranh cùng tài nguyên:

1. Chọn tài nguyên hoặc invariant có rủi ro đáng kể.
2. Xác định scope, business key và nguồn dữ liệu có thẩm quyền.
3. Viết invariant và các kết quả được contract cho phép.
4. Mô tả riêng Operation A và Operation B, gồm input, actor, read set và write set.
5. Vẽ lịch tuần tự để xác định kết quả chuẩn.
6. Xác định lịch xen kẽ có thể làm sai kết quả.
7. Chọn barrier, latch hoặc hook để điều khiển điểm tranh chấp.
8. Chạy hai thao tác với fixture cô lập và trace đầy đủ.
9. Kiểm tra response từng request, trạng thái cuối và mọi side effect.
10. Đối chiếu kết quả với invariant và một thứ tự tuần tự hợp lệ nếu contract yêu cầu.
11. Kiểm tra timeout, rollback, deadlock, retry và cleanup.
12. Lưu lịch thực thi để tái hiện và chuyển finding thành regression test.
13. Liên kết test với requirement, risk và bằng chứng kiểm thử.

Thiết kế concurrency test tốt bắt đầu từ tài nguyên chung và invariant, không bắt đầu từ việc tăng số lượng request. Khi lịch thực thi được điều khiển, expected result của từng thao tác được xác định và trạng thái cuối được kiểm tra độc lập, test có thể phát hiện các lỗi như overbooking, oversell, lost update, duplicate side effect, write skew và hai worker cùng sở hữu một công việc. Khả năng truy vết từ test đến requirement và risk giúp nhóm giải thích vì sao một kết quả là hợp lệ và vì sao một lịch cạnh tranh cụ thể cần được bảo vệ.
