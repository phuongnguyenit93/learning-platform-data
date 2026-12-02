# Khóa toàn cấu trúc, khóa từng vùng và đánh đổi mức tranh chấp

## Vì sao cấu trúc dữ liệu cần khóa?

Một cấu trúc dữ liệu thường duy trì nhiều bất biến cùng lúc. Danh sách liên kết phải bảo đảm mỗi liên kết trỏ tới nút hợp lệ; hàng đợi phải giữ đúng quan hệ giữa đầu và cuối; bảng băm phải đặt mỗi mục vào bucket phù hợp; cây tìm kiếm phải duy trì thứ tự khóa và liên kết giữa cha với con.

Khi nhiều luồng cùng đọc và cập nhật một cấu trúc, các thao tác có thể xen kẽ. Nếu một luồng đang thay đổi liên kết trong khi luồng khác đọc liên kết đó, luồng đọc có thể nhìn thấy trạng thái dở dang. Nếu hai luồng cùng đọc một giá trị rồi cùng ghi giá trị mới, một cập nhật có thể bị mất.

Ví dụ, bộ đếm số phần tử được cập nhật bằng thao tác đọc, cộng một rồi ghi lại. Nếu hai luồng cùng đọc giá trị `10`, cả hai đều tính ra `11` và cùng ghi `11`; kết quả cuối cùng là `11` dù đã có hai lần thêm phần tử. Đây là race condition.

Khóa (lock) cho phép một luồng đi vào vùng tới hạn tại một thời điểm. Luồng phải lấy khóa trước khi truy cập trạng thái được bảo vệ và nhả khóa sau khi hoàn tất thao tác. Cách tổ chức khóa quyết định mức độ song song mà cấu trúc dữ liệu có thể đạt được.

Hai lựa chọn cơ bản là:

- **Khóa toàn cấu trúc (coarse-grained locking):** một khóa bảo vệ toàn bộ cấu trúc dữ liệu.
- **Khóa từng vùng (fine-grained locking):** nhiều khóa bảo vệ các phần độc lập, chẳng hạn từng bucket, nút, đoạn mảng hoặc vùng của cây.

Khóa toàn cấu trúc thường dễ thiết kế và kiểm chứng. Khóa từng vùng có thể cho phép nhiều thao tác diễn ra đồng thời, nhưng làm tăng độ phức tạp trong việc giữ bất biến và phối hợp giữa các vùng.

## Khóa phải bảo vệ bất biến

Trước khi đặt khóa, hãy xác định trạng thái nào cần được bảo vệ và bất biến nào phải luôn đúng khi một thao tác hoàn tất. Phạm vi khóa phải bao trùm toàn bộ chuỗi đọc và ghi cần thiết để duy trì các bất biến đó.

Ví dụ, khi chèn một nút vào danh sách liên kết đơn, thao tác có thể cập nhật liên kết `prev.next` và `newNode.next`. Nếu chỉ khóa lúc ghi `prev.next` mà không bảo vệ việc xác định `prev` và `newNode.next`, một thao tác xóa hoặc chèn khác có thể làm thay đổi cấu trúc giữa các bước.

Tương tự, cập nhật bảng băm có thể ảnh hưởng đến bucket, số phần tử toàn bảng và trạng thái resize. Chỉ khóa bucket có thể đủ cho việc thay đổi chuỗi trong bucket, nhưng chưa chắc đủ để cập nhật một bộ đếm dùng chung hoặc thay thế toàn bộ mảng bucket.

Một thao tác được xem là nguyên tử ở mức cấu trúc khi các luồng khác quan sát được kết quả như thể thao tác đó xảy ra tại một thời điểm duy nhất giữa lúc gọi và lúc trả về. Tính chất này thường được gọi là **linearizability**. Dùng mutex không tự động bảo đảm linearizability: vùng tới hạn phải bao phủ đúng phần thay đổi trạng thái và điểm mà thao tác có hiệu lực.

## Khóa toàn cấu trúc

