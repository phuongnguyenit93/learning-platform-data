# Giảm chia sẻ, thứ tự lấy khóa và vòng đời khóa an toàn

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học tìm hiểu cách CPU, bộ nhớ, tiến trình, luồng và hệ điều hành phối hợp để thực thi chương trình. Khi nhiều luồng cùng truy cập dữ liệu, hệ thống phải bảo đảm rằng các thao tác đồng thời không làm hỏng trạng thái chung. Khóa (lock) là một cơ chế đồng bộ phổ biến, nhưng chỉ dùng khóa thôi chưa đủ: thiết kế tốt cần giảm lượng trạng thái được chia sẻ, thống nhất thứ tự lấy nhiều khóa và quản lý vòng đời của khóa cùng dữ liệu mà khóa bảo vệ.

Bài học tập trung vào ba câu hỏi thực tế: có thể tránh chia sẻ dữ liệu nào, nếu cần nhiều khóa thì lấy theo thứ tự nào, và làm sao bảo đảm khóa luôn tồn tại, được giải phóng đúng cách trong suốt vòng đời của đối tượng và luồng.

## 1. Vì sao chia sẻ trạng thái làm tăng độ phức tạp?

Một biến cục bộ thuộc về một lần gọi hàm hoặc một luồng thực thi. Nếu chỉ một luồng có quyền truy cập biến đó, chương trình thường không cần đồng bộ. Ngược lại, khi nhiều luồng có thể đọc và ghi cùng một vùng dữ liệu, kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác.

Ví dụ, hai luồng cùng tăng một bộ đếm:

~~~text
counter = 10

Thread A: đọc counter       -> 10
Thread B: đọc counter       -> 10
Thread A: tính 10 + 1       -> 11
Thread B: tính 10 + 1       -> 11
Thread A: ghi counter       -> 11
Thread B: ghi counter       -> 11
~~~

Kết quả cuối cùng là 11 dù có hai lần tăng. Thao tác tăng không nhất thiết là một hành động nguyên tử; nó có thể gồm đọc, tính toán và ghi. Khi các bước của hai luồng xen kẽ, một cập nhật bị mất. Đây là **race condition**. Nếu kết quả phụ thuộc vào lịch chạy không được kiểm soát, lỗi có thể xuất hiện không ổn định và khó tái hiện.

Một khóa loại trừ tương hỗ (mutex) có thể bảo vệ đoạn mã cập nhật:

~~~text
acquire(counter_lock)
try:
    counter = counter + 1
finally:
    release(counter_lock)
~~~

Tại một thời điểm chỉ một luồng được giữ khóa, vì vậy hai thao tác cập nhật không thể xen kẽ trong đoạn được bảo vệ. Tuy nhiên, mỗi khóa cũng tạo ra chi phí: luồng có thể phải chờ, việc lấy và nhả khóa cần thao tác đồng bộ, và nhiều luồng cùng tranh chấp có thể làm giảm khả năng mở rộng.

Một nguyên tắc thiết kế hữu ích là **giảm trạng thái có thể thay đổi và được chia sẻ**. Nếu một dữ liệu không cần chia sẻ, đừng đưa nó vào vùng trạng thái chung. Nếu dữ liệu có thể bất biến sau khi tạo, nhiều luồng có thể đọc mà không cần khóa ghi. Nếu một luồng có thể sở hữu dữ liệu trong suốt một giai đoạn, hãy giới hạn quyền truy cập theo quyền sở hữu đó.

## 2. Giảm chia sẻ trước khi thêm khóa

Giảm chia sẻ làm giảm số điểm mà các luồng có thể xung đột. Đây thường là cách đơn giản nhất để giảm cả lỗi đồng thời lẫn chi phí đồng bộ.

### 2.1. Giữ dữ liệu ở phạm vi cục bộ của luồng

Nếu mỗi luồng xử lý dữ liệu riêng, hãy để dữ liệu đó ở biến cục bộ hoặc trong một vùng trạng thái chỉ luồng đó sở hữu. Chẳng hạn, khi xử lý một lô yêu cầu, mỗi luồng có thể dùng bộ đệm tạm riêng rồi chỉ gửi kết quả cuối cùng tới nơi tổng hợp.

~~~text
worker():
    local_result = create_local_result()

    for item in assigned_items:
        process(item, local_result)

    publish_completed_result(local_result)
~~~

Trong phần xử lý, các luồng không ghi vào cùng một bộ đệm. Việc tổng hợp được thực hiện tại một điểm có đồng bộ rõ ràng hoặc bằng cách chuyển kết quả qua hàng đợi an toàn luồng.

