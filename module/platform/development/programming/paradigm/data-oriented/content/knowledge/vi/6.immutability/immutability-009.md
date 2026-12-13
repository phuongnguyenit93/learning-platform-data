# Đánh đổi giữa cấp phát, sao chép và tính dễ suy luận

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao dữ liệu bất biến thường dễ suy luận nhưng có thể làm tăng chi phí cấp phát và sao chép.
- Phân biệt chi phí **tạo đối tượng**, **sao chép tham chiếu**, **sao chép dữ liệu thực** và **duy trì nhiều phiên bản**.
- Chọn giữa thay đổi tại chỗ, tạo bản sao, xây dựng tạm rồi công bố, copy-on-write và cấu trúc dữ liệu bất biến có chia sẻ cấu trúc.
- Xác định ranh giới sở hữu dữ liệu để vẫn có thể dùng vùng nhớ thay đổi được bên trong mà giữ hợp đồng đầu ra ổn định.
- Liên hệ lựa chọn bất biến với tính cục bộ bộ nhớ, xử lý theo lô, ECS và SIMD; lập kế hoạch đo hiệu năng phù hợp.

Bài thuộc phần **Bất biến** của **DATA_ORIENTED_PROGRAMMING**. Lập trình lấy dữ liệu làm trung tâm hướng tới hợp đồng biểu diễn rõ ràng, hạn chế trạng thái biến đổi khó kiểm soát và tách phần xử lý khỏi mô hình dữ liệu. Tuy nhiên, sự rõ ràng về dữ liệu cần được cân nhắc cùng cách bố trí bộ nhớ và chi phí thực thi. Vì thế, câu hỏi thực tế thường là **cần dữ liệu bất biến ở ranh giới nào, vào thời điểm nào và với chi phí nào?**

Các đoạn mã minh họa sử dụng Java 17 và các cấu trúc quen thuộc. Đây là ví dụ về ngữ nghĩa và xu hướng chi phí; các con số hiệu năng cụ thể phải được đo trên môi trường và tải công việc thực tế.

## 1. Một vấn đề có hai mặt

Hãy tưởng tượng dịch vụ tính tiền nhận danh sách dòng hàng, tính tổng và tạo hóa đơn. Nếu danh sách có thể bị một phần khác của chương trình sửa trong lúc tính, kết quả có thể lệch nhau giữa hai lần đọc. Nếu dịch vụ tạo một bản sao không sửa được trước khi tính, phép tính làm việc với một trạng thái ổn định hơn.

Nhưng nếu đơn hàng có 100.000 dòng và chương trình tạo bản sao **sau mỗi lần thêm một dòng**, chi phí sẽ khác rất nhiều so với việc xây dựng 100.000 dòng trong một bộ đệm riêng rồi chụp trạng thái **một lần**.

Có hai mục tiêu cần đạt đồng thời:

1. **Dễ suy luận:** cùng đầu vào dẫn đến cùng kết quả, các lần đọc không bất ngờ thấy dữ liệu đổi, quyền sửa và vòng đời của dữ liệu được định nghĩa rõ.
2. **Hiệu quả tài nguyên:** hạn chế cấp phát không cần thiết, sao chép quá nhiều byte, áp lực lên bộ thu gom rác và truy cập bộ nhớ kém cục bộ.

Hai mục tiêu không loại trừ nhau. Thiết kế tốt tìm được ranh giới hợp lý giữa vùng dữ liệu có thể thay đổi được nhưng do một nơi sở hữu và trạng thái đã được chốt để các nơi khác cùng đọc.

## 2. Thuật ngữ nền tảng

### 2.1. Cấp phát là gì?

**Cấp phát bộ nhớ (allocation)** là xin một vùng nhớ để chứa đối tượng, mảng hoặc cấu trúc dữ liệu. Ví dụ, tạo một **ArrayList** mới thường dẫn tới việc có một đối tượng danh sách và có thể cần một mảng nền để lưu các tham chiếu đến phần tử.

~~~java
List<String> first = new ArrayList<>();
List<String> second = new ArrayList<>(first);
~~~

Biến **second** là danh sách độc lập về cấu trúc. Tuy nhiên, cấp phát danh sách mới không có nghĩa các đối tượng phần tử bên trong cũng mới.

Chi phí cấp phát phụ thuộc vào số lần cấp phát, kích thước, thời gian sống của đối tượng và bộ quản lý bộ nhớ. Một số bộ quản lý bộ nhớ cấp phát đối tượng nhỏ rất nhanh; vì vậy không thể kết luận mọi phép cấp phát đều chậm chỉ từ việc nó tạo đối tượng.

### 2.2. Sao chép có nhiều mức

**Sao chép nông (shallow copy)** của một danh sách chứa đối tượng thường tạo cấu trúc chứa mới nhưng giữ các tham chiếu đến đối tượng phần tử cũ.

~~~java
StringBuilder label = new StringBuilder("Mới");
List<StringBuilder> source = new ArrayList<>(List.of(label));
List<StringBuilder> shallowCopy = new ArrayList<>(source);

source.add(new StringBuilder("Khác"));
label.append(" cập nhật");

System.out.println(shallowCopy.size());   // 1
System.out.println(shallowCopy.get(0));   // Mới cập nhật
~~~

Kết quả cho thấy:

- Thêm một phần tử vào **source** không làm tăng kích thước **shallowCopy**.
- Sửa **label** vẫn ảnh hưởng đến nội dung quan sát được từ **shallowCopy** vì cả hai cùng giữ một tham chiếu.