Với cách khóa toàn cấu trúc, cấu trúc dữ liệu có một mutex dùng chung. Mỗi thao tác công khai lấy khóa, thực hiện toàn bộ công việc cần thiết rồi nhả khóa.

Ví dụ với một stack:

~~~
push(value):
    lock(mutex)
    items.append(value)
    unlock(mutex)

pop():
    lock(mutex)
    if items is empty:
        unlock(mutex)
        return EMPTY

    value = items.remove_last()
    unlock(mutex)
    return value
~~~

Trong mã thực tế, nên dùng cơ chế tự nhả khóa như RAII hoặc `try/finally` để khóa luôn được giải phóng kể cả khi có lỗi hoặc ngoại lệ.

### Ưu điểm

- **Dễ bảo vệ bất biến:** mọi trạng thái nội bộ đều nằm dưới cùng một khóa, nên một thao tác có thể cập nhật nhiều trường mà không cần phối hợp nhiều mutex.
- **Dễ suy luận thứ tự:** hai thao tác thay đổi cấu trúc không thể chạy đồng thời bên trong vùng tới hạn.
- **Dễ hỗ trợ thao tác toàn cục:** resize bảng băm, duyệt nhất quán hoặc thay đổi nhiều nút có thể thực hiện trong một vùng tới hạn.
- **Ít chi phí quản lý khóa:** chỉ cần tạo, lưu và quản lý một khóa cho cấu trúc.

### Hạn chế

Khi một luồng giữ khóa, mọi luồng khác muốn truy cập cấu trúc đều phải chờ, kể cả khi chúng thao tác trên các phần hoàn toàn độc lập. Vì vậy, khóa toàn cấu trúc có thể trở thành điểm nghẽn.

Ví dụ, hai luồng cùng thêm phần tử vào hai bucket khác nhau của một bảng băm vẫn phải xếp hàng chờ cùng một mutex. CPU có nhiều lõi cũng không giúp hai thao tác này chạy song song trong vùng tới hạn.

Khóa toàn cấu trúc thường là lựa chọn hợp lý khi cấu trúc nhỏ, lưu lượng truy cập thấp, thao tác thường xuyên cần cập nhật nhiều phần cùng lúc, hoặc tính đúng đắn quan trọng hơn khả năng mở rộng song song.

## Khóa từng vùng

Khóa từng vùng chia cấu trúc thành các phần có thể được truy cập độc lập. Mỗi phần có khóa riêng; thao tác chỉ lấy khóa của vùng mà nó cần thay đổi.

Ví dụ, một bảng băm có nhiều bucket. Nếu hai khóa nằm trong hai bucket khác nhau, hai luồng có thể cập nhật đồng thời khi mỗi luồng chỉ giữ khóa của bucket tương ứng.

~~~
Bảng băm
+----------+----------+----------+----------+
| Bucket 0 | Bucket 1 | Bucket 2 | Bucket 3 |
| Lock 0   | Lock 1   | Lock 2   | Lock 3   |
+----------+----------+----------+----------+

Luồng A: khóa Bucket 0 ---- cập nhật ---- nhả khóa
Luồng B: khóa Bucket 2 ---- cập nhật ---- nhả khóa

Hai thao tác có thể diễn ra đồng thời.
~~~

Lợi ích chỉ xuất hiện khi các thao tác thực sự độc lập. Nếu nhiều luồng cùng truy cập một bucket nóng, chúng vẫn tranh chấp cùng khóa. Nếu một thao tác cần nhiều vùng, nó phải lấy nhiều khóa và tuân thủ thứ tự phối hợp nhất quán.

### Ưu điểm

- **Tăng khả năng song song:** thao tác trên các vùng khác nhau có thể chạy đồng thời.
- **Giảm thời gian chờ không cần thiết:** luồng cập nhật một bucket không phải chờ luồng đang cập nhật bucket khác.
- **Có thể mở rộng theo tải:** số vùng khóa có thể được chọn dựa trên số lõi, kích thước cấu trúc và phân bố truy cập.

### Hạn chế