Cách này phù hợp với xử lý theo lô, tính toán song song và các tác vụ có thể chia dữ liệu đầu vào thành những phần độc lập. Cần xác định rõ ai sở hữu dữ liệu sau khi chuyển giao để tránh hai luồng cùng tiếp tục sửa một đối tượng.

### 2.2. Ưu tiên dữ liệu bất biến

Dữ liệu bất biến (immutable data) không thay đổi sau khi khởi tạo. Nhiều luồng có thể đọc cùng một đối tượng bất biến mà không phải phối hợp để bảo vệ các lần ghi, vì không có lần ghi nào sau khi đối tượng được công bố.

Ví dụ, một cấu hình máy chủ được nạp lúc khởi động có thể được tạo thành một cấu trúc bất biến. Các luồng yêu cầu chỉ đọc cấu hình đó. Khi cần cập nhật, hệ thống tạo một phiên bản mới rồi công bố tham chiếu tới phiên bản mới theo cơ chế an toàn; các luồng đang dùng phiên bản cũ tiếp tục hoàn tất với dữ liệu nhất quán.

Cần lưu ý rằng một đối tượng chỉ bất biến thực sự khi các đối tượng con mà nó tham chiếu cũng không bị sửa theo cách làm thay đổi quan sát của người đọc. Một lớp có trường tham chiếu bất biến nhưng trỏ tới danh sách dùng chung có thể sửa vẫn chưa phải dữ liệu bất biến hoàn toàn.

### 2.3. Chuyển thông điệp thay vì cùng sửa một đối tượng

Với mô hình truyền thông điệp (message passing), một luồng gửi dữ liệu tới hàng đợi; luồng nhận lấy thông điệp và cập nhật trạng thái do nó sở hữu. Thay vì nhiều luồng cùng ghi vào một cấu trúc, mỗi trạng thái có một nơi chịu trách nhiệm cập nhật.

~~~text
Producer threads
    |
    | send messages
    v
Thread-safe queue
    |
    | receive one message at a time
    v
State-owning worker
    |
    v
Owned mutable state
~~~

Hàng đợi vẫn cần đồng bộ nội bộ, nhưng quyền sửa trạng thái nghiệp vụ được tập trung. Mô hình này thường dễ suy luận hơn khi mỗi thực thể hoặc phân vùng có một luồng sở hữu. Nó cũng là nền tảng của nhiều thiết kế actor và hệ thống xử lý sự kiện.

Truyền thông điệp không tự động loại bỏ mọi race condition. Cần quy định liệu thông điệp có được gửi lại, xử lý lặp, xử lý sai thứ tự hay bị bỏ khi hàng đợi đầy hay không. Nếu hai consumer cùng xử lý một thông điệp, trạng thái đích vẫn có thể cần cơ chế đồng bộ hoặc bảo đảm phân phối độc quyền.

### 2.4. Chia vùng dữ liệu và quyền ghi

Nếu trạng thái lớn không thể gom về một chủ sở hữu, có thể chia thành các phân vùng (shards). Mỗi phân vùng có khóa riêng hoặc một luồng sở hữu riêng. Ví dụ, bộ đếm theo người dùng có thể được chia theo mã người dùng; hai thao tác trên hai người dùng khác nhau không phải chờ cùng một khóa toàn cục.

Chia nhỏ khóa (fine-grained locking) tăng khả năng chạy đồng thời khi các luồng thường thao tác trên các phần độc lập. Đổi lại, nó làm tăng số khóa cần quản lý và số trường hợp phải lấy nhiều khóa cùng lúc. Một khóa lớn (coarse-grained locking) dễ hiểu và dễ bảo vệ bất biến hơn, nhưng có thể khiến các thao tác không liên quan phải chờ nhau.

| Thiết kế | Ưu điểm | Chi phí hoặc rủi ro |
| --- | --- | --- |
| Một khóa bảo vệ toàn bộ trạng thái | Đơn giản, ít thứ tự khóa cần quản lý | Tranh chấp cao, giảm khả năng chạy đồng thời |
| Một khóa cho từng phân vùng | Các phân vùng độc lập có thể tiến hành song song | Cần quy tắc khi thao tác liên quan nhiều phân vùng |
| Một luồng sở hữu mỗi phân vùng | Quyền ghi rõ ràng, ít khóa ở tầng nghiệp vụ | Cần hàng đợi, định tuyến và xử lý thông điệp |
| Dữ liệu bất biến | Nhiều luồng đọc an toàn, dễ chia sẻ | Cập nhật cần tạo và công bố phiên bản mới |

Chọn mức chia nhỏ dựa trên cách truy cập thực tế. Nếu các luồng thường xuyên cần cập nhật nhiều phần cùng lúc, việc chia nhỏ có thể làm chi phí phối hợp tăng mạnh.

