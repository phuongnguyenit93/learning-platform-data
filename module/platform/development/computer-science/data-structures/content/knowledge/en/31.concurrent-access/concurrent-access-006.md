# Bộ duyệt nhất quán yếu, bộ duyệt ảnh chụp và phát hiện sửa đổi

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn cấu trúc dữ liệu dựa trên bất biến, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Ở chương **Truy cập đồng thời**, một vấn đề quan trọng xuất hiện khi nhiều luồng cùng đọc và cập nhật một cấu trúc: một bộ duyệt đang đi qua tập phần tử có thể quan sát dữ liệu thay đổi giữa chừng.

Ba cách xử lý thường gặp là **bộ duyệt nhất quán yếu (weakly consistent iterator)**, **bộ duyệt ảnh chụp (snapshot iterator)** và **phát hiện sửa đổi kiểu fail-fast**. Chúng đưa ra những bảo đảm khác nhau về phần tử được nhìn thấy, độ ổn định của lượt duyệt và chi phí cập nhật. Hiểu đúng các bảo đảm này giúp tránh lỗi khi duyệt danh sách, hàng đợi, bảng băm hoặc cây được chia sẻ giữa nhiều luồng.

## 1. Vấn đề: cấu trúc thay đổi trong khi đang duyệt

Một iterator thường giữ trạng thái vị trí hiện tại và cung cấp các thao tác như:

- `hasNext()`: còn phần tử tiếp theo hay không.
- `next()`: lấy phần tử kế tiếp và chuyển vị trí duyệt.
- `remove()`: xóa phần tử vừa trả về, nếu iterator hỗ trợ thao tác này.

Với cấu trúc chỉ được một luồng sử dụng, thứ tự phần tử và trạng thái iterator thường khá rõ ràng. Nhưng nếu một luồng đang duyệt trong khi luồng khác chèn, xóa hoặc thay thế phần tử, nhiều câu hỏi xuất hiện:

- Phần tử mới được thêm trước vị trí hiện tại có được nhìn thấy không?
- Phần tử bị xóa trước khi iterator đến lượt có còn được trả về không?
- Nếu một nút bị tách hoặc gộp trong cây, iterator tiếp tục theo liên kết cũ hay cấu trúc mới?
- Kết quả của một lượt duyệt có đại diện cho trạng thái tại một thời điểm xác định không?
- Cấu trúc có phát hiện việc sửa đổi và báo lỗi hay không?

Không có một câu trả lời chung cho mọi collection. Hợp đồng iterator phải được xác định bởi cấu trúc dữ liệu và thư viện cụ thể.

Ví dụ, một luồng duyệt danh sách liên kết có thể đang giữ tham chiếu đến nút A. Luồng khác xóa A rồi nối lại các liên kết. Nếu iterator không được thiết kế cho cập nhật đồng thời, nó có thể bỏ sót nút, nhìn thấy phần tử mới ngoài dự kiến hoặc gặp trạng thái liên kết không còn hợp lệ. Với cây tìm kiếm, việc quay con trỏ hoặc tách nút cũng có thể làm đường duyệt thay đổi giữa hai lần gọi `next()`.

## 2. Ba chính sách cần phân biệt

### Bộ duyệt nhất quán yếu

Bộ duyệt nhất quán yếu cho phép collection tiếp tục được cập nhật trong lúc duyệt. Iterator thường không ném `ConcurrentModificationException` chỉ vì có cập nhật đồng thời, và có thể phản ánh một phần thay đổi xảy ra sau khi iterator được tạo.

Điểm quan trọng là **không có ảnh chụp cố định**. Một lượt duyệt có thể thấy một số phần tử đã được thêm, không thấy một số phần tử khác, hoặc quan sát giá trị tại những thời điểm khác nhau. Chính xác điều gì được nhìn thấy phụ thuộc vào hợp đồng của collection.