- **Nhiều khóa hơn:** cần cấp phát, quản lý và bảo trì nhiều mutex.
- **Khó giữ bất biến xuyên vùng:** thao tác di chuyển phần tử hoặc thay đổi cấu trúc có thể cần khóa nhiều vùng.
- **Nguy cơ deadlock:** hai luồng có thể giữ các khóa khác nhau và chờ khóa của nhau.
- **Khó duyệt nhất quán:** một vòng lặp đi qua nhiều vùng có thể quan sát trạng thái ở các thời điểm khác nhau.
- **Chi phí điều phối:** lấy và nhả nhiều khóa có thể tốn hơn phần công việc được bảo vệ, nhất là khi mỗi thao tác rất nhỏ.

## So sánh hai mức khóa

| Tiêu chí | Khóa toàn cấu trúc | Khóa từng vùng |
|---|---|---|
| Số khóa | Thường một khóa | Nhiều khóa theo bucket, nút hoặc đoạn |
| Khả năng chạy song song | Các thao tác cần khóa bị tuần tự hóa | Có thể chạy đồng thời trên vùng độc lập |
| Thiết kế và kiểm chứng | Đơn giản hơn | Phức tạp hơn |
| Deadlock | Ít nguy cơ nếu chỉ dùng một khóa | Cần quy tắc thứ tự lấy khóa |
| Thao tác nhiều vùng | Dễ bảo vệ bằng một khóa | Phải phối hợp nhiều khóa |
| Điểm nghẽn | Một khóa dùng chung | Có thể tập trung ở vùng nóng |
| Phù hợp | Tải thấp, cấu trúc nhỏ, thao tác toàn cục | Tải cao, truy cập phân tán, vùng độc lập |

Không có mức khóa tốt nhất cho mọi cấu trúc. Khóa càng nhỏ không đồng nghĩa hiệu năng luôn càng cao. Mục tiêu là chọn phạm vi đủ lớn để bảo vệ bất biến, nhưng không rộng đến mức ngăn các thao tác độc lập chạy đồng thời.

## Ví dụ: khóa bảng băm theo bucket

Giả sử bảng băm có `C` bucket. Cách đơn giản nhất là một mutex bảo vệ toàn bộ mảng bucket. Mỗi thao tác tìm, thêm hoặc xóa đều lấy mutex này.

Với khóa từng vùng, có thể gán một mutex cho mỗi bucket:

~~~
get(key):
    i = hash(key) mod C
    lock(bucketLock[i])
    result = search(buckets[i], key)
    unlock(bucketLock[i])
    return result

put(key, value):
    i = hash(key) mod C
    lock(bucketLock[i])
    insert_or_update(buckets[i], key, value)
    unlock(bucketLock[i])
~~~

Nếu hai khóa ánh xạ tới hai bucket khác nhau, các thao tác có thể chạy đồng thời. Nếu chúng cùng ánh xạ tới một bucket, chúng phải chờ nhau để tránh làm hỏng chuỗi hoặc danh sách mục trong bucket.

### Khóa theo bucket và khóa phân dải

Một biến thể tiết kiệm bộ nhớ hơn là **lock striping** (khóa phân dải). Thay vì có một mutex cho mỗi bucket, ta có `L` khóa dùng chung cho các nhóm bucket:

`stripe(key) = hash(key) mod L`

Mọi bucket có cùng chỉ số stripe dùng chung một mutex. Cách này giảm số lượng khóa khi bảng có hàng triệu bucket, nhưng có thể tạo tranh chấp giữa hai bucket khác nhau nếu chúng rơi vào cùng stripe.

Ví dụ, bảng có `1024` bucket và `64` stripe. Mỗi stripe bảo vệ trung bình `16` bucket. Hai thao tác trên hai bucket khác nhau vẫn có thể phải chờ nhau nếu hai bucket thuộc cùng stripe.

Tăng `L` thường giảm xác suất va chạm khóa nhưng làm tăng bộ nhớ và chi phí quản lý. Nếu phân bố khóa lệch mạnh, một số stripe có thể nóng dù tổng số stripe lớn.