### 2.5. Giữ đoạn tới hạn ngắn và rõ

Đoạn tới hạn (critical section) là phần mã truy cập trạng thái được khóa bảo vệ. Đoạn này nên chỉ chứa những thao tác cần tính nguyên tử đối với trạng thái đó.

Ví dụ, thay vì giữ khóa trong lúc ghi nhật ký ra đĩa:

~~~text
acquire(lock)
try:
    update_shared_state()
    write_log_to_disk()
finally:
    release(lock)
~~~

có thể chụp dữ liệu cần ghi khi đang giữ khóa, sau đó nhả khóa trước khi thực hiện I/O:

~~~text
acquire(lock)
try:
    update_shared_state()
    log_snapshot = copy_required_fields()
finally:
    release(lock)

write_log_to_disk(log_snapshot)
~~~

Cách thứ hai chỉ an toàn nếu `log_snapshot` không còn tham chiếu tới dữ liệu có thể bị thay đổi hoặc giải phóng sau khi nhả khóa. Nếu chỉ sao chép con trỏ tới một đối tượng dùng chung, luồng khác vẫn có thể thay đổi đối tượng đó trong lúc ghi log.

Tránh giữ khóa khi thực hiện thao tác chậm hoặc khó dự đoán như gọi mạng, đọc ghi tệp, chờ người dùng, ngủ, chờ một tác vụ khác hoặc gọi callback do mã bên ngoài cung cấp. Những thao tác này kéo dài thời gian giữ khóa và có thể gọi ngược vào mã đang cố lấy cùng khóa.

## 3. Khóa bảo vệ bất biến nào?

Một khóa cần có phạm vi bảo vệ được mô tả rõ. Câu hỏi quan trọng không chỉ là “biến nào có khóa?” mà là “những điều kiện nào phải luôn đúng khi các luồng quan sát trạng thái?”

Ví dụ, một hàng đợi có thể có hai trường `items` và `count`. Bất biến của nó là `count` phải bằng số phần tử trong `items`. Nếu một luồng cập nhật `items` rồi nhả khóa trước khi cập nhật `count`, luồng khác có thể quan sát trạng thái không nhất quán. Vì vậy, cả hai trường phải được cập nhật trong cùng một vùng khóa.

Một quy tắc thực hành là:

- Ghi rõ bất biến mà khóa bảo vệ.
- Mọi đường đọc hoặc ghi trạng thái liên quan phải tuân theo cùng giao thức đồng bộ.
- Không để một hàm khác sửa trực tiếp trường nội bộ mà bỏ qua khóa.
- Không trả về con trỏ hoặc tham chiếu cho phép sửa trạng thái sau khi khóa đã được nhả, trừ khi có một cơ chế quyền sở hữu hoặc đồng bộ khác bảo đảm an toàn.
- Ghi rõ khóa nào phải được giữ khi gọi một hàm nội bộ.

Nếu một số thao tác dùng khóa nhưng thao tác khác đọc cùng dữ liệu mà không khóa, khóa không còn bảo vệ được bất biến. Trong một số trường hợp có thể dùng biến nguyên tử cho một trường đơn giản, nhưng một biến nguyên tử riêng lẻ không tự bảo vệ quan hệ giữa nhiều trường.

Trong các ngôn ngữ có mô hình bộ nhớ xác định, thao tác nhả khóa và lần lấy khóa thành công tiếp theo trên cùng mutex tạo quan hệ đồng bộ để các cập nhật trước đó được luồng sau quan sát. Đây là một phần lý do mutex vừa loại trừ truy cập đồng thời vừa giúp thiết lập khả năng nhìn thấy dữ liệu. Tính chất này chỉ có tác dụng khi các luồng thực sự dùng cùng khóa theo giao thức đã định.

## 4. Deadlock khi lấy nhiều khóa

Deadlock (bế tắc) xảy ra khi một nhóm luồng chờ nhau theo cách không luồng nào có thể tiếp tục. Một nguyên nhân phổ biến là các luồng lấy cùng tập khóa theo thứ tự khác nhau.

Giả sử có hai khóa `L1` và `L2`:

~~~text
Thread A                 Thread B
--------                 --------
acquire(L1)              acquire(L2)
                         |
                         v
                         acquire(L1) -> waits
acquire(L2) -> waits
~~~

Thread A giữ `L1` và chờ `L2`. Thread B giữ `L2` và chờ `L1`. Mỗi luồng giữ một tài nguyên mà luồng kia cần, nên cả hai cùng bị chặn.

### 4.1. Bốn điều kiện dẫn tới deadlock