**Sao chép sâu (deep copy)** còn tạo các bản sao độc lập cho các đối tượng lồng bên trong theo một chính sách cụ thể. Chi phí có thể lớn hơn nhiều và không phải mọi loại đối tượng đều có khái niệm sao chép sâu hữu ích.

### 2.3. Bất biến không đồng nghĩa với không cấp phát

Một giá trị bất biến không cho thay đổi trạng thái quan sát được sau khi được tạo. Thao tác “cập nhật” thường tạo một **giá trị mới** thay vì sửa giá trị cũ.

~~~java
record Point(double x, double y) {}

Point before = new Point(2, 3);
Point after = new Point(before.x() + 1, before.y());

System.out.println(before); // Point[x=2.0, y=3.0]
System.out.println(after);  // Point[x=3.0, y=3.0]
~~~

Trong ví dụ, logic rõ ràng: **before** vẫn là tọa độ cũ, **after** là tọa độ mới. Tuy nhiên, chương trình có thêm một giá trị **Point**. Trình biên dịch hoặc máy ảo có thể tối ưu một số cấp phát khi phù hợp; mã nguồn không nên dựa vào giả định rằng mọi giá trị mới đều bắt buộc có một đối tượng heap riêng.

### 2.4. Bất biến không đồng nghĩa với sao chép

Hai kỹ thuật thường bị nhầm:

- **Unmodifiable view:** không cho sửa qua tham chiếu đã bọc nhưng vẫn có thể phản ánh thay đổi của bộ sưu tập nguồn.
- **Immutable snapshot:** giữ cấu trúc bộ sưu tập tại thời điểm chụp và không cho sửa cấu trúc của kết quả.

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("C");
System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

**List.copyOf** tạo bộ sưu tập không sửa được với ngữ nghĩa giữ tập phần tử và thứ tự tại thời điểm gọi, nhưng đây vẫn thường là bản sao nông đối với phần tử. Ngoài ra, API có thể tái sử dụng một bộ sưu tập đầu vào phù hợp thay vì bắt buộc tạo bản sao vật lý mới.

## 3. Vì sao dữ liệu bất biến giúp dễ suy luận?

### 3.1. Giảm tình huống thay đổi qua tham chiếu khác

Khi hai nơi cùng giữ tham chiếu đến một đối tượng có thể sửa, một nơi có thể ảnh hưởng nơi kia. Hiện tượng nhiều tham chiếu đến cùng đối tượng gọi là **aliasing**.

~~~java
List<Integer> shared = new ArrayList<>(List.of(1, 2));
List<Integer> observed = shared;

int countBefore = observed.size(); // 2
shared.add(3);
int countAfter = observed.size();  // 3
~~~

Một hàm chỉ được truyền **observed** chưa chắc biết nơi khác đang giữ **shared**. Khi dữ liệu có thể thay đổi ngoài phạm vi hàm, để hiểu kết quả cần xem thêm ai có quyền sửa và sửa khi nào.

Nếu hàm nhận một snapshot có cấu trúc bất biến và các phần tử cũng bất biến, phạm vi suy luận thu hẹp lại: dữ liệu đầu vào giữ nguyên trong suốt phép tính.

### 3.2. Tách dữ liệu khỏi phép xử lý

Một hàm thuần tính toán từ đầu vào có giá trị ổn định và trả kết quả mà không sửa trạng thái chia sẻ sẽ dễ kiểm tra hơn.

~~~java
record Line(String sku, int quantity, long unitPriceVnd) {}

static long totalVnd(List<Line> lines) {
    long total = 0;
    for (Line line : lines) {
        total += line.quantity() * line.unitPriceVnd();
    }
    return total;
}
~~~

Nếu **lines** không bị đổi trong lúc gọi và từng **Line** thực sự bất biến, hàm dễ viết kiểm thử, dễ chạy lại trên cùng dữ liệu và dễ sử dụng trong các bước xử lý khác. Trong hệ thống thực tế cần thêm xác thực số lượng, đơn giá và chính sách tràn số, nhưng điều đó tách biệt với việc ai được phép sửa dữ liệu.

Hàm **totalVnd** không cần biết danh sách được tạo từ JSON, cơ sở dữ liệu, bộ đệm hay bản chụp của sự kiện. Đây là một lợi thế của cách tiếp cận lấy dữ liệu làm trung tâm: hợp đồng dữ liệu có thể được kiểm tra trước, còn phép xử lý chỉ tập trung vào chuyển đổi dữ liệu.

### 3.3. Thuận lợi cho kiểm thử, ghi dấu phiên bản và xử lý đồng thời

Snapshot ổn định có thể được:

- Truyền vào kiểm thử để tái hiện một phép tính.
- Giữ làm đầu vào của báo cáo hoặc bước kiểm toán.
- So sánh với phiên bản mới để tìm thay đổi.
- Chia sẻ giữa nhiều luồng chỉ đọc khi các thành phần của nó phù hợp với yêu cầu đồng thời và được công bố an toàn.

Tuy nhiên, bất biến **không tự động** biến mọi chương trình thành an toàn luồng. Việc chụp từ nguồn đang bị thay đổi đồng thời có thể cần khóa hoặc cơ chế phiên bản; các phần tử lồng nhau còn sửa được vẫn có thể tạo race condition.

## 4. Mô hình chi phí: đừng chỉ đếm đối tượng