### Resize bảng băm

Resize là thao tác toàn cục: tạo mảng bucket mới và phân phối lại các mục. Trong lúc chuyển dữ liệu, thao tác thường ngày không thể tùy ý truy cập một nửa mảng cũ và một nửa mảng mới.

Một chiến lược đơn giản là:

1. Mọi thao tác thông thường lấy đúng một stripe lock trước khi truy cập bucket.
2. Resize lấy tất cả stripe lock theo thứ tự chỉ số tăng dần.
3. Khi đã giữ đủ khóa, tạo hoặc chuyển sang mảng bucket mới và phân phối lại các mục.
4. Cập nhật tham chiếu tới mảng mới.
5. Nhả các stripe lock theo thứ tự ngược lại.

Vì resize lấy toàn bộ khóa theo cùng một thứ tự, nó không tạo vòng chờ do thứ tự khóa khác nhau. Các thao tác thường ngày phải lấy stripe lock trước khi đọc tham chiếu tới mảng bucket để tránh truy cập cấu trúc trong lúc resize đang thay thế nó.

Đây là cách tiếp cận dễ hiểu nhưng có thể làm mọi thao tác dừng trong thời gian resize. Các triển khai có yêu cầu thông lượng cao hơn có thể dùng incremental rehashing, versioning hoặc cơ chế đồng bộ chuyên biệt; các kỹ thuật này cần quy tắc nhất quán và quản lý vòng đời bộ nhớ chặt chẽ hơn.

## Ví dụ: khóa từng nút trong danh sách liên kết

Danh sách liên kết có thể được chia nhỏ theo từng nút. Một kỹ thuật thường gặp là **lock coupling** (khóa nối tiếp hoặc hand-over-hand locking).

Khi duyệt từ nút hiện tại sang nút kế tiếp, luồng lấy khóa nút kế tiếp trước rồi mới nhả khóa nút hiện tại. Nhờ vậy, nút kế tiếp không bị xóa hoặc thay đổi liên kết trong khoảng trống giữa lúc đọc con trỏ và lúc bắt đầu bảo vệ nút đó.

Pseudocode tìm kiếm trong danh sách có nút sentinel:

~~~
search(target):
    lock(head)
    current = head.next

    if current is not null:
        lock(current)
    unlock(head)

    while current is not null:
        if current.key == target:
            unlock(current)
            return FOUND

        next = current.next
        if next is not null:
            lock(next)

        unlock(current)
        current = next

    return NOT_FOUND
~~~

Ví dụ này giả định mọi thao tác sửa/xóa tuân theo cùng giao thức khóa và nút được bảo vệ không bị giải phóng trước khi luồng đang giữ khóa kết thúc truy cập. Trong ngôn ngữ có quản lý bộ nhớ tự động, vòng đời đối tượng vẫn cần được thiết kế đúng; trong C/C++, khóa không tự giải quyết vấn đề thu hồi bộ nhớ khi một luồng khác còn giữ con trỏ.

### Khi chèn hoặc xóa

Để nối một nút mới giữa `prev` và `current`, thao tác cần bảo vệ cả hai nút liên quan và cập nhật các liên kết trong khi giữ đủ khóa. Khi xóa, phải ngăn luồng khác dựa vào liên kết cũ trong lúc thay đổi `prev.next`.

Lock coupling có thể giảm tranh chấp so với một khóa cho cả danh sách, nhưng các thao tác gần nhau vẫn có thể chờ nhau. Một thao tác duyệt dài cũng có thể giữ chuỗi khóa trong một khoảng thời gian đáng kể nếu không nhả khóa đúng cách.

## Những cấu trúc khác và phạm vi khóa

