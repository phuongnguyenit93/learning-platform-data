# Ảnh chụp bất biến và sao chép khi ghi

Khi nhiều luồng hoặc tiến trình cùng đọc một cấu trúc dữ liệu, việc giữ một trạng thái ổn định trong suốt thời gian đọc giúp giảm tranh chấp và tránh kết quả nửa cũ nửa mới. **Ảnh chụp bất biến (immutable snapshot)** là một phiên bản trạng thái được giữ nguyên sau khi công bố. Người đọc có thể tiếp tục sử dụng ảnh chụp đó trong khi người ghi chuẩn bị phiên bản mới.

**Sao chép khi ghi (copy-on-write, COW)** là kỹ thuật trì hoãn việc sao chép cho tới khi có thao tác ghi. Nhiều phiên bản ban đầu cùng tham chiếu dữ liệu chung. Khi một bên muốn sửa một vùng đang được chia sẻ, nó tạo bản sao của vùng đó rồi sửa bản sao; các bên còn lại vẫn nhìn thấy dữ liệu cũ.

Hai ý tưởng thường được kết hợp: snapshot giữ một gốc hoặc tập trang bất biến, còn COW chỉ sao chép phần thực sự bị thay đổi. Nhờ đó, người đọc có thể truy vấn nhất quán mà không cần khóa dài trên toàn bộ cấu trúc, trong khi người ghi chỉ trả chi phí cho phần dữ liệu đã ghi. Tuy nhiên, COW không tự bảo đảm giao dịch nguyên tử, không loại bỏ chi phí bộ nhớ và cũng không giải quyết mọi xung đột giữa nhiều người ghi.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Snapshot và COW áp dụng những nguyên tắc đó vào môi trường truy cập đồng thời, nơi thời điểm công bố phiên bản và vòng đời dữ liệu quan trọng như bản thân thao tác đọc/ghi.

## 1. Ảnh chụp bất biến là gì?

Ảnh chụp là trạng thái của một cấu trúc dữ liệu tại một thời điểm logic. Nếu ảnh chụp được giữ bất biến, mọi truy vấn bắt đầu trên phiên bản đó sẽ tiếp tục thấy cùng một nội dung, kể cả khi một luồng khác tạo phiên bản mới.

Ví dụ, một bản đồ cấu hình ban đầu là:

~~~text
S0 = {
    host: "api-a",
    timeout: 10,
    retries: 2
}
~~~

Người đọc A lấy ảnh chụp S0. Trong lúc A đang đọc, người ghi tạo S1:

~~~text
S1 = {
    host: "api-b",
    timeout: 20,
    retries: 2
}
~~~

A tiếp tục thấy host = "api-a" và timeout = 10. Người đọc B bắt đầu sau khi S1 được công bố sẽ thấy host = "api-b" và timeout = 20. Không người đọc nào thấy trạng thái trung gian chỉ đổi host mà chưa đổi timeout.

### 1.1. Bất biến của snapshot

Một snapshot đúng cần giữ các điều kiện:

1. Sau khi công bố, dữ liệu mà snapshot tham chiếu không bị sửa tại chỗ.
2. Gốc hoặc mã phiên bản xác định đầy đủ trạng thái có thể đọc.
3. Mọi nút, trang hoặc block được chia sẻ phải còn sống trong suốt thời gian snapshot được sử dụng.
4. Một phiên bản mới chỉ được công bố sau khi dữ liệu và metadata liên quan đã sẵn sàng.
5. Người đọc không được trộn tham chiếu của hai phiên bản nếu ứng dụng yêu cầu một snapshot nhất quán.

Chỉ giữ một con trỏ gốc là đủ khi toàn bộ dữ liệu có thể đi tới từ gốc đều bất biến và các tham chiếu đó được quản lý vòng đời an toàn. Nếu một nút bất biến trỏ tới đối tượng mutable bị sửa từ nơi khác, snapshot có thể thay đổi gián tiếp.

### 1.2. Snapshot không nhất thiết là bản sao đầy đủ

Một snapshot có thể là bản sao đầy đủ của mọi byte, nhưng thường không cần như vậy. Nếu S0 và S1 chỉ khác một phần nhỏ, hai phiên bản có thể dùng chung các vùng không đổi. Một gốc phiên bản mới trỏ tới những nút mới và những nút cũ được chia sẻ là đủ để biểu diễn trạng thái mới.

Do đó, cần phân biệt:

- **Snapshot logic:** trạng thái mà người đọc nhìn thấy tại một thời điểm.
- **Bản sao vật lý:** số byte hoặc block thực sự được nhân đôi để tạo snapshot.