Để phân tích đánh đổi, hãy xem ít nhất bốn đại lượng:

| Thành phần | Câu hỏi cần đặt | Tác động thường gặp |
|---|---|---|
| Số lần cấp phát | Mỗi lần cập nhật tạo bao nhiêu đối tượng/mảng? | Chi phí cấp phát, quản lý heap, GC |
| Lượng dữ liệu sao chép | Mỗi lần cập nhật chép bao nhiêu phần tử/byte? | Thời gian CPU, băng thông bộ nhớ |
| Bộ nhớ còn được giữ | Có bao nhiêu phiên bản sống cùng lúc? | Dung lượng heap, độ trễ thu gom rác |
| Kiểu truy cập | Duyệt tuần tự hay qua nhiều nút/con trỏ? | Cache miss, tính cục bộ, vector hóa |

Một mô hình định tính là:

**Tổng chi phí ≈ cấp phát + sao chép dữ liệu + truy cập bộ nhớ + quản lý vòng đời + phối hợp thay đổi.**

Đây không phải công thức thời gian chính xác. Nó nhắc rằng tối ưu riêng số lượng đối tượng hoặc riêng số phép sao chép có thể bỏ sót những chi phí còn lại.

### 4.1. Cấp phát và sao chép là hai phép khác nhau

Tạo một đối tượng nhỏ có thể cần ít thao tác hơn việc sao chép một mảng dài. Ngược lại, sao chép một dãy liên tục có thể được thư viện hoặc CPU tối ưu khá tốt, trong khi cấp phát và nối nhiều nút nhỏ lại tăng overhead và làm dữ liệu phân tán.

Do đó, thay thế sao chép mảng bằng nhiều nút bất biến không bảo đảm nhanh hơn. Cần xét đồng thời chi phí mỗi cập nhật **và** chi phí đọc hoặc duyệt về sau.

### 4.2. Chi phí theo số lượng phần tử và số lần cập nhật

Giả sử danh sách có **n** phần tử:

- Thêm cuối một lần vào **ArrayList** có thể có chi phí khấu hao **O(1)** nếu còn sức chứa; khi mở rộng mảng nền có thể cần sao chép nhiều phần tử.
- Sao chép toàn bộ danh sách để tạo phiên bản mới thường cần **O(n)** công việc và không gian mới tương ứng.
- Thực hiện **k** cập nhật, mỗi lần sao chép toàn bộ danh sách cỡ **n**, thường tốn **O(k × n)** công việc chỉ riêng phần sao chép.
- Nếu danh sách khởi đầu rỗng và được thêm từng phần tử bằng cách sao chép toàn bộ sau mỗi lần thêm, tổng số tham chiếu đã chép tăng theo **1 + 2 + ... + (n − 1)**, tức **O(n²)**.

Các ký hiệu này thể hiện xu hướng tăng trưởng. Chi phí thực tế còn phụ thuộc kiểu phần tử, khả năng tái sử dụng cấu trúc, dung lượng bộ nhớ còn trống và cách thư viện triển khai.

### 4.3. Thời gian sống của dữ liệu cũng quan trọng

Nếu mỗi phiên bản chỉ tồn tại trong một thời gian rất ngắn, chương trình có thể sinh nhiều đối tượng tạm và tạo áp lực lên GC. Nếu hệ thống giữ hàng nghìn phiên bản để hỗ trợ undo, audit hoặc đọc đồng thời, bộ nhớ tiêu thụ có thể tăng do các phiên bản vẫn còn được tham chiếu.

Hai chương trình tạo cùng một số snapshot có thể có hành vi bộ nhớ rất khác nếu một chương trình giải phóng chúng nhanh, còn chương trình kia giữ chúng lâu.

## 5. Ví dụ: cập nhật bất biến sau mỗi bước so với xây dựng một lần

### 5.1. Cách viết dễ hiểu nhưng sao chép quá nhiều

Giả sử cần tạo danh sách mã của 10.000 sự kiện. Đoạn mã sau tạo danh sách mới ở mỗi vòng lặp:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> eventIds = List.of();

for (int id = 0; id < 10_000; id++) {
    List<Integer> next = new ArrayList<>(eventIds);
    next.add(id);
    eventIds = List.copyOf(next);
}

System.out.println(eventIds.size()); // 10000
~~~

Mỗi lần lặp, **new ArrayList<>(eventIds)** chép các tham chiếu hiện có. Sau đó **List.copyOf(next)** còn tạo kết quả không sửa được; với đầu vào ở dạng **ArrayList** có thể cần thêm công việc sao chép. Tổng khối lượng tăng theo bình phương số sự kiện. Đồng thời xuất hiện nhiều đối tượng trung gian.

Cách viết có ưu điểm: biến **eventIds** luôn trỏ đến một phiên bản không sửa được sau mỗi bước. Nhưng nếu chương trình chỉ cần kết quả cuối cùng, việc chụp mọi phiên bản là công việc không đem lại giá trị nghiệp vụ.

### 5.2. Xây dựng trong vùng có quyền sở hữu riêng, rồi chụp một lần

~~~java
List<Integer> builder = new ArrayList<>();

for (int id = 0; id < 10_000; id++) {
    builder.add(id);
}

List<Integer> eventIds = List.copyOf(builder);

builder.clear();
System.out.println(eventIds.size()); // 10000
~~~

Trong ví dụ này:

- **builder** chỉ được sửa trong giai đoạn tạo dữ liệu và không lộ ra ngoài.
- Thêm cuối vào mảng động có chi phí trung bình khấu hao nhỏ; tổng xây dựng thường là **O(n)**.
- **List.copyOf** chụp cấu trúc tại ranh giới công bố, cũng thường tốn **O(n)**.
- Dù **builder** bị xóa sau đó, snapshot vẫn có đủ 10.000 phần tử.

Vì **Integer** không có trạng thái nội tại có thể sửa, bản sao nông của các phần tử này là phù hợp với yêu cầu ví dụ. Với kiểu phần tử có thể sửa, còn phải xem xét mức bất biến cần bảo đảm.

**Nguyên tắc:** Cho phép thay đổi cục bộ trong giai đoạn xây dựng không làm mất lợi ích của API bất biến, miễn quyền sở hữu rõ ràng và không để tham chiếu có thể sửa rò rỉ qua ranh giới công bố.

### 5.3. Khi nào vẫn cần phiên bản sau mỗi cập nhật?

Nếu mỗi sự kiện phải tạo một trạng thái có thể lưu trữ riêng để hỗ trợ quay lui, giải pháp chụp một lần không đáp ứng yêu cầu. Khi đó có thể cân nhắc:

- Cấu trúc dữ liệu bất biến có **chia sẻ cấu trúc** giữa các phiên bản.
- Nhật ký sự kiện cộng với snapshot định kỳ để dựng lại trạng thái cần thiết.
- Sao chép theo lô hoặc theo từng vùng thay đổi, nếu hợp đồng cho phép.

Không nên bỏ phiên bản trung gian chỉ để giảm cấp phát khi chúng là yêu cầu thật của nghiệp vụ.

## 6. Sao chép phòng vệ tại ranh giới đối tượng

Một cách dùng bất biến hiệu quả là chụp dữ liệu khi nó **vượt qua ranh giới quyền sở hữu**: đầu vào ngoài hệ thống được xác thực, chuẩn hóa, rồi trao cho phần tính toán bên trong.

~~~java
import java.util.ArrayList;
import java.util.List;

record Line(String sku, int quantity, long unitPriceVnd) {
    Line {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Mã hàng không hợp lệ");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Số lượng hoặc đơn giá không hợp lệ");
        }
    }
}

record Order(String orderId, List<Line> lines) {
    Order {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Mã đơn không hợp lệ");
        }
        lines = List.copyOf(lines);
    }
}

List<Line> draft = new ArrayList<>();
draft.add(new Line("KB-01", 2, 450_000));

Order issued = new Order("ORDER-01", draft);
draft.clear();

System.out.println(issued.lines().size()); // 1
~~~

**Order** có cấu trúc ổn định vì constructor thực hiện sao chép phòng vệ. Người tạo **draft** có thể tiếp tục sửa danh sách gốc mà không làm thay đổi cấu trúc **issued.lines()**. Những phần tử **Line** trong ví dụ gồm kiểu nguyên thủy và chuỗi bất biến, nên không có dữ liệu con có thể sửa theo cách thông thường.

Điểm cần phân biệt:

1. **final** hoặc **record** tự nó không biến mọi cấu trúc lồng nhau thành bất biến; bước **List.copyOf** là quan trọng.
2. **List.copyOf** chỉ sao chép cấu trúc bộ sưu tập. Nếu **Line** chứa một danh sách hoặc đối tượng có thể sửa, cần xử lý cấp đó.
3. Có thể cần thêm chi phí sao chép một lần tại ranh giới tạo đơn hàng, nhưng đổi lại các hàm xử lý phía sau được đọc một hợp đồng dễ tin cậy hơn.

Không nên mù quáng sao chép ở **mọi** hàm. Nếu nhiều hàm nội bộ cùng nhận một **Order** đã được chốt, có thể truyền chính nó thay vì tạo bản sao ở mỗi bước.

## 7. Ba chiến lược quản lý trạng thái và chi phí điển hình

| Chiến lược | Hợp đồng dễ thấy | Chi phí nổi bật | Điểm cần cảnh giác |
|---|---|---|---|
| Sửa tại chỗ trong vùng sở hữu riêng | Một đối tượng tiến hóa có kiểm soát | Ít sao chép, có thể tái sử dụng bộ nhớ | Rò rỉ alias, đồng bộ và thời điểm công bố |
| Sao chép toàn bộ khi cập nhật | Mỗi phiên bản có cấu trúc riêng | Thường O(n) cho một cập nhật trên n phần tử | Cấp phát, băng thông bộ nhớ và GC khi cập nhật thường xuyên |
| Chia sẻ cấu trúc bất biến | Phiên bản cũ giữ nguyên, phần lớn nút được tái sử dụng | Chỉ tạo các nút mới dọc đường cập nhật | Thêm nút/con trỏ, truy cập kém cục bộ hơn tùy cấu trúc |

Các mô hình này có thể phối hợp. Một pipeline có thể xử lý một khối dữ liệu bằng bộ đệm thay đổi được, sau đó công bố snapshot ở cuối lô, và lưu một số phiên bản dài hạn bằng cấu trúc bất biến có chia sẻ cấu trúc.

### 7.1. Chia sẻ cấu trúc là gì?

Trong một số cấu trúc dữ liệu bất biến bền vững (persistent data structures), cập nhật tạo ra một đường nút mới còn các nhánh không đổi được tái sử dụng:

~~~text
Phiên bản V1:
          [gốc A]
          /     \
      [nhánh L] [nhánh R]

Phiên bản V2 (chỉ đổi một phần của nhánh R):
          [gốc B]
          /     \
      [nhánh L] [nhánh R']
                     \
                     [lá mới]

Nhánh L được V1 và V2 chia sẻ vì nội dung không đổi.
~~~

Điều kiện an toàn là các nút được chia sẻ phải thực sự không bị sửa sau khi công bố. Tùy cấu trúc như cây cân bằng hoặc trie, một cập nhật có thể tạo số nút tăng theo độ sâu (thường cỡ **O(log n)**), thay vì sao chép mọi phần tử.

Nhưng đổi lại, mỗi phần tử có thể cần thêm metadata hoặc liên kết, và quá trình truy cập có thể phải đi qua nhiều nút. Với các phép toán quét tuyến tính trên một khối dữ liệu số lớn, mảng liên tục có thể thuận lợi hơn về cache và khả năng SIMD.

### 7.2. Copy-on-write khi đọc nhiều, ghi ít

**Copy-on-write (COW)** trì hoãn hoặc giới hạn việc sao chép đến lúc có thao tác ghi. Trong Java, **CopyOnWriteArrayList** tạo bản sao mảng nền khi sửa và cung cấp bộ duyệt dựa trên snapshot của mảng ở thời điểm tạo iterator.

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("email");
listeners.add("audit");

for (String listener : listeners) {
    System.out.println(listener);
}
~~~

Cấu trúc này phù hợp với danh sách nhỏ hoặc vừa, số lần duyệt rất nhiều và số lần cập nhật ít, chẳng hạn danh sách callback hoặc listener. Nó **không phải** là một danh sách bất biến: các lời gọi **add** và **remove** vẫn được hỗ trợ, nhưng mỗi thao tác ghi thường sao chép mảng nền.

Nếu dùng cho hàng triệu phần tử được cập nhật liên tục, chi phí ghi có thể quá lớn. COW có ích vì lựa chọn chính sách sao chép theo mẫu đọc/ghi, không phải vì “copy” luôn rẻ.

### 7.3. Nhật ký sự kiện và snapshot định kỳ

Một cách khác là giữ chuỗi sự kiện đã chấp nhận và dựng trạng thái hiện tại bằng phép gấp (fold/reduce). Có thể lưu snapshot định kỳ để không phải phát lại toàn bộ lịch sử mỗi lần đọc.

Ưu điểm là lịch sử thay đổi rõ ràng, dễ kiểm toán và có thể phát lại. Đánh đổi là chi phí lưu trữ log, thời gian dựng trạng thái và độ phức tạp của hợp đồng phiên bản. Các sự kiện cũng cần có cấu trúc ổn định và quy tắc áp dụng xác định.

## 8. Đừng nhầm chi phí sao chép với chi phí truy cập bộ nhớ

Một chương trình thực hiện nhiều phép tính trên dữ liệu thường bị chi phối không chỉ bởi phép toán mà còn bởi cách lấy dữ liệu vào cache CPU.

### 8.1. Array of Structures và Structure of Arrays

Xét hệ thống mô phỏng có hàng triệu thực thể, mỗi thực thể có **x**, **y**, **vx**, **vy**.

- **AoS (Array of Structures):** lưu một dãy các bản ghi thực thể.
- **SoA (Structure of Arrays):** lưu các dãy **x[]**, **y[]**, **vx[]**, **vy[]** riêng.

Nếu một system chỉ cập nhật **x** theo **vx**, SoA với các mảng số liên tục có thể giúp truy cập dữ liệu cần thiết tuần tự, hạn chế tải các trường không dùng và tạo điều kiện vector hóa.

~~~java
float[] x = {1.0f, 2.0f, 3.0f};
float[] vx = {0.5f, 0.0f, -0.5f};
float deltaTime = 2.0f;

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaTime;
}
~~~

Trong ví dụ này, cập nhật tại chỗ **x[i]** không trái với tư duy Data-Oriented Programming nếu mảng **x** thuộc quyền sở hữu của pha cập nhật, không bị đọc đồng thời trái hợp đồng và kết quả được công bố vào thời điểm rõ ràng.

Nếu chụp toàn bộ các mảng ở mỗi lần cập nhật một phần tử, chi phí sao chép có thể làm mất lợi ích từ việc bố trí bộ nhớ liên tục. Thay vào đó, có thể duy trì bộ đệm riêng cho một pha, rồi chuyển quyền đọc hoặc công bố phiên bản khi hoàn thành.

### 8.2. Bộ đệm kép và quy tắc chuyển pha

Trong **double buffering**, một bộ đệm là nguồn đọc, bộ đệm còn lại là nơi ghi:

~~~text
Pha k:
  readBuffer  = A (đã ổn định cho pha đọc)
  writeBuffer = B (được phép ghi trong pha này)
  System đọc A, tính kết quả và ghi vào B.

Ranh giới pha:
  Xác nhận việc ghi đã hoàn tất.
  Công bố B cho pha đọc kế tiếp.
  Chỉ tái sử dụng A khi không còn người đọc cần A.
~~~

Mô hình này thường xuất hiện trong mô phỏng, xử lý tín hiệu hoặc pipeline theo khung hình. Nó tránh yêu cầu sao chép **mọi** trạng thái mỗi khi một phần tử thay đổi, nhưng cần quản lý quyền sở hữu và vòng đời hai bộ đệm cẩn thận. Chỉ hoán đổi hai biến không đủ bảo đảm an toàn khi vẫn có luồng đang dùng bộ đệm cũ.