| Cấu trúc | Khóa toàn cấu trúc | Khóa từng vùng |
|---|---|---|
| Stack | Một mutex bảo vệ `top` và thao tác push/pop | Có thể chia theo shard, mỗi shard có stack riêng; cần phối hợp khi lấy phần tử từ nhiều shard |
| Queue | Một mutex bảo vệ `head`, `tail` và trạng thái rỗng/đầy | Có thể dùng khóa riêng cho đầu và cuối trong thiết kế phù hợp; cần xử lý cẩn thận trạng thái chuyển từ rỗng sang có phần tử |
| Mảng động | Một mutex bảo vệ dữ liệu, kích thước và thao tác resize | Khóa theo đoạn hoặc shard; resize vẫn cần phối hợp toàn cục |
| Cây tìm kiếm | Một mutex bảo vệ toàn bộ cây | Khóa theo nút hoặc nhánh; chèn/xóa và xoay cây cần khóa theo thứ tự |
| Heap | Một mutex bảo vệ mảng heap và vị trí phần tử | Chia thành nhiều heap cục bộ; lấy phần tử cực trị toàn cục cần phối hợp |
| Bảng băm | Một mutex bảo vệ toàn bảng | Khóa bucket hoặc stripe; resize cần đồng bộ nhiều vùng |

Không phải cấu trúc nào cũng dễ chia khóa như bảng băm. Ví dụ, thao tác xoay cây cân bằng có thể thay đổi quan hệ cha-con của nhiều nút; thao tác pop trên heap có thể đổi vị trí phần tử từ gốc tới lá. Nếu khóa từng nút mà không xác định rõ thứ tự và tập nút cần bảo vệ, cấu trúc có thể rơi vào trạng thái không hợp lệ.

Với queue, khóa riêng cho đầu và cuối có thể cho phép enqueue và dequeue chạy đồng thời trong một số thiết kế. Tuy nhiên, thao tác cuối cùng lấy phần tử khi queue chỉ còn một nút có thể chạm vào cả hai đầu. Bộ đếm kích thước và chuyển trạng thái rỗng/không rỗng cũng cần đồng bộ. Tách khóa chỉ có ích khi các bất biến chung được xử lý rõ ràng.

## Đánh đổi mức tranh chấp

**Tranh chấp khóa (lock contention)** xảy ra khi nhiều luồng cùng cần một khóa trong cùng thời gian. Luồng không lấy được khóa phải chờ, nhường CPU hoặc thử lại tùy cách triển khai.

Mức tranh chấp phụ thuộc vào nhiều yếu tố:

- **Số luồng đồng thời:** càng nhiều luồng cùng truy cập một vùng, xác suất phải chờ càng cao.
- **Độ dài vùng tới hạn:** giữ khóa càng lâu, các luồng khác càng phải chờ lâu.
- **Phân bố truy cập:** dữ liệu tập trung vào một bucket hoặc một nút có thể tạo điểm nóng.
- **Tỷ lệ đọc/ghi:** workload chủ yếu đọc có thể hưởng lợi từ read-write lock nếu chi phí quản lý không quá lớn.
- **Chi phí bên trong vùng khóa:** I/O, cấp phát bộ nhớ, gọi hàm bên ngoài hoặc chờ sự kiện khi đang giữ khóa có thể kéo dài thời gian chờ của mọi luồng.

Có thể hình dung thời gian một thao tác gồm:

`T_total = T_work + T_lock + T_wait`

Trong đó `T_work` là công việc hữu ích, `T_lock` là chi phí lấy/nhả khóa và `T_wait` là thời gian chờ khóa. Khi vùng tới hạn rất ngắn, chi phí khóa có thể chiếm tỷ lệ đáng kể. Khi một khóa bị tranh chấp mạnh, `T_wait` có thể lớn hơn nhiều so với `T_work`.

### Một khóa nóng giới hạn thông lượng

Giả sử mọi thao tác đều cần cùng một khóa và trung bình giữ khóa `t` giây. Ngay cả khi có nhiều lõi CPU, vùng được bảo vệ chỉ cho phép một thao tác chạy tại một thời điểm. Thông lượng tối đa lý tưởng của vùng này có giới hạn xấp xỉ `1/t` thao tác mỗi giây, chưa tính chi phí lấy khóa và các điểm nghẽn khác.