Ví dụ tiêu biểu trong Java là iterator của `ConcurrentHashMap`. Tài liệu của lớp này mô tả iterator là weakly consistent: nó không ném `ConcurrentModificationException` và có thể phản ánh trạng thái tại một thời điểm nào đó kể từ khi iterator được tạo. Iterator được thiết kế để một luồng sử dụng trong một lượt duyệt; bản thân điều đó không biến một lượt duyệt thành ảnh chụp nguyên tử.

### Bộ duyệt ảnh chụp

Bộ duyệt ảnh chụp đọc từ một phiên bản ổn định của dữ liệu được xác định tại thời điểm tạo iterator hoặc tại thời điểm tạo snapshot. Những cập nhật về sau không làm thay đổi tập phần tử mà iterator đang duyệt.

Ví dụ tiêu biểu là `CopyOnWriteArrayList`. Khi tạo iterator, collection cung cấp cho iterator tham chiếu đến mảng nền tại thời điểm đó. Mỗi lần ghi tạo một mảng mới rồi công bố mảng mới; iterator cũ vẫn đọc mảng cũ. Vì vậy, lượt duyệt có nội dung ổn định, dù collection hiện tại đã thay đổi.

Snapshot cũng có thể được tạo bằng cách sao chép collection dưới một khóa đồng bộ, hoặc bằng cấu trúc dữ liệu bất biến có chia sẻ cấu trúc (persistent data structure). Với cây bất biến, một luồng giữ tham chiếu đến gốc phiên bản cũ; luồng ghi tạo một đường dẫn nút mới và công bố gốc mới, còn iterator tiếp tục duyệt phiên bản cũ.

### Phát hiện sửa đổi kiểu fail-fast

Iterator fail-fast kiểm tra xem collection có bị sửa đổi cấu trúc ngoài iterator trong lúc duyệt hay không. Nếu phát hiện dấu hiệu sửa đổi, iterator có thể ném `ConcurrentModificationException` thay vì tiếp tục với trạng thái không còn phù hợp.

Ví dụ, iterator của `ArrayList` trong Java thường ghi nhận bộ đếm sửa đổi cấu trúc khi được tạo. Trước một số thao tác như `next()`, iterator so sánh bộ đếm hiện tại của collection với giá trị đã ghi nhận. Nếu khác nhau, iterator ném ngoại lệ.

Fail-fast là cơ chế **phát hiện lỗi sử dụng**, không phải cơ chế đồng bộ hóa và cũng không phải một dạng snapshot. Nó không làm collection trở nên an toàn khi nhiều luồng cùng ghi.

## 3. Bảng so sánh hợp đồng quan sát

| Thuộc tính | Nhất quán yếu | Ảnh chụp | Fail-fast |
|---|---|---|---|
| Có thể duyệt khi collection được cập nhật | Có, theo hợp đồng collection | Có; iterator giữ phiên bản đã chụp | Có thể phát hiện và dừng |
| Nhìn thấy cập nhật sau khi tạo iterator | Có thể thấy một phần | Không thấy trong snapshot hiện tại | Thường báo lỗi nếu phát hiện sửa đổi cấu trúc |
| Trạng thái ổn định trong một lượt duyệt | Không nhất thiết | Có đối với nội dung snapshot | Không bảo đảm |
| Ném lỗi chỉ vì sửa đổi đồng thời | Thường không | Thường không | Có thể ném `ConcurrentModificationException` |
| Chi phí chính | Thiết kế cập nhật/đọc đồng thời | Sao chép hoặc giữ phiên bản cũ | Bộ đếm và kiểm tra sửa đổi |
| Ví dụ Java | `ConcurrentHashMap` | `CopyOnWriteArrayList` | `ArrayList` |

Bảng này mô tả các chính sách điển hình. Không nên suy rộng bảo đảm của một lớp Java sang mọi collection cùng nhóm hoặc mọi thư viện khác.

## 4. Fail-fast trong ArrayList hoạt động ra sao?

Một cách triển khai thường gặp dùng hai bộ đếm:

- `modCount` thuộc collection, tăng khi có thay đổi cấu trúc.
- `expectedModCount` thuộc iterator, lưu giá trị `modCount` tại thời điểm iterator được tạo hoặc sau một thao tác xóa hợp lệ do chính iterator thực hiện.

Minh họa đơn giản:

~~~java
class SimpleIterator<E> {
    private final List<E> list;
    private int cursor = 0;
    private int expectedModCount;

    SimpleIterator(List<E> list, int modCount) {
        this.list = list;
        this.expectedModCount = modCount;
    }

    E next(int currentModCount) {
        if (currentModCount != expectedModCount) {
            throw new ConcurrentModificationException();
        }

        if (cursor >= list.size()) {
            throw new NoSuchElementException();
        }

        return list.get(cursor++);
    }
}
~~~

Đây là mã minh họa ý tưởng, không phải mã nguồn thực tế của `ArrayList`. Cài đặt thật còn phải xử lý giới hạn chỉ số, thao tác xóa, trạng thái iterator và các chi tiết nội bộ khác.

Ví dụ sử dụng dễ gặp lỗi:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

Vòng lặp dùng iterator ẩn bên dưới. Khi gọi `names.remove(name)`, collection bị sửa đổi cấu trúc bên ngoài iterator. Lần kiểm tra tiếp theo có thể phát hiện `modCount` thay đổi và ném `ConcurrentModificationException`.

Nếu cần xóa phần tử trong lúc duyệt, hãy dùng thao tác xóa được iterator hỗ trợ:

~~~java
names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}
~~~

`iterator.remove()` cập nhật trạng thái iterator và bộ đếm kỳ vọng theo hợp đồng của nó. Không phải iterator nào cũng hỗ trợ `remove()`; nếu không hỗ trợ, thao tác có thể ném `UnsupportedOperationException`.

### Sửa đổi cấu trúc và sửa giá trị

Với `ArrayList`, thay đổi kích thước như thêm hoặc xóa phần tử là sửa đổi cấu trúc. Ghi đè giá trị tại một chỉ số bằng `set()` không làm thay đổi kích thước hay cấu trúc danh sách theo định nghĩa fail-fast của lớp này.

Sự phân biệt này phụ thuộc vào loại collection. Với cây, thay đổi liên kết cha–con, tách hoặc gộp nút thường là thay đổi cấu trúc. Với bảng băm, chèn hoặc xóa có thể làm thay đổi bucket, chuỗi va chạm hoặc bảng nền. Một cập nhật giá trị có thể không được xem là structural modification trong một cài đặt, nhưng iterator vẫn có thể quan sát giá trị mới tùy hợp đồng.

### Vì sao fail-fast chỉ là best-effort?

Trong Java Collections Framework, fail-fast được mô tả là cơ chế phát hiện lỗi theo nỗ lực tốt nhất. Nếu nhiều luồng cùng sửa một collection không được đồng bộ đúng cách, không thể dựa vào `ConcurrentModificationException` để bảo đảm phát hiện mọi cuộc đua.

Bộ đếm sửa đổi không thay thế khóa, phép toán nguyên tử hoặc quy tắc happens-before của Java Memory Model. Một luồng có thể không nhìn thấy cập nhật của luồng khác đúng lúc; iterator có thể không thực hiện kiểm tra ở mọi điểm; và một số thay đổi có thể xảy ra sau lần kiểm tra cuối cùng.

Do đó:

- Không dùng `ConcurrentModificationException` làm cơ chế điều khiển luồng bình thường.
- Không coi việc chương trình không ném ngoại lệ là bằng chứng không có race condition.
- Không dùng fail-fast thay cho đồng bộ hóa khi nhiều luồng cùng cập nhật `ArrayList`, `HashMap` hoặc collection không thread-safe.

## 5. Bộ duyệt nhất quán yếu trong collection đồng thời

Một collection đồng thời cần duy trì các bất biến nội bộ trong khi nhiều luồng thực hiện thao tác. Tuy nhiên, an toàn của từng thao tác không có nghĩa một lượt duyệt sẽ nhìn thấy một trạng thái thống nhất tại một thời điểm duy nhất.