Bốn điều kiện Coffman thường được dùng để giải thích deadlock:

1. **Loại trừ tương hỗ:** ít nhất một tài nguyên chỉ một luồng có thể sử dụng tại một thời điểm.
2. **Giữ và chờ:** luồng đang giữ tài nguyên tiếp tục chờ tài nguyên khác.
3. **Không thể thu hồi:** hệ thống không tùy ý lấy tài nguyên đang được luồng giữ để cấp cho luồng khác.
4. **Chờ vòng tròn:** tồn tại chuỗi luồng mà mỗi luồng chờ tài nguyên do luồng kế tiếp giữ, và chuỗi quay lại điểm bắt đầu.

Với mutex thông thường, điều kiện loại trừ tương hỗ là có chủ đích. Cách thiết kế phổ biến là phá điều kiện chờ vòng tròn bằng cách áp đặt thứ tự lấy khóa nhất quán. Các hệ thống khác có thể dùng timeout, thử lấy khóa rồi nhả các khóa đã giữ khi thất bại, hoặc thiết kế lại quyền sở hữu để tránh giữ nhiều tài nguyên cùng lúc.

### 4.2. Đặt một thứ tự toàn cục cho khóa

Gán mỗi khóa một thứ hạng (rank) hoặc một vị trí trong thứ tự toàn cục. Mọi luồng phải lấy khóa theo thứ tự tăng dần và không được lấy khóa thứ hạng thấp hơn trong khi đang giữ khóa thứ hạng cao hơn.

Ví dụ:

~~~text
L1 rank = 10
L2 rank = 20
L3 rank = 30

Hợp lệ: acquire(L1) -> acquire(L2) -> acquire(L3)
Không hợp lệ: acquire(L3) -> acquire(L1)
~~~

Nếu mọi luồng tuân thủ cùng một thứ tự, một chu trình chờ vòng tròn không thể hình thành: mỗi cạnh trong chu trình phải đi từ khóa có thứ hạng thấp sang khóa có thứ hạng cao, nhưng một chu trình không thể tăng thứ hạng liên tục rồi quay lại thứ hạng ban đầu.

Quy tắc này cần áp dụng xuyên suốt hệ thống, kể cả những khóa được lấy gián tiếp bên trong hàm được gọi. Một hàm tưởng như chỉ cập nhật cache có thể lấy thêm khóa cache; nếu người gọi đang giữ khóa có thứ hạng cao hơn, thứ tự tổng thể có thể bị đảo. Vì vậy, nên ghi rõ hợp đồng khóa của các hàm nội bộ và tránh gọi mã không kiểm soát khi đang giữ khóa.

### 4.3. Sắp xếp đối tượng khi cần khóa nhiều bản ghi

Một ví dụ thường gặp là chuyển tiền giữa hai tài khoản. Mỗi tài khoản có một khóa bảo vệ số dư. Nếu luồng chuyển từ A sang B lấy khóa A rồi khóa B, trong khi luồng khác chuyển từ B sang A lấy khóa B rồi khóa A, hai luồng có thể deadlock.

Có thể chọn thứ tự dựa trên một định danh ổn định của tài khoản:

~~~text
transfer(source, destination, amount):
    if source == destination:
        return

    (first, second) = sort_by_stable_id(source, destination)

    acquire(first.lock)
    try:
        acquire(second.lock)
        try:
            verify_balance(source, amount)
            debit(source, amount)
            credit(destination, amount)
        finally:
            release(second.lock)
    finally:
        release(first.lock)
~~~

Dù hướng chuyển tiền là A sang B hay B sang A, hai luồng đều lấy khóa theo cùng thứ tự định danh. Phần kiểm tra và cập nhật số dư diễn ra khi cả hai khóa được giữ, nên không luồng nào chen vào giữa để làm thay đổi trạng thái liên quan.

Định danh dùng để sắp xếp phải ổn định và không trùng trong phạm vi cần áp dụng thứ tự. Nếu dùng địa chỉ đối tượng, cần một phép so sánh có thứ tự toàn phần được ngôn ngữ hoặc runtime bảo đảm; không nên tự giả định rằng phép so sánh con trỏ bất kỳ luôn tạo ra thứ tự hợp lệ. Với hệ thống thực tế, mã định danh bất biến thường dễ kiểm soát hơn.

### 4.4. Cơ chế khóa nhiều mutex có sẵn

Một số thư viện cung cấp hàm lấy nhiều khóa theo cách tránh deadlock. Chẳng hạn, từ C++17, `std::scoped_lock` có thể khóa nhiều mutex trong một thao tác:

~~~cpp
{
    std::scoped_lock guard(accountA.mutex, accountB.mutex);
    transfer_balance(accountA, accountB, amount);
} // các mutex được nhả khi guard rời phạm vi
~~~

Cơ chế thư viện giúp tránh việc mỗi nơi tự triển khai thứ tự lấy khóa, nhưng không xóa bỏ yêu cầu thiết kế. Cần kiểm tra các khóa khác mà `transfer_balance` có thể lấy, không gọi callback không kiểm soát trong vùng khóa, và bảo đảm các đối tượng cùng mutex còn sống trong toàn bộ phạm vi guard.

## 5. Vòng đời khóa phải gắn với vòng đời dữ liệu

Khóa chỉ có ý nghĩa khi nó còn tồn tại và mọi luồng truy cập cùng dữ liệu đều dùng đúng khóa đó. Lỗi vòng đời thường xuất hiện khi đối tượng bị hủy trong lúc luồng khác vẫn đang giữ hoặc chờ khóa, khi khóa được khởi tạo quá muộn, hoặc khi mã giải phóng khóa không chạy do có nhánh lỗi.

### 5.1. Khởi tạo trước khi công bố đối tượng

Mutex phải được khởi tạo hoàn chỉnh trước khi đối tượng được chia sẻ với luồng khác. Không công bố con trỏ hoặc tham chiếu tới một đối tượng đang xây dựng dở rồi để luồng khác gọi phương thức trên đối tượng đó.

Tương tự, nếu một khóa bảo vệ nhiều trường, các trường và trạng thái ban đầu cần được thiết lập trước khi đối tượng trở nên có thể truy cập đồng thời. Việc khởi tạo một mutex không tự động làm cho mọi thao tác khởi tạo khác trở nên an toàn nếu đối tượng đã bị công bố quá sớm.

### 5.2. Tự động giải phóng bằng cấu trúc phạm vi

Lỗi thường gặp là lấy khóa rồi có nhánh trả về hoặc ngoại lệ khiến lệnh nhả khóa không được chạy:

~~~text
acquire(lock)

if invalid_input:
    return          // quên release(lock)

update_state()
release(lock)
~~~

Khi khóa không được nhả, luồng khác có thể chờ vô hạn. Một cách an toàn hơn là gắn việc giải phóng với phạm vi thực thi (scope-bound cleanup). Trong C++, RAII dùng đối tượng guard; trong Python có thể dùng `with`; trong Java thường dùng `try/finally` hoặc `Lock` cùng khối `finally`.

Ví dụ C++:

~~~cpp
void update_state() {
    std::lock_guard<std::mutex> guard(state_mutex);
    // cập nhật các trường được state_mutex bảo vệ
} // guard tự nhả khóa tại đây, kể cả khi thoát do ngoại lệ
~~~

Guard giúp bảo đảm khóa được nhả khi hàm trả về bình thường hoặc luồng thoát khỏi phạm vi do ngoại lệ. Cần giữ guard trong đúng phạm vi mong muốn; tạo guard ở phạm vi quá rộng sẽ khiến khóa bị giữ lâu hơn cần thiết.

### 5.3. Khóa không được sao chép tùy tiện

Mutex thường là tài nguyên đồng bộ không thể sao chép theo nghĩa thông thường. Nếu sao chép đối tượng chứa mutex bằng cách tạo một mutex mới, hai bản sao sẽ có hai khóa khác nhau nhưng có thể cùng trỏ tới dữ liệu chung. Khi đó, mỗi bản sao tưởng rằng mình đang bảo vệ dữ liệu, nhưng các luồng thực tế không loại trừ lẫn nhau.

Với đối tượng có mutex, hãy xác định rõ chính sách sao chép và di chuyển. Có thể cấm sao chép, hoặc định nghĩa thao tác sao chép tạo ra dữ liệu độc lập với mutex mới. Nếu đối tượng được chia sẻ qua con trỏ sở hữu, hãy chia sẻ cùng một đối tượng và cùng mutex bảo vệ trạng thái đó thay vì tạo các bản sao có khóa không liên kết.

### 5.4. Không hủy khóa khi còn người dùng

Không được hủy mutex, đối tượng được mutex bảo vệ hoặc bộ nhớ chứa chúng trong lúc có luồng đang giữ khóa, đang chờ khóa hay có thể bắt đầu một thao tác truy cập. Hủy một đối tượng như vậy có thể dẫn tới hành vi không xác định, truy cập bộ nhớ đã giải phóng hoặc lỗi rất khó tái hiện.

Một trình tự dừng an toàn thường gồm:

1. Đánh dấu đối tượng hoặc dịch vụ đang đóng để từ chối công việc mới.
2. Thông báo cho các luồng đang chờ rằng chúng cần kết thúc hoặc hoàn tất công việc.
3. Đánh thức các luồng đang chờ điều kiện nếu có sử dụng condition variable.
4. Chờ các luồng kết thúc bằng cơ chế join hoặc cơ chế quản lý vòng đời tương ứng.
5. Chỉ sau khi không còn thao tác nào có thể truy cập đối tượng, mới giải phóng dữ liệu và mutex.

Ví dụ, một dịch vụ có worker thread đọc hàng đợi không nên hủy hàng đợi và mutex ngay sau khi gửi tín hiệu dừng. Dịch vụ cần bảo đảm worker đã thức dậy, thoát khỏi vòng lặp và kết thúc trước khi tài nguyên được giải phóng.

### 5.5. Không để tham chiếu vượt khỏi thời gian khóa

Giả sử một phương thức lấy khóa rồi trả về tham chiếu tới một phần tử trong danh sách nội bộ. Sau khi phương thức nhả khóa, luồng gọi sử dụng tham chiếu đó trong khi luồng khác có thể xóa hoặc thay đổi danh sách. Khóa đã bảo vệ thao tác tìm phần tử, nhưng không bảo vệ thời gian sử dụng tham chiếu.

Các lựa chọn an toàn hơn gồm:

- Trả về một bản sao độc lập của dữ liệu cần đọc.
- Cung cấp một phương thức thực hiện toàn bộ thao tác trên dữ liệu bên trong vùng khóa.
- Dùng một đối tượng sở hữu có vòng đời được quản lý rõ ràng, kết hợp cơ chế đồng bộ phù hợp.
- Dùng snapshot bất biến để người gọi tiếp tục đọc sau khi khóa được nhả.

Đừng để một con trỏ hoặc tham chiếu thoát khỏi vùng khóa nếu người dùng nó không có cách bảo đảm đối tượng còn sống và không bị sửa không an toàn.

## 6. Các tình huống dễ phá vỡ hợp đồng khóa

### 6.1. Gọi callback khi đang giữ khóa

Callback có thể gọi ngược vào đối tượng hiện tại, lấy một khóa khác hoặc chờ một luồng đang cần khóa hiện tại. Điều này tạo ra deadlock hoặc kéo dài thời gian giữ khóa theo cách khó đoán.

Nếu có thể, hãy sao chép dữ liệu cần thiết trong vùng khóa, nhả khóa rồi mới gọi callback. Nếu callback bắt buộc phải chạy trong vùng khóa, hợp đồng cần quy định rõ callback được phép làm gì và thứ tự khóa nào phải tuân thủ.

### 6.2. Lấy lại cùng một mutex

Mutex thông thường không cho phép một luồng lấy lại chính mutex mà nó đang giữ. Nếu hàm A giữ khóa rồi gọi hàm B, và B lại cố lấy cùng khóa, luồng có thể tự chờ chính nó. Đây là deadlock do tái nhập (reentrancy).

Có loại recursive mutex cho phép cùng một luồng lấy khóa nhiều lần, nhưng dùng nó có thể che giấu thiết kế gọi lồng nhau khó hiểu. Chỉ nên chọn khi ngữ nghĩa tái nhập là yêu cầu thực sự và số lần khóa/mở được quản lý chính xác. Thông thường, nên tách hàm thành phần đã khóa và hàm tự lấy khóa, hoặc thiết kế lại để tránh lấy cùng khóa lặp lại.

### 6.3. Giữ khóa trong khi chờ điều kiện

Nếu một luồng giữ khóa rồi chờ một sự kiện mà chỉ luồng khác mới có thể tạo ra sau khi lấy cùng khóa, hai luồng sẽ chặn nhau. Với condition variable, luồng chờ thường phải nhả mutex trong lúc chờ và lấy lại mutex trước khi tiếp tục. Điều kiện cần kiểm tra trong vòng lặp vì luồng có thể thức dậy giả hoặc trạng thái đã thay đổi trước khi nó giành lại khóa.

~~~text
acquire(lock)
try:
    while not condition_is_true():
        wait(condition_variable, lock)

    consume_available_work()
finally:
    release(lock)
~~~

Hàm `wait` trong mô hình này thực hiện việc nhả mutex khi bắt đầu chờ và lấy lại mutex trước khi trả quyền điều khiển cho luồng. Điều kiện phải được kiểm tra lại dưới cùng mutex để tránh bỏ lỡ thay đổi giữa lúc kiểm tra và lúc ngủ.

### 6.4. Dùng timeout hoặc try-lock có chủ đích