### 8.3. Liên hệ ECS, batch processing và SIMD

Trong **Entity-Component-System (ECS)**, dữ liệu component có thể được tổ chức để từng system xử lý đúng nhóm component cần thiết. Tách dữ liệu và phép xử lý giúp thiết lập ranh giới đọc/ghi giữa các system, qua đó giảm sự phụ thuộc vào trạng thái đối tượng phức tạp.

**Batch processing** gom nhiều phần tử cùng kiểu vào một lần xử lý. **SIMD (Single Instruction, Multiple Data)** có thể thực hiện cùng phép toán trên nhiều phần tử số trong một lệnh khi dữ liệu, thư viện, trình biên dịch và phần cứng hỗ trợ.

Một lớp bất biến ở API bên ngoài và một bộ đệm số có thể sửa ở bên trong không mâu thuẫn:

- **API bên ngoài:** mô tả phiên bản dữ liệu, các trường và bất biến; không cho sửa tùy tiện.
- **Nhân xử lý bên trong:** sở hữu mảng và thực hiện cập nhật theo lô với quy tắc pha rõ ràng.
- **Ranh giới công bố:** phát hành kết quả ổn định cho các bộ phận tiếp theo.

Đừng giả định dữ liệu bất biến tự động tốt cho cache, hoặc cứ dùng SoA là mã tự động được vector hóa. Tính cục bộ và SIMD là đặc tính của biểu diễn vật lý cùng phương thức xử lý, cần đo và xác minh riêng.

## 9. Một số chi phí ẩn khi chọn bất biến

### 9.1. Bộ nhớ đỉnh khi nhiều phiên bản cùng sống

Một snapshot mới có thể đồng thời tồn tại với snapshot cũ trong lúc người đọc chưa hoàn tất. Với dữ liệu lớn, việc giữ nhiều bản sao đầy đủ có thể tăng đáng kể lượng bộ nhớ sống và áp lực GC.

Ngược lại, cấu trúc chia sẻ nút có thể tiết kiệm bộ nhớ cho phần không đổi, nhưng các phiên bản cũ còn được giữ cũng có thể giữ sống các nút mà phiên bản mới không còn sử dụng. Phải đánh giá cả **số phiên bản** và **vòng đời của chúng**.

### 9.2. Phân bổ đối tượng và áp lực thu gom rác

Nhiều giá trị nhỏ tạo ngắn hạn có thể được runtime tối ưu, nhưng các chuỗi biến đổi tạo ra lượng lớn đối tượng/mảng có thể dẫn tới GC thường xuyên hoặc độ trễ cao. Nếu mục tiêu là độ trễ ổn định, hãy quan sát cả phân phối thời gian phản hồi, không chỉ số phép tính mỗi giây.

### 9.3. Sao chép sâu có thể rất đắt và chưa chắc cần

Nếu bản ghi chỉ chứa chuỗi, số nguyên và các kiểu bất biến khác, sao chép các tham chiếu thường là đủ cho tính ổn định logic. Sao chép sâu mọi cấp trong một đồ thị đối tượng vừa tốn thêm bộ nhớ vừa có thể không phù hợp với các tài nguyên như socket, file hoặc đối tượng quản lý trạng thái dùng chung.

Thiết kế miền dữ liệu bằng các kiểu giá trị bất biến thường cho hợp đồng rõ hơn việc liên tục chạy hàm deep copy lên cấu trúc đối tượng tùy ý.

### 9.4. Rủi ro nhất quán khi chụp từ nguồn đang được sửa

**List.copyOf** không phải công cụ tự động tạo snapshot nhất quán khi một luồng khác sửa nguồn đồng thời. Cần cơ chế chốt phiên bản, khóa hoặc quy tắc ownership trước khi chụp.

Ngay cả một snapshot có cấu trúc bất biến cũng cần được **công bố an toàn** giữa các luồng. Những đối tượng con còn sửa được vẫn có thể biến đổi ngoài dự kiến. Hợp đồng phải bao gồm cách xuất bản và quyền sửa dữ liệu bên trong.

### 9.5. Tạo nhiều bộ sưu tập trung gian trong một pipeline

Một chuỗi thao tác biến đổi có thể tạo nhiều danh sách trung gian:

~~~java
List<Integer> input = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = input.stream()
    .map(value -> value * 2)
    .toList();

List<Integer> selected = doubled.stream()
    .filter(value -> value >= 6)
    .toList();
~~~

Ở đây có hai kết quả danh sách. Nếu chỉ cần kết quả cuối, có thể gộp các bước để tránh vật hóa danh sách trung gian:

~~~java
List<Integer> selected = input.stream()
    .map(value -> value * 2)
    .filter(value -> value >= 6)
    .toList();
~~~

Trong Java 17, **Stream.toList()** trả về danh sách không sửa được, nhưng không có cam kết mọi chi tiết vật lý của việc cấp phát. Cách gộp pipeline thường giúp giảm cấu trúc trung gian quan sát được trong mã; hiệu năng thực tế vẫn phải đo. Với vòng lặp dữ liệu nguyên thủy hiệu năng cao, các mảng primitive và thao tác trực tiếp có thể đem lại đặc tính bộ nhớ khác so với **List<Integer>** chứa phần tử được boxing.

## 10. Chọn chiến lược theo tải công việc