Nếu chia thành `L` vùng độc lập với tải phân bố đều, nhiều vùng có thể phục vụ thao tác đồng thời. Nhưng nếu phần lớn yêu cầu dồn vào một vùng, thông lượng vẫn bị giới hạn bởi khóa nóng đó. Vì vậy, số khóa không đủ để dự đoán hiệu năng; cần quan sát phân bố truy cập.

### Read-write lock

Read-write lock (khóa đọc-ghi) cho phép nhiều luồng đọc đồng thời, trong khi thao tác ghi cần quyền độc quyền. Cơ chế này hữu ích khi đọc nhiều và ghi ít, ví dụ tra cứu bảng cấu hình hoặc chỉ mục ít cập nhật.

Tuy nhiên, read-write lock có chi phí cao hơn mutex đơn giản trong một số môi trường. Nếu thao tác đọc rất ngắn hoặc tỷ lệ ghi cao, chi phí điều phối có thể lớn hơn lợi ích. Chính sách ưu tiên reader hoặc writer cũng có thể gây starvation cho phía còn lại. Hãy đo workload thực tế trước khi chọn.

## Deadlock và các lỗi đồng bộ thường gặp

### Deadlock do lấy khóa sai thứ tự

Giả sử luồng A lấy khóa `L1` rồi chờ `L2`, trong khi luồng B lấy `L2` rồi chờ `L1`. Mỗi luồng giữ một khóa và không thể tiếp tục:

~~~
Luồng A: lock(L1) ---- chờ L2
Luồng B: lock(L2) ---- chờ L1
             DEADLOCK
~~~

Một quy tắc đơn giản là áp dụng **thứ tự toàn phần** cho khóa: luôn lấy khóa có thứ tự nhỏ hơn trước. Ví dụ, nếu cần cả `L2` và `L5`, phải lấy `L2` rồi mới lấy `L5`. Mọi đường thực thi phải tuân thủ cùng quy tắc, kể cả resize và thao tác bảo trì.

### Giữ khóa quá lâu

Không nên giữ khóa trong lúc chờ I/O, chờ mạng, đợi người dùng hoặc gọi callback không kiểm soát được. Những công việc này có thể mất thời gian không dự đoán được và khiến các luồng khác bị chặn.

Hãy chuẩn bị dữ liệu cần thiết, giữ khóa trong đoạn ngắn để kiểm tra và cập nhật trạng thái, rồi nhả khóa trước khi thực hiện công việc chậm nếu bất biến cho phép.

### Nhả khóa không đúng đường đi

Nếu có nhánh trả về sớm hoặc ngoại lệ xảy ra trước khi nhả khóa, các luồng khác có thể bị chặn mãi. Dùng RAII, `defer`, `finally` hoặc cấu trúc tương đương của ngôn ngữ để tự động nhả khóa.

### Đọc dữ liệu ngoài phạm vi bảo vệ

Nếu một trường được ghi dưới mutex nhưng có luồng khác đọc mà không lấy khóa hoặc dùng cơ chế đồng bộ tương thích, chương trình vẫn có data race. Mọi đường đọc/ghi phải tuân theo cùng một giao thức bảo vệ, hoặc dùng kiểu dữ liệu nguyên tử với quy tắc bộ nhớ được thiết kế rõ ràng.

### Duyệt cấu trúc trong khi cấu trúc thay đổi

Một iterator có thể đọc liên kết hoặc con trỏ đã bị xóa. Có ba chính sách thường gặp:

- **Giữ khóa trong toàn bộ lần duyệt:** cho snapshot nhất quán nhưng ngăn cập nhật trong thời gian duyệt.
- **Dùng snapshot/copy:** duyệt bản sao, tốn bộ nhớ và chi phí sao chép nhưng giảm thời gian giữ khóa trên cấu trúc gốc.
- **Dùng iterator yếu nhất quán:** cho phép thấy một phần thay đổi theo thời gian; API phải mô tả rõ phần tử có thể bị bỏ qua hoặc xuất hiện theo quy tắc nào.