Ví dụ với `ConcurrentHashMap`:

~~~java
ConcurrentMap<Integer, String> map =
    new ConcurrentHashMap<>();

map.put(1, "one");
map.put(2, "two");
map.put(3, "three");

Iterator<Map.Entry<Integer, String>> iterator =
    map.entrySet().iterator();

// Luồng khác có thể put hoặc remove trong lúc duyệt.
while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

Iterator của `ConcurrentHashMap` không ném `ConcurrentModificationException` chỉ vì map được cập nhật đồng thời. Nó có thể phản ánh các phần tử tồn tại khi iterator được tạo và một số cập nhật xảy ra trong hoặc sau thời điểm đó. Nhưng nó không bảo đảm rằng ta sẽ nhìn thấy mọi cập nhật, cũng không bảo đảm kết quả tương đương với một lần chụp map nguyên tử.

Điều này phù hợp với các tác vụ như:

- Duyệt để hiển thị trạng thái gần hiện tại.
- Thu thập thống kê có thể chấp nhận sai lệch nhỏ trong lúc cập nhật.
- Tìm phần tử thỏa điều kiện trong một cấu trúc liên tục thay đổi, khi nghiệp vụ cho phép kết quả mang tính quan sát gần đúng.

Nó không phù hợp nếu quyết định nghiệp vụ đòi hỏi mọi phần tử phải thuộc cùng một phiên bản dữ liệu. Ví dụ, tính tổng số dư của nhiều tài khoản để quyết định một giao dịch tài chính cần một cơ chế snapshot hoặc transaction có mức cô lập phù hợp; duyệt weakly consistent có thể kết hợp số dư từ các thời điểm khác nhau.

## 6. Bộ duyệt ảnh chụp với CopyOnWriteArrayList

`CopyOnWriteArrayList` phù hợp khi số lần đọc và duyệt nhiều hơn rất nhiều so với số lần ghi. Mỗi thao tác ghi tạo một bản sao mảng mới, thay đổi mảng đó rồi công bố phiên bản mới. Iterator đang tồn tại giữ tham chiếu đến mảng cũ.

~~~java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("logger");
listeners.add("metrics");

Iterator<String> iterator = listeners.iterator();

listeners.add("tracing"); // tạo mảng nền mới

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Iterator này duyệt logger, metrics.
// Iterator được tạo sau khi add sẽ thấy thêm tracing.
~~~

Các đặc điểm cần nhớ:

- Iterator nhìn thấy nội dung của mảng tại thời điểm iterator được tạo.
- Việc thêm, xóa hoặc thay thế phần tử sau đó không thay đổi snapshot đang được duyệt.
- Iterator không hỗ trợ `remove`, `set` hoặc `add`; các thao tác sửa đổi qua iterator ném `UnsupportedOperationException`.
- Iterator giữ tham chiếu đến mảng cũ cho đến khi không còn được sử dụng, vì vậy snapshot cũ cần bộ nhớ tồn tại trong suốt thời gian iterator còn giữ nó.

Nếu mảng có n phần tử, một lần ghi thường phải sao chép O(n) phần tử tham chiếu. Vì thế, collection này phù hợp với danh sách listener, cấu hình hoặc danh sách đăng ký có tần suất đọc cao và tần suất cập nhật thấp. Nó thường không phù hợp với hàng đợi lớn có cập nhật liên tục.

### Snapshot nông và dữ liệu bên trong phần tử

Snapshot của `CopyOnWriteArrayList` là snapshot của **mảng tham chiếu**, không tự động đóng băng trạng thái của các đối tượng được tham chiếu.

Ví dụ, nếu danh sách chứa đối tượng `User`, iterator có thể giữ đúng tập tham chiếu tại thời điểm tạo nhưng một luồng khác vẫn sửa trường `user.name`. Khi iterator đọc đối tượng, nó có thể thấy tên mới nếu việc truy cập trường được đồng bộ/đảm bảo visibility thích hợp. Vì vậy, snapshot cấu trúc không đồng nghĩa snapshot sâu của toàn bộ đồ thị đối tượng.