| Tình huống | Lựa chọn khởi đầu hợp lý | Vì sao |
|---|---|---|
| Cấu hình nhỏ, thay đổi hiếm | Giá trị bất biến hoặc snapshot | Dễ đọc, ít nguy cơ alias, chi phí sao chép nhỏ |
| Nạp một lô lớn rồi chỉ đọc | Builder có quyền sở hữu riêng, snapshot một lần | Tránh sao chép khi thêm từng phần tử |
| Cập nhật hiếm, đọc và duyệt nhiều | COW hoặc snapshot công bố theo lần thay đổi | Người đọc được trạng thái ổn định; chi phí ghi chấp nhận được nếu hiếm |
| Cần undo và giữ nhiều phiên bản | Persistent data structure hoặc event log + snapshot | Tái sử dụng phần không đổi hoặc phục hồi theo lịch sử |
| Cập nhật liên tục hàng triệu phần tử | Mảng sở hữu riêng, xử lý theo lô, ranh giới pha | Giảm sao chép và tối ưu tính cục bộ |
| Nhiều luồng cùng cần đọc | Snapshot bất biến được công bố an toàn | Giảm nhu cầu khóa trong giai đoạn chỉ đọc |

Bảng trên là điểm bắt đầu, không phải quy tắc cứng. Một ứng dụng có thể cần kết hợp nhiều chiến lược tại các tầng khác nhau.

### 10.1. Các câu hỏi trước khi quyết định

1. **Dữ liệu được cập nhật bao nhiêu lần so với số lần đọc?** Tần suất cập nhật cao làm copy-on-write kém hấp dẫn hơn.
2. **Mỗi lần cập nhật thay đổi bao nhiêu phần dữ liệu?** Thay đổi một trường trong một bản ghi nhỏ khác với sửa một phần tử của mảng khổng lồ.
3. **Có cần giữ các phiên bản cũ không?** Nếu cần, chi phí bộ nhớ và chia sẻ cấu trúc rất quan trọng.
4. **Có bao nhiêu nơi cùng giữ tham chiếu?** Nếu dữ liệu có một chủ sở hữu rõ và không bị lộ, thay đổi cục bộ có thể an toàn.
5. **Luồng xử lý có thể chia thành các pha đọc/ghi không?** Ranh giới pha tạo cơ hội chốt trạng thái hoặc chuyển quyền sở hữu.
6. **Phép toán chủ yếu là tra cứu, cập nhật ngẫu nhiên hay quét tuần tự?** Cấu trúc cây, hash map và mảng liên tục có đặc tính khác nhau.
7. **Độ trễ đỉnh và dung lượng heap có bị giới hạn không?** Chỉ số này có thể quan trọng hơn throughput trung bình.

### 10.2. Cách đo một phương án

Khi cân nhắc tối ưu, hãy xác định kịch bản đại diện:

- Quy mô đầu vào và số lần cập nhật/đọc.
- Kích thước phần tử và độ sâu dữ liệu lồng nhau.
- Số phiên bản cùng được giữ và thời gian sống của chúng.
- Thông lượng, độ trễ trung bình, độ trễ phân vị cao (chẳng hạn p95/p99).
- Số byte được cấp phát, số lần GC, dung lượng heap lớn nhất và thời gian CPU.

Với Java, có thể dùng công cụ đo phù hợp như JMH cho microbenchmark, profiler và số liệu GC/heap cho bài toán tích hợp. Chạy đủ lần khởi động để JIT hoạt động, tránh để trình tối ưu loại bỏ công việc đo, và so sánh trên cùng tập dữ liệu. Đặc biệt, hãy đo cả **chi phí ghi** lẫn **chi phí đọc sau khi ghi**, vì giảm cấp phát khi cập nhật có thể khiến phép duyệt về sau chậm đi.

## 11. Các sai lầm cần tránh

### Sao chép ở mọi lớp vì “an toàn hơn”

Khi một snapshot đã có hợp đồng bất biến phù hợp, các hàm nội bộ có thể dùng lại chính phiên bản đó. Sao chép ở mọi tầng dễ tạo công việc lặp lại mà không tăng bảo đảm cần thiết.

### Chỉ bọc unmodifiable view nhưng gọi đó là snapshot

View vẫn có thể nhìn thấy thay đổi từ nguồn. Khi chức năng cần lịch sử hoặc báo cáo tại một thời điểm, cần snapshot và xử lý trạng thái phần tử lồng nhau phù hợp.

### Giữ tham chiếu đến đối tượng có thể sửa bên trong bản sao

Bộ sưu tập không sửa được chỉ bảo vệ cấu trúc bên ngoài. Một **List<StringBuilder>** vẫn có thể quan sát thay đổi trên từng **StringBuilder**.

### Tối ưu bằng thay đổi tại chỗ mà không định nghĩa quyền sở hữu

Cập nhật tại chỗ có thể ít cấp phát, nhưng nếu các module cùng sửa dữ liệu thì chi phí kiểm tra, đồng bộ và xử lý lỗi có thể vượt xa lợi ích. Hãy định nghĩa ai được ghi, khi nào được ghi và khi nào trạng thái được công bố.

### Chỉ đo số phép cấp phát

Ít đối tượng hơn không luôn đồng nghĩa nhanh hơn. Bố trí dữ liệu theo nhiều con trỏ có thể gây cache miss; sao chép mảng liên tục có thể rẻ hơn một chuỗi truy cập rời rạc.