Một snapshot logic mới có thể chỉ cần tạo thêm một gốc và một vài nút; nó không bắt buộc phải sao chép toàn bộ dữ liệu.

## 2. Copy-on-write hoạt động như thế nào?

Giả sử hai phiên bản cùng tham chiếu một vùng dữ liệu A:

~~~text
Snapshot S0 ----+
               |
               v
             [A]
               ^
               |
Snapshot S1 ----+
~~~

Khi S1 muốn sửa A, hệ thống tạo A' rồi cập nhật tham chiếu của S1:

~~~text
Snapshot S0 ------> [A]

Snapshot S1 ------> [A']
~~~

S0 tiếp tục dùng A cũ. S1 dùng A' mới. Việc sao chép chỉ xảy ra khi có ghi vào vùng được chia sẻ.

### 2.1. Quy tắc COW

Một thao tác ghi theo COW thường có các bước:

1. Xác định vùng sắp sửa đổi.
2. Kiểm tra vùng đó có đang được chia sẻ hay không.
3. Nếu vùng có nhiều chủ sở hữu, sao chép vùng sang nơi mới.
4. Cập nhật tham chiếu của phiên bản ghi để trỏ tới bản sao.
5. Thực hiện thay đổi trên bản sao.
6. Công bố trạng thái mới sau khi các bất biến đã được khôi phục.

Nếu vùng chỉ có một chủ sở hữu và không có người đọc nào đang giữ tham chiếu, một triển khai có thể sửa trực tiếp. Nhưng việc kết luận vùng không còn được chia sẻ phải đồng bộ với thao tác lấy snapshot và quản lý tham chiếu; chỉ đọc một bộ đếm tham chiếu mà không có giao thức đồng bộ là chưa đủ.

### 2.2. Ví dụ giả mã với bộ đệm dùng chung

~~~text
set(vector, index, value):
    if vector.buffer.reference_count > 1:
        new_buffer = copy(vector.buffer)
        release(vector.buffer)
        vector.buffer = new_buffer

    vector.buffer[index] = value
~~~

Đây là ví dụ khái niệm cho một bộ đệm có thể được chia sẻ. Nếu bộ đệm có n phần tử, lần ghi đầu tiên khi đang chia sẻ có thể sao chép O(n) phần tử. Các lần ghi sau trên bản sao riêng có thể không cần sao chép thêm.

Để hỗ trợ snapshot bất biến, sau khi phiên bản mới được công bố, không được tiếp tục sửa bộ đệm mà người đọc cũ đang dùng. Một thiết kế thường an toàn hơn là xem dữ liệu đã công bố là bất biến; người ghi luôn tạo vùng mới hoặc bản sao cần thiết trước khi sửa.

## 3. COW có thể sao chép ở nhiều mức

Chi phí COW phụ thuộc **đơn vị sao chép**. Đơn vị càng lớn, metadata càng đơn giản nhưng một lần ghi nhỏ có thể tạo ra nhiều byte mới.

| Mức sao chép | Đơn vị thường gặp | Ví dụ | Hệ quả |
|---|---|---|---|
| Trường hoặc đối tượng | Một object hoặc node | Bản đồ persistent, cây dùng path copying | Sao chép đúng vùng logic bị đổi nếu cấu trúc hỗ trợ |
| Nhánh cấu trúc | Đường từ gốc tới nút | Persistent tree, vector trie | Tạo O(chiều cao) nút mới |
| Trang bộ nhớ | Một page của hệ điều hành | fork() và private mapping | Ghi một byte có thể làm sao chép cả trang |
| Block lưu trữ | Một block hoặc extent | Snapshot của filesystem hoặc volume | Ghi một vùng nhỏ có thể cấp phát block mới |
| Toàn bộ bộ đệm | Cả mảng hoặc buffer | Mảng dùng chung có refcount | Lần ghi đầu có thể sao chép O(n) |

Không có một kích thước trang hay block chung cho mọi nền tảng. Trang bộ nhớ thường có kích thước do hệ điều hành và kiến trúc quy định; block lưu trữ phụ thuộc filesystem, thiết bị và định dạng.

### 3.1. COW ở mức node trong cấu trúc dữ liệu

Với cây tìm kiếm, cập nhật một khóa chỉ ảnh hưởng đường đi từ gốc tới nút đích. Cấu trúc persistent có thể sao chép các nút trên đường đó và chia sẻ các cây con còn lại. Nếu cây cân bằng có n nút, số nút mới thường là O(log n) cho một cập nhật, chưa kể các nút tái cân bằng.

Đây là cách chia sẻ theo cấu trúc. Nó khác với sao chép toàn bộ một object lớn khi có bất kỳ thay đổi nào.

### 3.2. COW ở mức trang bộ nhớ

Khi một tiến trình tạo tiến trình con bằng cơ chế như fork() trên hệ thống POSIX, hệ điều hành có thể ban đầu cho hai tiến trình dùng chung các trang vật lý. Các trang ghi được đánh dấu để thao tác ghi gây page fault. Khi một tiến trình ghi vào trang đang chia sẻ, hệ điều hành cấp một trang riêng, sao chép nội dung và cho tiến trình đó ghi trên bản sao.

Điểm quan trọng: tiến trình có thể chỉ thay một byte nhưng hệ điều hành thường phải sao chép cả trang. COW giảm chi phí sao chép ngay tại thời điểm tạo tiến trình, nhưng lần ghi đầu vào mỗi trang có thể phát sinh fault và copy.

### 3.3. COW trong ánh xạ tệp

Với private file mapping trên các API kiểu POSIX, thao tác ghi thường tạo bản sao riêng của trang cho tiến trình và không ghi thay đổi đó vào tệp gốc. Shared mapping có ngữ nghĩa khác: thay đổi được chia sẻ qua các mapping phù hợp và có thể được ghi ngược về tệp theo chính sách hệ thống.

Không được xem private mapping và shared mapping là hai cách ghi tương đương. Cần chọn đúng chế độ theo mục tiêu: bản sao riêng để sửa tạm hay cập nhật dữ liệu tệp dùng chung.

## 4. Tạo và công bố snapshot nhất quán

Một mẫu phổ biến là giữ một tham chiếu current_root tới phiên bản hiện tại. Người đọc lấy gốc một lần ở đầu tác vụ; người ghi dựng gốc mới rồi công bố bằng thao tác nguyên tử hoặc dưới khóa ngắn.

~~~text
reader():
    snapshot = acquire_current_root()
    result = query(snapshot)
    release_snapshot(snapshot)
    return result

writer(operation):
    old_root = acquire_current_root()
    new_root = build_new_version(old_root, operation)
    publish_new_root(new_root)
    release_snapshot(old_root)
~~~

Pseudocode này mô tả thứ tự logic. Hàm acquire/release và publish phải được cài đặt bằng cơ chế đồng bộ và quản lý vòng đời phù hợp với ngôn ngữ, runtime và số người ghi.

### 4.1. Vì sao phải công bố sau cùng?

Giả sử người ghi thay đổi ba trường liên quan. Nếu cập nhật trực tiếp trạng thái đang được đọc, một người đọc có thể thấy trường thứ nhất đã mới nhưng hai trường còn lại vẫn cũ. Nếu người ghi tạo phiên bản mới riêng, cập nhật đủ ba trường, kiểm tra bất biến rồi mới công bố gốc mới, người đọc sẽ thấy toàn bộ phiên bản cũ hoặc toàn bộ phiên bản mới.

Điều kiện cần:

- Dữ liệu của phiên bản mới được dựng xong trước khi gốc mới trở nên nhìn thấy.
- Việc công bố gốc có cơ chế đồng bộ bộ nhớ phù hợp để người đọc nhìn thấy các ghi trước đó.
- Người đọc giữ snapshot đủ lâu; dữ liệu cũ không bị thu hồi trong khi còn được truy cập.

Trong mô hình bộ nhớ có acquire/release, người ghi có thể công bố con trỏ gốc bằng store-release và người đọc lấy bằng load-acquire. Đây là mô tả phổ biến, nhưng API thực tế có thể là atomic shared pointer, khóa đọc/ghi hoặc primitive riêng của ngôn ngữ.

### 4.2. Snapshot nhất quán và nhiều trường dữ liệu

Nếu người đọc gọi acquire_current_root() riêng cho từng trường, nó có thể lấy host từ S0 rồi timeout từ S1. Hãy lấy gốc đúng một lần và thực hiện tất cả truy vấn trên cùng gốc đó.

Một snapshot nhất quán ở mức cấu trúc cũng cần các thành phần liên quan được cập nhật cùng phiên bản. Nếu cấu trúc tham chiếu tới một bảng mutable bên ngoài, bảng đó có thể thay đổi trong khi snapshot đang được đọc. Khi cần tính nhất quán sâu, phải đưa dữ liệu phụ vào cùng phiên bản hoặc quản lý nó bằng version riêng có quy tắc đồng bộ.

## 5. Nhiều người đọc và một người ghi

Mô hình một người ghi, nhiều người đọc thường phù hợp với snapshot bất biến:

- Người đọc lấy gốc hiện tại và duyệt mà không khóa từng nút.
- Người ghi tạo các nút hoặc trang mới ở vùng riêng.
- Sau khi hoàn thành, người ghi công bố gốc mới.
- Người đọc đang dùng gốc cũ tiếp tục hoàn tất; người đọc mới dùng gốc mới.

Ví dụ, dịch vụ cấu hình có hàng nghìn truy vấn đọc mỗi giây nhưng chỉ thay đổi cấu hình vài lần mỗi phút. Giữ snapshot bất biến giúp đường đọc đơn giản và tránh khóa trên từng lần tra cứu.

### 5.1. Chi phí đồng bộ vẫn còn

Không khóa từng nút không có nghĩa hệ thống không cần đồng bộ. Vẫn cần:

- Đồng bộ lúc công bố gốc mới.
- Quản lý quyền sở hữu và vòng đời snapshot.
- Bảo vệ bộ đếm tham chiếu nếu dùng reference counting.
- Xử lý khi nhiều người ghi cùng lúc.
- Thu hồi an toàn các nút không còn được sử dụng.

Với workload đọc nhiều, chi phí đồng bộ ngắn lúc publish thường nhỏ hơn việc khóa toàn bộ cấu trúc cho mỗi truy vấn. Nhưng cần đo trên workload thực tế.

## 6. Nhiều người ghi: lost update và cách xử lý

Nếu hai người ghi cùng bắt đầu từ S0:

~~~text
Writer A: S0 -> thêm key A -> SA
Writer B: S0 -> thêm key B -> SB
~~~

Nếu B công bố SB sau A bằng cách ghi đè con trỏ hiện tại, thay đổi của A có thể biến mất. Đây là **lost update**: hai phiên bản đều được tạo hợp lệ từ cùng trạng thái cũ, nhưng việc công bố không kết hợp chúng.

### 6.1. Tuần tự hóa người ghi bằng mutex

Cách đơn giản là khóa phần cập nhật và publish:

~~~text
writer(operation):
    lock(writer_mutex)
    old_root = current_root
    new_root = persistent_apply(old_root, operation)
    current_root = new_root
    unlock(writer_mutex)
~~~

Người đọc vẫn có thể dùng snapshot bất biến; chỉ các người ghi phải xếp hàng. Cách này dễ reasoning và phù hợp khi số lần ghi thấp.

### 6.2. Compare-and-swap và thử lại

Một thiết kế khác là dựng phiên bản từ gốc đã đọc rồi dùng compare-and-swap (CAS) để thay gốc nếu nó vẫn là gốc cũ:

~~~text
repeat:
    old_root = atomic_load(current_root)
    new_root = persistent_apply(old_root, operation)
until compare_exchange(current_root, old_root, new_root)
~~~

Nếu CAS thất bại, người khác đã công bố phiên bản mới. Người ghi phải dựng lại thay đổi trên gốc mới hoặc chuyển sang cơ chế merge. Cách này tránh khóa dài nhưng có thể lặp lại công việc khi tranh chấp cao.

Không nên đặt tác dụng phụ không thể lặp lại bên trong persistent_apply, vì CAS thất bại có thể khiến hàm chạy lại. Hãy tách việc dựng dữ liệu thuần khỏi gửi thông điệp, ghi log bên ngoài hoặc thao tác thanh toán.

### 6.3. CAS không tự giải quyết xung đột ngữ nghĩa

CAS chỉ bảo đảm con trỏ gốc được thay nếu giá trị cũ còn đúng. Nó không quyết định cách kết hợp hai thay đổi. Nếu hai người ghi sửa cùng một khóa, ứng dụng cần từ chối một cập nhật, tuần tự hóa, kiểm tra version hoặc thực hiện merge theo quy tắc nghiệp vụ.

## 7. Snapshot và MVCC

**Multi-Version Concurrency Control (MVCC)** giữ nhiều phiên bản dữ liệu để giao dịch đọc có thể sử dụng một snapshot nhất quán trong khi giao dịch khác tạo phiên bản mới.

Một cách mô hình hóa đơn giản:

- Mỗi giao dịch đọc có một timestamp hoặc version bắt đầu.
- Mỗi bản ghi có thông tin phiên bản tạo ra và có thể có phiên bản kết thúc.
- Truy vấn chọn phiên bản phù hợp với snapshot của giao dịch.
- Giao dịch ghi tạo phiên bản mới và công bố khi commit.

Snapshot bất biến là một nền tảng hữu ích cho MVCC, nhưng MVCC có thể quản lý phiên bản theo từng bản ghi hoặc trang thay vì sao chép toàn bộ một cây. COW là một trong những cách có thể dùng để tránh sao chép dữ liệu chưa bị thay đổi.

### 7.1. Snapshot isolation

Trong snapshot isolation, một giao dịch đọc thường thấy dữ liệu như tại thời điểm bắt đầu. Điều này tránh việc một truy vấn nhìn thấy một phần thay đổi đã commit và một phần thay đổi chưa commit.

Tuy nhiên, snapshot isolation không đồng nghĩa với serializability. Hai giao dịch có thể đọc cùng một snapshot rồi ghi vào các bản ghi khác nhau, khiến một bất biến toàn cục bị vi phạm (write skew). Ví dụ, hai bác sĩ cùng đọc rằng có hai người đang trực, rồi mỗi người tự rút tên mình khỏi lịch trực; hai lần ghi ở hai bản ghi khác nhau có thể cùng commit và để lại không ai trực.

Nếu cần bảo vệ bất biến liên bản ghi, phải dùng khóa, kiểm tra xung đột rộng hơn, constraint ở tầng lưu trữ hoặc mức cô lập mạnh hơn. Việc giữ snapshot chỉ giải quyết tính nhất quán của góc nhìn đọc, không tự giải quyết mọi phụ thuộc nghiệp vụ.

### 7.2. Thu hồi phiên bản cũ trong MVCC

Một phiên bản cũ chỉ có thể bị thu hồi khi không còn giao dịch nào cần đọc nó. Hệ thống thường theo dõi giao dịch đang hoạt động hoặc snapshot lâu đời nhất. Giao dịch đọc kéo dài có thể giữ nhiều phiên bản cũ sống lâu, làm tăng dung lượng lưu trữ và chi phí vacuum/cleanup.

## 8. Chi phí bộ nhớ và ghi

COW tiết kiệm khi chỉ một phần nhỏ dữ liệu thay đổi. Nó có thể tốn kém nếu phần lớn dữ liệu bị ghi hoặc đơn vị sao chép quá lớn.

Gọi:

- N là tổng kích thước dữ liệu.
- G là kích thước đơn vị COW.
- k là số đơn vị khác nhau bị ghi kể từ snapshot.

Trong mô hình đơn giản, lượng dữ liệu mới do COW có thể gần:

~~~text
copied_bytes ≈ min(N, k × G)
~~~

Đây là ước lượng bỏ qua metadata, căn chỉnh, bản sao trùng giữa nhiều phiên bản và việc một đơn vị có thể được sao chép nhiều lần theo vòng đời. Nó cho thấy một ghi nhỏ vẫn có thể tạo chi phí lớn nếu G lớn.

### 8.1. So sánh với sao chép toàn bộ

| Chiến lược | Chi phí lúc tạo snapshot | Chi phí khi ghi | Bộ nhớ khi ít dữ liệu thay đổi |
|---|---:|---:|---:|
| Sao chép đầy đủ | O(N) | Sửa bản sao riêng | Cao ngay từ đầu |
| COW theo block/trang | Thường thấp lúc đầu | Sao chép block/trang bị ghi | Thường thấp |
| Path copying trên cây | Tạo gốc và metadata nhỏ | Sao chép đường bị thay đổi | Tỷ lệ với số nút trên đường |
| Cập nhật mutable có khóa | Thấp | Sửa tại chỗ và đồng bộ | Thấp, nhưng đọc có thể phải chờ |

Nếu gần như mọi trang đều bị ghi sau snapshot, COW có thể cuối cùng sao chép gần toàn bộ dữ liệu và còn trả thêm chi phí fault, metadata hoặc cấp phát. Khi đó, tạo bản sao đầy đủ một lần có thể dễ dự đoán hơn.

### 8.2. Write amplification

Write amplification là lượng dữ liệu thực sự được sao chép hoặc ghi lớn hơn lượng byte ứng dụng yêu cầu thay đổi. Ví dụ, ứng dụng sửa 8 byte nhưng COW theo trang 4 KiB có thể phải sao chép ít nhất một trang 4 KiB. Nếu filesystem COW theo block lớn hơn, lượng ghi vật lý có thể tiếp tục tăng.

Các nguồn khuếch đại khác:

- Một cập nhật cây tạo bản sao cho mọi nút trên đường từ gốc.
- Metadata tham chiếu và chỉ mục phải được cập nhật.
- Ghi lại block đã nén có thể yêu cầu giải nén và nén lại cả block.
- Nhiều snapshot cùng tồn tại khiến một vùng bị sao chép riêng cho các nhánh khác nhau.

### 8.3. Độ trễ lần ghi đầu

Lần ghi đầu tiên vào vùng chia sẻ có thể chậm do cấp phát, copy, page fault hoặc cập nhật metadata. Các lần ghi sau trên vùng riêng có thể nhanh hơn. Benchmark chỉ đo trung bình có thể che mất độ trễ đuôi; nên đo p50, p95 và p99, đồng thời tách first-write khỏi steady-state.

## 9. COW ở mức trang: ví dụ với fork

Giả sử tiến trình cha có ba trang:

~~~text
Parent:
P0  P1  P2
~~~

Sau khi fork, hệ điều hành có thể cho tiến trình cha và con cùng tham chiếu các trang vật lý, đánh dấu các trang có thể ghi theo cơ chế COW:

~~~text
Parent ----+----> P0
           +----> P1
           +----> P2

Child -----+----> P0
           +----> P1
           +----> P2
~~~

Nếu child ghi vào P1, hệ điều hành tạo P1':

~~~text
Parent ---------> P0, P1, P2

Child ----------> P0, P1', P2
~~~

P0 và P2 tiếp tục được chia sẻ. Parent vẫn thấy P1 cũ; child thấy P1'. Nếu parent ghi vào P2 sau đó, P2 cũng có thể được tách thành hai trang.

### 9.1. COW không phải snapshot giao dịch của toàn bộ ứng dụng

Fork tạo một góc nhìn bộ nhớ theo quy tắc của hệ điều hành tại thời điểm fork, nhưng không tự bảo đảm mọi cấu trúc nghiệp vụ ở trạng thái giao dịch nhất quán. Nếu các luồng khác đang cập nhật nhiều trường liên quan trong lúc fork, ảnh chụp bộ nhớ có thể phản ánh một trạng thái trung gian ở mức ứng dụng.

Nếu cần snapshot nhất quán, ứng dụng phải dừng hoặc đồng bộ các luồng ghi, dùng khóa phù hợp hoặc tạo snapshot từ một gốc phiên bản bất biến đã được công bố. COW của hệ điều hành giải quyết việc chia sẻ trang và sao chép khi ghi; nó không thay thế giao thức đồng bộ ứng dụng.

## 10. COW trong cấu trúc dữ liệu: ví dụ cây persistent

Giả sử cây cân bằng có gốc R và cần thay khóa 42. Đường tìm kiếm đi qua R, A, C rồi tới nút đích. Một phiên bản mới có thể tạo R', A', C' và nút thay đổi; các cây con không nằm trên đường đi vẫn dùng chung.

~~~text
S0: R
    |
    A
    |
    C
    |
  target

S1: R'       // nút mới
    |
    A'       // nút mới
    |
    C'       // nút mới
    |
  target'    // nút mới

Các cây con không đổi được S0 và S1 dùng chung.
~~~

Nếu chiều cao cây là h, một cập nhật path copying tạo O(h) nút mới. Với cây cân bằng, h = O(log n). Snapshot mới chỉ cần lưu gốc R'; snapshot cũ giữ R.

Khác biệt với COW theo trang là đơn vị sao chép được chọn theo cấu trúc logic. Cây có thể sao chép một số nút nhỏ dù chúng nằm trên cùng trang vật lý; COW trang có thể sao chép cả trang dù chỉ một nút nhỏ bị thay đổi.

## 11. Giá trị lồng bên trong và aliasing

Một lỗi thường gặp là chỉ làm bất biến lớp ngoài. Ví dụ:

~~~text
S0 = ImmutableMap({
    "user": mutable_user_object
})

S1 = S0
~~~

S0 và S1 cùng trỏ tới một đối tượng user mutable. Nếu một nơi sửa user.name, cả hai snapshot đều quan sát tên mới. Bản đồ ngoài không đổi, nhưng nội dung mà người đọc nhìn thấy đã thay đổi.

Các cách xử lý:

- Dùng giá trị bất biến sâu cho các đối tượng lồng.
- Sao chép đối tượng lồng khi tạo phiên bản mới.
- Quản lý đối tượng lồng bằng version riêng và tham chiếu tới đúng version.
- Chỉ cho phép thay đổi qua API tạo phiên bản mới, không để lộ tham chiếu mutable.

Không phải lúc nào cũng cần sao chép sâu toàn bộ đồ thị đối tượng. Nếu một đối tượng lồng thực sự bất biến, nó có thể được chia sẻ an toàn. Nếu mutable nhưng không thuộc snapshot logic, có thể tách nó ra khỏi trạng thái snapshot và xác định rõ tính nhất quán riêng.

## 12. Vòng đời snapshot và thu hồi bộ nhớ

Snapshot cũ có thể còn được người đọc sử dụng sau khi phiên bản mới đã được công bố. Vì vậy, không thể giải phóng nút cũ ngay lúc publish.

Các kỹ thuật quản lý phổ biến:

- **Reference counting:** mỗi phiên bản hoặc nút theo dõi số tham chiếu; khi bộ đếm về 0, dữ liệu có thể được thu hồi. Phải xử lý an toàn khi nhiều luồng tăng/giảm bộ đếm đồng thời.
- **Garbage collection:** bộ thu gom lần theo các gốc còn sống và thu hồi nút không thể truy cập.
- **Epoch-based reclamation:** người đọc đăng ký epoch; nút chỉ được thu hồi khi mọi người đọc có thể đang giữ nó đã rời epoch cũ.
- **Hazard pointers:** người đọc công bố các con trỏ đang sử dụng để người ghi biết nút nào chưa thể thu hồi.
- **RCU (Read-Copy-Update):** người ghi tạo bản sao và công bố con trỏ mới; việc thu hồi dữ liệu cũ chờ qua một grace period để bảo đảm người đọc cũ đã hoàn tất.

### 12.1. Rủi ro khi tăng reference count sau khi đọc con trỏ

Một mẫu không an toàn là:

1. Người đọc tải con trỏ tới snapshot S0.
2. Người ghi công bố S1 và giảm tham chiếu S0 về 0, giải phóng S0.
3. Người đọc mới tăng reference count trên con trỏ cũ đã bị giải phóng.

Chỉ dùng atomic reference count không tự loại bỏ race này. Việc lấy tham chiếu phải được bảo vệ bằng khóa, atomic shared ownership có quy tắc an toàn, hazard pointer, epoch hoặc cơ chế tương đương.

### 12.2. Snapshot lâu đời giữ lại nhiều dữ liệu

Một truy vấn đọc kéo dài có thể giữ snapshot cũ trong khi hệ thống tiếp tục ghi nhiều phiên bản mới. Các nút hoặc trang chỉ được phiên bản cũ sử dụng chưa thể thu hồi. Nếu có nhiều snapshot lâu đời, bộ nhớ tăng dù ứng dụng chỉ đọc.

Hệ thống cần theo dõi tuổi snapshot, số phiên bản còn sống, lượng dữ liệu được giữ lại và chính sách giới hạn giao dịch đọc quá lâu.

## 13. Snapshot, COW và khóa: so sánh

| Tiêu chí | Snapshot bất biến + COW | Khóa đọc/ghi | Sao chép toàn bộ |
|---|---|---|---|
| Đường đọc | Có thể không khóa từng nút sau khi lấy snapshot | Có thể phải lấy read lock | Đọc bản sao riêng |
| Đường ghi | Tạo bản sao vùng thay đổi rồi publish | Sửa tại chỗ dưới write lock | Sửa bản sao riêng |
| Độ trễ đọc | Thường ổn định nếu snapshot đã lấy | Có thể chờ người ghi | Ổn định |
| Bộ nhớ | Tăng theo vùng bị sao chép và snapshot còn sống | Thường thấp | Cao, tỷ lệ với kích thước mỗi bản |
| Tranh chấp ghi | Cần tuần tự hóa, CAS hoặc merge | Người ghi xếp hàng theo khóa | Có thể tạo bản riêng rồi giải quyết commit |
| Độ phức tạp triển khai | Cao hơn do ownership và reclamation | Thường dễ hiểu hơn | Đơn giản nhưng tốn bộ nhớ |
| Phù hợp | Đọc nhiều, ghi ít hoặc thay đổi cục bộ | Ghi nhiều, cấu trúc mutable và critical section ngắn | Dữ liệu nhỏ hoặc snapshot ít |

Không có lựa chọn tối ưu cho mọi workload. Khóa đọc/ghi có thể tốt hơn khi cấu trúc nhỏ và cập nhật thường xuyên. Snapshot + COW có lợi khi đọc nhiều, người đọc cần trạng thái ổn định và phần dữ liệu thay đổi nhỏ. Sao chép toàn bộ có thể phù hợp khi dữ liệu nhỏ, đơn giản và số snapshot ít.

## 14. Các lỗi thường gặp

### Sửa dữ liệu đang được snapshot tham chiếu

Nếu một người ghi sửa nút hoặc trang dùng chung trước khi tách bản sao, người đọc có thể thấy dữ liệu thay đổi giữa chừng. Hãy kiểm tra quyền sở hữu và tách vùng trước khi ghi.

### Công bố gốc trước khi hoàn tất cập nhật

Người đọc có thể thấy cấu trúc chưa hoàn chỉnh hoặc metadata không khớp. Hãy dựng phiên bản mới ở vùng riêng, kiểm tra bất biến rồi mới publish.

### Nghĩ rằng COW miễn phí lúc tạo snapshot

Snapshot có thể rẻ lúc đầu, nhưng chi phí được chuyển sang lần ghi đầu tiên trên mỗi vùng chia sẻ. Nếu nhiều trang bị ghi, chi phí copy và page fault có thể lớn.

### Chọn đơn vị COW quá lớn

Sửa một trường nhỏ nhưng phải sao chép cả mảng hoặc block lớn gây write amplification. Hãy chọn granularity phù hợp với mẫu cập nhật và truy vấn.

### Dùng reference count mà không đồng bộ việc lấy tham chiếu

Người đọc có thể tăng bộ đếm sau khi nút đã được thu hồi. Phải bảo vệ thao tác lấy tham chiếu và reclamation bằng một giao thức hoàn chỉnh.

### Cho rằng CAS giải quyết mọi xung đột

CAS chỉ kiểm soát việc thay gốc. Nó không hợp nhất hai cập nhật cùng dựa trên phiên bản cũ và không bảo vệ bất biến nghiệp vụ nhiều bản ghi.

### Nhầm snapshot isolation với serializability

Một giao dịch có thể đọc snapshot nhất quán nhưng vẫn tham gia write skew. Nếu bất biến trải qua nhiều bản ghi, cần constraint hoặc cơ chế kiểm soát xung đột mạnh hơn.

### Quên dữ liệu mutable lồng bên trong

Nút hoặc container bất biến vẫn có thể trỏ tới đối tượng mutable. Phải xác định độ sâu của snapshot và quản lý aliasing.

### Thu hồi dữ liệu cũ quá sớm hoặc quá muộn

Thu hồi sớm gây use-after-free; thu hồi muộn gây giữ bộ nhớ không cần thiết. Chọn reference counting, GC, epoch, hazard pointer hoặc RCU theo mô hình truy cập.

## 15. Quy trình thiết kế snapshot và COW

1. **Xác định trạng thái cần snapshot:** những trường, nút, trang hoặc block nào thuộc cùng một phiên bản logic?
2. **Chọn granularity:** object, node, page, block hay toàn buffer; cân bằng metadata và write amplification.
3. **Định nghĩa bất biến:** dữ liệu nào bất biến sau publish, dữ liệu lồng nào được phép mutable?
4. **Chọn cách tạo phiên bản:** sao chép đầy đủ, path copying, COW theo refcount hoặc COW do hệ điều hành.
5. **Thiết kế lấy snapshot:** người đọc lấy gốc một lần và giữ ownership trong suốt truy vấn.
6. **Thiết kế publish:** tạo xong phiên bản mới rồi công bố bằng khóa hoặc atomic operation phù hợp.
7. **Xử lý nhiều người ghi:** mutex, CAS/retry, version check hoặc merge theo ngữ nghĩa.
8. **Quản lý vòng đời:** bảo vệ snapshot đang đọc và thu hồi nút/trang sau khi không còn người dùng.
9. **Đo chi phí:** số byte copy, số page fault, thời gian first-write, số snapshot sống, độ trễ đọc và ghi.
10. **Kiểm tra tính nhất quán:** xác minh người đọc chỉ thấy phiên bản hoàn chỉnh và mọi bất biến vẫn đúng sau publish.

## 16. Ghi nhớ

Ảnh chụp bất biến giữ một trạng thái ổn định để người đọc tiếp tục truy vấn trong khi người ghi tạo phiên bản mới. Copy-on-write trì hoãn sao chép tới lần ghi đầu vào một vùng đang được chia sẻ. COW có thể hoạt động ở mức object, node, nhánh cây, trang bộ nhớ, block lưu trữ hoặc toàn bộ buffer; granularity quyết định chi phí và write amplification.

Để triển khai an toàn, hãy tạo xong phiên bản mới trước khi publish, bảo đảm người đọc lấy một gốc nhất quán, xử lý nhiều người ghi bằng khóa hoặc CAS có retry, và chỉ thu hồi dữ liệu cũ khi không còn người đọc. Snapshot isolation không tự bảo đảm serializability; COW cũng không tự giải quyết xung đột nghiệp vụ. Lựa chọn phù hợp phụ thuộc tỷ lệ đọc/ghi, kích thước vùng thay đổi, số snapshot đồng thời và chi phí bộ nhớ mà ứng dụng có thể chấp nhận.