`try_lock` cho phép thử lấy khóa mà không chờ vô hạn; timeout giới hạn thời gian chờ. Chúng hữu ích khi ứng dụng có thể chọn phương án khác nếu khóa bận. Tuy nhiên, chỉ thay `lock` bằng `try_lock` không tự giải quyết deadlock nếu chương trình giữ một khóa rồi liên tục thử khóa khác mà không nhả khóa đã giữ.

Một chiến lược tránh chờ vòng tròn có thể là thử lấy các khóa theo một kế hoạch, nếu thất bại thì nhả toàn bộ khóa đã lấy và thử lại sau. Cần có chính sách backoff hoặc ngẫu nhiên hóa phù hợp để tránh nhiều luồng lặp lại cùng nhịp và gây livelock, trong đó các luồng liên tục nhường nhau nhưng không hoàn thành công việc.

## 7. Hiệu năng và tính đúng đắn cần được cân bằng

Một thiết kế khóa có thể đúng nhưng vẫn hoạt động chậm. Khi nhiều luồng tranh chấp cùng mutex, chúng phải chờ nhau và phần lớn thời gian có thể bị tiêu tốn cho đồng bộ. Một số dấu hiệu cần quan sát gồm thời gian chờ khóa, thời gian giữ khóa, số lần tranh chấp, thông lượng và độ trễ ở các mức tải khác nhau.

Không nên chỉ tăng số luồng khi hệ thống chậm. Nếu tất cả luồng cùng tranh chấp một khóa toàn cục, thêm luồng có thể làm tình hình tệ hơn. Có thể xem xét:

- Giảm số lần truy cập trạng thái chung bằng cách gom nhiều cập nhật cục bộ rồi hợp nhất.
- Chia trạng thái theo khóa hoặc theo chủ sở hữu khi các thao tác thực sự độc lập.
- Rút ngắn đoạn tới hạn và chuyển I/O hoặc xử lý nặng ra ngoài.
- Dùng cấu trúc dữ liệu phù hợp với mô hình truy cập, chẳng hạn hàng đợi chuyên dụng hoặc cấu trúc đọc nhiều ghi ít.
- Đo thời gian chờ và giữ khóa để xác định khóa nào thực sự gây nghẽn.

Cũng cần phân biệt tranh chấp khóa với **false sharing**. False sharing xảy ra khi các luồng cập nhật những biến khác nhau nhưng các biến nằm trên cùng cache line, khiến cache coherence tạo ra lưu lượng trao đổi không cần thiết. Hai biến không cần dùng chung mutex vẫn có thể gây giảm hiệu năng do false sharing. Đây là vấn đề bố trí dữ liệu và cache, không phải cùng một loại lỗi với race condition.

Với dữ liệu đơn giản, atomic operation có thể thay thế mutex trong một số trường hợp. Nhưng khi một bất biến liên quan nhiều trường hoặc nhiều bước, atomic trên từng trường riêng lẻ có thể không bảo vệ được toàn bộ trạng thái. Chỉ chọn giải pháp không khóa khi đã xác định rõ thuật toán, quan hệ bộ nhớ và các trạng thái trung gian mà luồng khác có thể quan sát.

## 8. Quy trình thiết kế và rà soát khóa

Khi thiết kế một thành phần có trạng thái dùng chung, có thể áp dụng quy trình sau:

1. **Liệt kê trạng thái có thể thay đổi:** xác định trường nào được đọc hoặc ghi từ nhiều luồng.
2. **Giảm chia sẻ:** chuyển dữ liệu về phạm vi cục bộ, bất biến, quyền sở hữu riêng hoặc hàng đợi thông điệp nếu phù hợp.
3. **Xác định bất biến:** ghi rõ những trường và điều kiện phải được bảo vệ như một đơn vị.
4. **Chọn cơ chế đồng bộ:** mutex, read-write lock, atomic hoặc truyền thông điệp dựa trên mô hình truy cập.
5. **Đặt thứ tự khóa:** gán rank hoặc định danh ổn định; kiểm tra mọi đường gọi lồng nhau và mọi tài nguyên được khóa.
6. **Ràng buộc vòng đời:** khởi tạo trước khi công bố, dùng guard để nhả khóa, và chỉ hủy sau khi mọi luồng đã dừng truy cập.
7. **Rà soát vùng khóa:** tìm I/O, callback, chờ đợi, thao tác chậm và tham chiếu thoát khỏi vùng khóa.
8. **Kiểm thử đồng thời:** thử nhiều luồng, nhiều thứ tự thao tác, tải cao, đường lỗi, shutdown và khởi động lại.
9. **Quan sát khi chạy:** theo dõi thời gian chờ khóa, thời gian giữ khóa, deadlock, starvation và độ trễ.