Muốn có snapshot sâu, ứng dụng cần đối tượng bất biến, sao chép các giá trị cần thiết hoặc dùng một mô hình phiên bản dữ liệu rõ ràng.

## 7. Snapshot bằng khóa và bằng cấu trúc bất biến

Không phải lúc nào cũng cần `CopyOnWriteArrayList`. Có thể tạo một bản sao độc lập bằng cách giữ khóa trong lúc sao chép:

~~~java
List<Item> snapshot;

synchronized (sharedItems) {
    snapshot = new ArrayList<>(sharedItems);
}

// Duyệt bản sao ngoài vùng khóa.
for (Item item : snapshot) {
    process(item);
}
~~~

Cách này chỉ an toàn nếu mọi thao tác đọc/ghi lên `sharedItems` đều tuân theo cùng một quy ước khóa. Nếu một luồng sửa danh sách mà không lấy khóa, thao tác sao chép vẫn có thể đụng race condition. Bản sao cũng là nông nếu `Item` là đối tượng có thể thay đổi.

Một lựa chọn khác là dùng cấu trúc dữ liệu bất biến hoặc persistent:

1. Người đọc lấy tham chiếu đến gốc phiên bản hiện tại.
2. Người ghi tạo phiên bản mới bằng cách sao chép những nút trên đường cập nhật và chia sẻ các nhánh không đổi.
3. Người ghi công bố gốc mới bằng một thao tác an toàn cho luồng.
4. Người đọc cũ tiếp tục duyệt gốc cũ; người đọc mới lấy gốc mới.

Ví dụ, một cây tìm kiếm bất biến có thể cho phép snapshot với chi phí tạo phiên bản tỷ lệ với chiều cao cây thay vì sao chép toàn bộ n nút. Với cây cân bằng, đường dẫn được sao chép thường có độ dài O(log n), còn các nhánh không đổi được chia sẻ. Đổi lại, cần quản lý vòng đời phiên bản và chi phí cấp phát nút mới.

Mô hình này có liên hệ với MVCC trong cơ sở dữ liệu: mỗi transaction đọc một phiên bản nhất quán theo snapshot hoặc timestamp, trong khi transaction khác có thể tạo phiên bản mới. Iterator khi đó cần gắn với phiên bản mà transaction được phép quan sát.

## 8. Chọn chính sách nào cho từng bài toán?

| Tình huống | Chính sách phù hợp | Lý do |
|---|---|---|
| Duyệt danh sách cục bộ và muốn phát hiện lỗi sửa cấu trúc ngoài iterator | Fail-fast | Phát hiện sớm cách dùng iterator không hợp lệ |
| Duyệt map đang được nhiều luồng cập nhật, chấp nhận kết quả gần hiện tại | Nhất quán yếu | Cho phép cập nhật tiếp tục mà không yêu cầu snapshot toàn bộ |
| Danh sách listener ít thay đổi, được duyệt thường xuyên | Ảnh chụp | Lượt duyệt ổn định, không cần giữ khóa trong lúc gọi listener |
| Báo cáo cần đọc cùng một phiên bản dữ liệu | Snapshot có phiên bản hoặc transaction snapshot | Mọi giá trị được lấy từ một trạng thái nhất quán |
| Nhiều luồng cập nhật collection không thread-safe | Đồng bộ hóa hoặc đổi sang cấu trúc đồng thời | Fail-fast không bảo vệ cấu trúc khỏi race condition |

Một cách quyết định thực tế là bắt đầu từ yêu cầu nghiệp vụ:

- Nếu chỉ cần tránh iterator tiếp tục sau một sửa đổi cấu trúc không mong muốn, fail-fast là tín hiệu hữu ích trong quá trình phát triển.
- Nếu cần tiến trình đọc không cản trở cập nhật và có thể chấp nhận quan sát thay đổi không đầy đủ, dùng iterator nhất quán yếu của collection có hợp đồng phù hợp.
- Nếu cần một tập phần tử ổn định trong toàn bộ lượt duyệt, dùng snapshot.
- Nếu cần tính nhất quán giữa nhiều collection hoặc nhiều bản ghi, snapshot phải thuộc một giao dịch hoặc một phiên bản dữ liệu chung; chụp riêng từng collection ở các thời điểm khác nhau chưa chắc tạo thành một trạng thái nhất quán toàn cục.

## 9. Chi phí thời gian, bộ nhớ và đồng bộ

Gọi n là số phần tử tại thời điểm tạo iterator.

| Cơ chế | Chi phí tạo iterator/snapshot | Chi phí cập nhật | Bộ nhớ bổ sung và thời gian giữ |
|---|---:|---:|---|
| Fail-fast với bộ đếm | Thường O(1) | Thường theo thao tác collection, cộng cập nhật bộ đếm | O(1) cho trạng thái iterator |
| Weakly consistent | Phụ thuộc collection; thường không sao chép toàn bộ | Theo thiết kế đồng thời của collection | Có thể cần trạng thái duyệt và cơ chế an toàn nội bộ |
| Copy-on-write snapshot | Thường O(1) để lấy tham chiếu mảng | Ghi thường O(n) để sao chép mảng | Mỗi snapshot đang sống có thể giữ mảng phiên bản cũ |
| Sao chép dưới khóa | O(n) | Cập nhật có thể phải chờ trong lúc sao chép | O(n) cho bản sao |
| Cấu trúc persistent bất biến | Có thể O(1) để giữ gốc phiên bản | Thường sao chép đường dẫn cập nhật; phụ thuộc cấu trúc | Giữ các nút cũ cho đến khi không còn người đọc |

Các con số là mô hình điển hình, không phải bảo đảm cho mọi triển khai. Một weakly consistent iterator có thể cần khóa phân đoạn, bộ đếm phiên bản hoặc trạng thái nội bộ; một snapshot có thể được thực hiện bằng copy-on-write, MVCC hoặc persistent structure.

Khi đánh giá hiệu năng, không chỉ đo thời gian gọi `iterator()`. Hãy đo cả:

- Thời gian tạo iterator và thời gian hoàn tất lượt duyệt.
- Độ trễ ghi khi có nhiều người đọc.
- Số byte được cấp phát do snapshot hoặc copy-on-write.
- Bộ nhớ giữ lại bởi iterator sống lâu.
- Mức độ chờ khóa và tranh chấp giữa các luồng.
- Độ mới của dữ liệu mà người đọc quan sát được.

Một iterator snapshot bị giữ lâu có thể khiến mảng cũ hoặc phiên bản cũ chưa được thu hồi. Một hệ thống copy-on-write có nhiều thao tác ghi nhỏ có thể tạo nhiều bản sao lớn. Một iterator weakly consistent có thể giảm chi phí snapshot nhưng không đáp ứng được báo cáo cần tính nhất quán tuyệt đối.

## 10. Những hiểu lầm và lỗi thiết kế thường gặp

**“Không có ConcurrentModificationException nghĩa là thread-safe.”** Sai. Một iterator không fail-fast vẫn có thể yêu cầu collection hỗ trợ truy cập đồng thời. `ArrayList` không trở thành thread-safe chỉ vì không có ngoại lệ trong một lần chạy.

**“Fail-fast phát hiện mọi race condition.”** Sai. Đây là cơ chế best-effort. Không ném ngoại lệ không chứng minh chương trình không có truy cập đồng thời sai cách.

**“Weakly consistent nghĩa là iterator luôn thấy cập nhật mới nhất.”** Sai. Nó chỉ cho phép phản ánh một phần cập nhật theo hợp đồng cụ thể; không đảm bảo thấy mọi thao tác xảy ra trước khi `next()` được gọi.