### Đổi sang persistent collection vì nghĩ sẽ tự tối ưu SIMD

Chia sẻ cấu trúc giúp giữ nhiều phiên bản nhưng có thể thêm độ sâu và con trỏ. Với các phép tính số trên khối dữ liệu lớn, mảng đồng nhất thường đáng để xem xét. Đây là hai mục tiêu tối ưu khác nhau.

## 12. Bài tập vận dụng

### Bài 1. Tính xu hướng chi phí

Một chương trình khởi đầu với danh sách rỗng và thêm lần lượt **n** phần tử. Sau mỗi lần thêm, chương trình sao chép toàn bộ danh sách để tạo phiên bản không sửa được. Hãy xác định bậc tăng trưởng tổng số tham chiếu được sao chép. Nếu chỉ cần phiên bản cuối, bạn sẽ sửa thiết kế thế nào?

**Gợi ý:** Tổng công việc tỉ lệ với **1 + 2 + ... + (n − 1) = O(n²)**. Có thể xây dựng trong một danh sách thuộc sở hữu riêng rồi chụp một lần, thường giảm xuống **O(n)** cho cả quá trình.

### Bài 2. Tìm alias bị rò rỉ

~~~java
record Catalog(List<StringBuilder> labels) {}

List<StringBuilder> input = new ArrayList<>();
input.add(new StringBuilder("A"));
Catalog catalog = new Catalog(List.copyOf(input));

input.get(0).append(" mới");
~~~

Sau thao tác cuối, giá trị quan sát từ **catalog.labels().get(0)** có thay đổi không? Vì sao? Hãy đề xuất kiểu phần tử hoặc phép chuyển đổi để bảo đảm nhãn trong catalog ổn định.

**Gợi ý:** Có, vì **List.copyOf** không sao chép **StringBuilder**. Chuyển từng nhãn thành **String** bất biến rồi mới tạo snapshot:

~~~java
List<String> stableLabels = input.stream()
    .map(StringBuilder::toString)
    .toList();
~~~

### Bài 3. Chọn chiến lược cho hai hệ thống

Hệ thống A lưu danh sách vài chục listener, được gọi hàng nghìn lần mỗi giây nhưng chỉ thêm/xóa vài lần mỗi ngày. Hệ thống B xử lý vị trí của hai triệu thực thể ở mỗi khung hình, đồng thời cung cấp trạng thái đã hoàn tất cho một luồng hiển thị.

Hãy giải thích vì sao dùng cùng một chiến lược sao chép toàn bộ sau mỗi lần sửa không hợp lý cho cả A và B.

**Gợi ý:** A có thể phù hợp với copy-on-write vì ghi rất ít, đọc nhiều. B nên xem xét mảng dữ liệu theo pha, quản lý quyền sở hữu và bộ đệm kép hoặc snapshot theo ranh giới khung hình. Cần đánh giá giới hạn bộ nhớ và cách đồng bộ với luồng hiển thị.

### Bài 4. Thiết kế API tính hóa đơn

Một hàm nhận danh sách các dòng hàng có thể sửa, tính tiền rồi lưu kết quả. Hãy thiết kế ranh giới đầu vào sao cho hàm luôn tính trên một phiên bản ổn định. Mô tả trường hợp bản sao cấu trúc là đủ và trường hợp cần sao chép/chuẩn hóa các phần tử lồng nhau.

**Gợi ý:** Xác thực đầu vào, tạo các bản ghi dòng hàng chỉ chứa giá trị bất biến, chụp danh sách tại ranh giới và truyền dữ liệu đã chốt vào hàm tính thuần. Nếu nguồn được cập nhật đồng thời, phải tạo snapshot trong điều kiện đồng bộ thích hợp.

### Bài 5. Chọn chỉ số đo

Một nhóm thay thế danh sách có thể sửa bằng cấu trúc bất biến có chia sẻ cấu trúc. Số byte cấp phát cho mỗi cập nhật giảm nhưng thời gian tạo báo cáo tăng. Hãy đề xuất phép đo và giả thuyết hợp lý.

**Gợi ý:** Đo thêm thời gian duyệt, cache miss nếu công cụ hỗ trợ, số cấp phát, lượng bộ nhớ giữ sống và GC. Giả thuyết có thể là truy cập qua nhiều nút phân tán làm quét tuần tự kém hiệu quả hơn mảng liên tục.

## Tổng kết

**Bất biến giúp thu hẹp phạm vi suy luận**, hạn chế hiệu ứng từ alias và làm rõ ranh giới công bố dữ liệu. **Cấp phát và sao chép** là chi phí cần trả trong một số cách triển khai, nhưng chi phí ấy phụ thuộc mạnh vào số phần tử, tần suất cập nhật, vòng đời phiên bản và bố trí vật lý của dữ liệu.

Một thiết kế lấy dữ liệu làm trung tâm thường đạt cân bằng bằng cách **cho phép thay đổi có kiểm soát trong vùng sở hữu riêng, chốt phiên bản tại ranh giới cần thiết và giữ phép xử lý dựa trên hợp đồng dữ liệu rõ ràng**. Khi phải lưu nhiều phiên bản, hãy cân nhắc chia sẻ cấu trúc; khi xử lý số lượng lớn, hãy cân nhắc mảng liên tục, batch processing, ECS và SIMD. Quyết định cuối cùng cần dựa trên yêu cầu đúng đắn và phép đo với tải công việc thực tế.