Một số câu hỏi hữu ích khi review mã nguồn:

- Có luồng nào truy cập trường này mà không dùng cùng mutex không?
- Có đường gọi nào lấy khóa theo thứ tự khác không?
- Hàm đang giữ khóa có gọi callback hoặc chờ I/O không?
- Nếu có ngoại lệ hoặc trả về sớm, guard có nhả khóa không?
- Đối tượng có thể bị hủy khi worker vẫn đang dùng hoặc chờ khóa không?
- Có tham chiếu tới dữ liệu nội bộ được dùng sau khi nhả khóa không?
- Có thể chuyển quyền sở hữu hoặc dùng dữ liệu bất biến để bỏ bớt khóa không?

## 9. Ví dụ tổng hợp: cập nhật hai tài khoản

Xét dịch vụ xử lý chuyển tiền giữa các tài khoản. Mỗi tài khoản có số dư và mutex riêng. Một giao dịch phải kiểm tra số dư nguồn, trừ tiền nguồn và cộng tiền đích như một thao tác nhất quán.

Nếu chỉ khóa tài khoản nguồn, một luồng khác có thể đọc hoặc cập nhật tài khoản đích giữa lúc giao dịch đang thực hiện. Nếu các luồng lấy khóa theo hướng chuyển tiền, giao dịch A sang B và B sang A có thể deadlock. Nếu tài khoản bị hủy khi giao dịch vẫn đang chạy, mutex và số dư có thể bị truy cập sau khi vòng đời của chúng kết thúc.

Thiết kế an toàn cần phối hợp các nguyên tắc:

- Mỗi tài khoản sở hữu mutex bảo vệ số dư của chính nó.
- Giao dịch trên hai tài khoản lấy cả hai mutex theo thứ tự định danh ổn định.
- Hai số dư được kiểm tra và cập nhật trong cùng vùng khóa.
- Guard tự động nhả cả hai khóa khi hàm kết thúc hoặc có lỗi.
- Đối tượng tài khoản được giữ sống trong toàn bộ thời gian giao dịch.
- Việc đóng dịch vụ dừng nhận giao dịch mới, chờ các giao dịch đang chạy kết thúc rồi mới hủy tài khoản.

Khi các điều kiện trên được bảo đảm, hai giao dịch độc lập có thể chạy đồng thời nếu chúng dùng các cặp tài khoản khác nhau; các giao dịch có tài khoản chung sẽ được tuần tự hóa tại những khóa liên quan. Đây là sự đánh đổi có chủ đích giữa tính nhất quán và mức độ song song.

## 10. Những điểm cần ghi nhớ

Giảm chia sẻ trạng thái làm giảm số điểm tranh chấp và giúp hệ thống dễ suy luận hơn. Khi phải chia sẻ dữ liệu có thể thay đổi, khóa cần bảo vệ một bất biến rõ ràng và mọi luồng phải tuân thủ cùng giao thức truy cập. Nếu cần nhiều khóa, một thứ tự toàn cục nhất quán sẽ loại bỏ nguyên nhân chờ vòng tròn thường dẫn đến deadlock.

Vòng đời khóa gắn chặt với vòng đời dữ liệu và các luồng sử dụng dữ liệu đó. Hãy khởi tạo trước khi công bố, tự động nhả khóa theo phạm vi, không để tham chiếu vượt khỏi thời gian bảo vệ và chỉ giải phóng đối tượng sau khi mọi luồng đã ngừng truy cập. Kết hợp các nguyên tắc này giúp hệ thống đa luồng giữ được tính đúng đắn, khả năng mở rộng và khả năng dừng an toàn.

### Câu hỏi tự kiểm tra

1. Vì sao dữ liệu bất biến có thể được nhiều luồng đọc mà không cần mutex bảo vệ các lần đọc?
2. Chia nhỏ một khóa lớn thành nhiều khóa nhỏ cải thiện khả năng chạy đồng thời như thế nào, và tạo thêm rủi ro gì?
3. Hãy mô tả tình huống hai luồng lấy hai mutex theo thứ tự ngược nhau dẫn đến deadlock.
4. Vì sao thứ tự lấy khóa toàn cục có thể phá điều kiện chờ vòng tròn?
5. Một hàm trả về tham chiếu tới dữ liệu nội bộ sau khi nhả mutex có thể gây lỗi gì?
6. Vì sao phải chờ tất cả worker kết thúc trước khi hủy đối tượng chứa mutex?
7. RAII hoặc `try/finally` giúp xử lý những đường thoát nào của đoạn mã đang giữ khóa?
8. Phân biệt tranh chấp khóa với false sharing?