**“Snapshot nghĩa là mọi đối tượng bên trong đều bất biến.”** Sai. Snapshot nông chỉ cố định tập tham chiếu hoặc phiên bản cấu trúc. Các đối tượng có thể thay đổi nếu không được bảo vệ riêng.

**“Sao chép collection rồi duyệt là luôn nhất quán.”** Sai nếu bản sao được tạo trong lúc collection gốc bị sửa mà không có khóa hoặc cơ chế snapshot. Phải bảo đảm quá trình tạo bản sao tự nó nhìn thấy một trạng thái hợp lệ.

**“Có thể bắt ConcurrentModificationException rồi chạy lại để sửa lỗi.”** Không nên xem đó là chiến lược đồng bộ. Nếu nghiệp vụ cần retry, hãy dùng giao dịch, phiên bản hoặc khóa có quy tắc rõ ràng; ngoại lệ fail-fast chỉ nên báo rằng iterator có thể đã bị vô hiệu.

**“Một iterator có thể được nhiều luồng dùng đồng thời.”** Không mặc định. Hợp đồng iterator thường không hứa thread-safe cho chính đối tượng iterator. Ví dụ, iterator của `ConcurrentHashMap` vẫn được thiết kế để một luồng sử dụng trong một lượt duyệt.

## 11. Quy trình kiểm tra khi thiết kế iterator

Khi xây dựng hoặc chọn một cấu trúc dữ liệu có truy cập đồng thời, hãy trả lời các câu hỏi sau:

1. **Ai được phép sửa?** Chỉ một luồng, nhiều luồng có khóa, hay nhiều luồng cập nhật không cần khóa ngoài?
2. **Iterator phải nhìn thấy điều gì?** Trạng thái tại thời điểm tạo, một phần thay đổi mới nhất, hay phải báo lỗi khi phát hiện sửa đổi?
3. **Cập nhật nào làm thay đổi cấu trúc?** Chèn/xóa nút, thay liên kết, đổi bucket hay chỉ sửa payload?
4. **Có cần xóa qua iterator không?** Nếu có, xác định rõ `remove()` được hỗ trợ và cập nhật trạng thái iterator thế nào.
5. **Snapshot có nông hay sâu?** Các đối tượng được tham chiếu có bất biến không, và ai chịu trách nhiệm bảo vệ chúng?
6. **Phiên bản cũ được giữ bao lâu?** Iterator sống lâu có thể giữ bộ nhớ của snapshot hoặc các nút persistent.
7. **Cần bảo đảm ở cấp nào?** Một collection riêng lẻ, nhiều collection liên quan, hay toàn bộ transaction?
8. **Đã kiểm thử xen kẽ thao tác chưa?** Mô phỏng luồng đọc và ghi xen kẽ ở đầu, giữa và cuối lượt duyệt; kiểm tra bỏ sót, lặp phần tử, ngoại lệ và tính nhất quán theo hợp đồng.

Với iterator do nhóm tự triển khai, cần viết hợp đồng bằng lời rõ ràng và kiểm thử đúng hợp đồng đó. Một bài kiểm thử không gặp lỗi trong một lịch thực thi không đủ chứng minh hành vi đúng với mọi lịch xen kẽ.

## Kết luận

Bộ duyệt nhất quán yếu, bộ duyệt ảnh chụp và fail-fast giải quyết ba nhu cầu khác nhau. Weakly consistent cho phép duyệt trong khi cập nhật và có thể phản ánh một phần thay đổi; snapshot giữ một phiên bản ổn định; fail-fast phát hiện một số sửa đổi cấu trúc ngoài iterator để báo lỗi sử dụng. Không cơ chế nào thay thế hoàn toàn đồng bộ hóa hoặc transaction. Khi lựa chọn, hãy bắt đầu từ mức nhất quán mà nghiệp vụ cần, rồi cân nhắc chi phí sao chép, độ trễ ghi, bộ nhớ giữ lại và khả năng cập nhật đồng thời của cấu trúc dữ liệu.