Không nên hứa hẹn một iterator nhất quán nếu thiết kế khóa không bảo đảm điều đó.

## Cách chọn mức khóa

Có thể bắt đầu bằng quy trình sau:

1. **Liệt kê bất biến:** xác định những trường và liên kết phải thay đổi cùng nhau.
2. **Xác định vùng truy cập độc lập:** xem hai thao tác có thể chạy đồng thời mà không đụng tới cùng bất biến hay không.
3. **Chọn phạm vi khóa đơn giản nhất đáp ứng yêu cầu:** dùng một khóa nếu thao tác thường xuyên liên quan nhiều vùng hoặc tải thấp.
4. **Đo tranh chấp:** ghi nhận thời gian chờ, thời gian giữ khóa, tỷ lệ va chạm và phân bố tải theo vùng.
5. **Chia nhỏ khóa tại điểm nghẽn đã đo được:** chọn bucket, nút hoặc đoạn dữ liệu phù hợp.
6. **Kiểm tra thao tác xuyên vùng:** quy định thứ tự lấy khóa, cách resize, duyệt và xử lý lỗi.
7. **Kiểm thử dưới tải đồng thời:** kiểm tra bất biến sau nhiều luồng thêm, xóa, tìm và duyệt xen kẽ.

Nếu chỉ có một số ít thao tác đồng thời, mutex toàn cấu trúc thường là điểm bắt đầu tốt. Nếu số luồng lớn và thao tác chủ yếu chạm vào các vùng độc lập, khóa từng vùng có thể cải thiện thông lượng. Nếu workload chủ yếu đọc, cân nhắc read-write lock hoặc snapshot sau khi đo chi phí.

## Kiểm tra tính đúng đắn

Kiểm thử đồng thời cần xác minh cả kết quả và bất biến, vì lỗi race có thể chỉ xuất hiện khi lịch thực thi thay đổi.

Với một bảng băm có khóa vùng, có thể chạy nhiều luồng chèn các khóa khác nhau rồi kiểm tra:

- Mỗi khóa được chèn thành công xuất hiện đúng một lần.
- Mọi khóa có thể được tìm thấy bằng hàm băm và bucket tương ứng.
- Số phần tử toàn bảng khớp với số khóa duy nhất.
- Sau resize, không có khóa nào bị mất hoặc xuất hiện sai bucket.
- Không có luồng bị treo do deadlock.

Với queue, nếu nhiều luồng thêm và lấy phần tử, hãy kiểm tra mỗi phần tử được thêm hợp lệ chỉ được lấy ra một lần và quan hệ thứ tự đáp ứng hợp đồng của queue. Với cây, kiểm tra thứ tự khóa, liên kết cha-con và chiều cao/cân bằng theo loại cây sau các thao tác đồng thời.

Các công cụ kiểm tra race, stress test và kiểm thử lặp với lịch thực thi khác nhau có thể giúp phát hiện lỗi. Tuy nhiên, chạy thử nhiều lần không chứng minh chương trình luôn đúng; cần thiết kế đồng bộ dựa trên bất biến và mô hình thao tác rõ ràng.

## Kết luận

Khóa toàn cấu trúc giảm độ phức tạp thiết kế bằng cách bảo vệ mọi trạng thái dưới một mutex, nhưng các thao tác độc lập vẫn phải chờ nhau. Khóa từng vùng mở rộng khả năng chạy song song bằng cách cho phép các luồng làm việc trên những phần khác nhau, đổi lại cần quản lý nhiều khóa và bảo vệ cẩn thận các thao tác xuyên vùng.

Khi chọn mức khóa cho mảng, danh sách liên kết, stack, queue, bảng băm hoặc cây, hãy bắt đầu từ bất biến của cấu trúc, xác định thao tác nào thật sự độc lập rồi đo mức tranh chấp. Phạm vi khóa phù hợp là phạm vi vừa đủ để giữ cấu trúc luôn hợp lệ và cho phép phần công việc độc lập chạy đồng thời.
