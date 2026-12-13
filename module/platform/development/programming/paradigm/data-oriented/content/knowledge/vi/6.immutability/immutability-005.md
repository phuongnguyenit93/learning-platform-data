# Bộ sưu tập không sửa được khác gì bản sao bất biến?

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **bộ sưu tập không sửa được (unmodifiable collection)** với **bản sao bất biến (immutable snapshot)** qua khả năng quan sát những thay đổi từ dữ liệu gốc.
- Giải thích vì sao một bộ sưu tập không cho gọi thao tác sửa vẫn có thể thay đổi nội dung theo thời gian.
- Nhận biết khác biệt giữa **không sửa cấu trúc bộ sưu tập** và **bất biến của các phần tử bên trong**.
- Dùng các API Java như **Collections.unmodifiableList**, **List.copyOf** và **List.of** đúng ngữ nghĩa.
- Chọn cách bảo vệ dữ liệu ở ranh giới hàm hoặc mô-đun để giảm trạng thái biến đổi, tách dữ liệu khỏi xử lý và cân nhắc chi phí bộ nhớ.

Bài sử dụng Java 17 trở lên để minh họa vì các API bộ sưu tập của Java làm rõ sự khác biệt này. Nguyên tắc về quyền sở hữu, alias, snapshot và sao chép nông cũng áp dụng cho nhiều ngôn ngữ khác.

## 1. Tình huống: cùng là “không cho sửa” nhưng dữ liệu vẫn đổi

Giả sử một dịch vụ giữ danh sách tên sản phẩm và cung cấp danh sách đó cho các bộ phận khác đọc. Ta muốn bên nhận không được thêm, xóa hoặc sửa trực tiếp danh sách. Có hai kỳ vọng khác nhau:

1. **Chỉ đọc dữ liệu hiện tại:** bên nhận thấy danh sách luôn phản ánh trạng thái mới nhất do dịch vụ cập nhật, nhưng không được tự cập nhật qua tham chiếu của mình.
2. **Giữ nguyên dữ liệu tại một thời điểm:** bên nhận thấy danh sách như lúc được cung cấp, kể cả khi dịch vụ thay đổi danh sách gốc về sau.

Kỳ vọng thứ nhất thường được đáp ứng bằng **lớp bọc không cho sửa (unmodifiable view)**. Kỳ vọng thứ hai cần một **bản chụp trạng thái (snapshot)** có cấu trúc không thể sửa qua tham chiếu được trả về.

Hai lựa chọn có thể đều từ chối thao tác thêm hoặc xóa nhưng lại khác nhau về điều quan trọng hơn: **cùng một tham chiếu đó có thể quan sát nội dung thay đổi sau này hay không**.

### Ví dụ quyết định

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.set(0, "C");
source.add("D");

System.out.println(view);     // [C, B, D]
System.out.println(snapshot); // [A, B]

// Cả hai lời gọi dưới đây đều ném UnsupportedOperationException:
// view.add("E");
// snapshot.add("E");
~~~

Điểm mấu chốt: **việc gọi phương thức sửa bị chặn ở cả hai danh sách không đủ để kết luận dữ liệu bất biến**. Danh sách **view** vẫn cho thấy thay đổi từ **source**; danh sách **snapshot** giữ tập phần tử và thứ tự ở thời điểm lấy bản sao.

## 2. Ba khái niệm cần tách rõ

### 2.1. Bộ sưu tập không sửa được: hạn chế thao tác qua một đường truy cập

Một unmodifiable collection từ chối các thao tác sửa thông qua API của chính nó, chẳng hạn thêm, xóa, thay phần tử hoặc xóa toàn bộ. Trong Java, những thao tác này thường ném **UnsupportedOperationException**.

Nếu đó là một **view**, nó chỉ bọc một bộ sưu tập nền (backing collection). Bộ sưu tập nền có thể tiếp tục được sửa qua tham chiếu khác. Khi đó, view phản ánh sự thay đổi ấy.

~~~java
List<Integer> numbers = new ArrayList<>(List.of(10, 20));
List<Integer> readOnlyView = Collections.unmodifiableList(numbers);

numbers.set(0, 99);

System.out.println(readOnlyView.get(0)); // 99
~~~

Lớp bọc bảo vệ **quyền thao tác qua tham chiếu view**, không khóa bộ sưu tập gốc. Nếu người gọi hoặc một phần khác của hệ thống vẫn nắm **numbers**, nội dung view không được bảo đảm giữ nguyên.

### 2.2. Bản sao bất biến: giữ cấu trúc ở thời điểm chụp

Trong ngữ cảnh bài này, **bản sao bất biến** là bộ sưu tập:

- Lưu lại các phần tử và thứ tự (với danh sách) tại thời điểm tạo bản sao.
- Không cho người nhận sửa cấu trúc của kết quả.
- Không phản ánh các thay đổi cấu trúc được thực hiện về sau trên bộ sưu tập nguồn.

Java cung cấp **List.copyOf**, **Set.copyOf** và **Map.copyOf** để tạo các bộ sưu tập không sửa được từ nội dung đầu vào. Chẳng hạn:

~~~java
List<String> names = new ArrayList<>(List.of("Lan", "Minh"));
List<String> saved = List.copyOf(names);

names.clear();
System.out.println(saved); // [Lan, Minh]
~~~

Ở cấp **cấu trúc danh sách**, nội dung của **saved** đã ổn định. Tuy nhiên, cần lưu ý: API không nhất thiết phải cấp phát một đối tượng mới trong mọi trường hợp. Ví dụ, khi đầu vào đã là bộ sưu tập không sửa được thích hợp, việc tái sử dụng cấu trúc có thể hợp lệ. Điều ta dựa vào là **ngữ nghĩa snapshot**, không phải cam kết về địa chỉ bộ nhớ mới.

### 2.3. Bất biến sâu: các phần tử lồng bên trong cũng không đổi

Một bản sao danh sách thường chỉ sao chép **cấu trúc chứa các tham chiếu đến phần tử**. Nó không tự động tạo bản sao độc lập cho từng đối tượng phần tử.

~~~java
List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("mới"));

List<StringBuilder> snapshot = List.copyOf(source);

source.get(0).append(" cập nhật");
System.out.println(snapshot.get(0)); // mới cập nhật
~~~

Không ai sửa cấu trúc **snapshot**; chính đối tượng **StringBuilder** được cả hai danh sách tham chiếu tới đã thay đổi.

Vì vậy cần phân biệt:

- **Không sửa được:** không thể sửa bộ sưu tập qua tham chiếu được cung cấp.
- **Bản sao bất biến về cấu trúc:** không thể sửa bộ sưu tập trả về, và sửa nguồn về sau không làm đổi tập phần tử hay thứ tự của nó.
- **Bất biến của toàn bộ đồ thị dữ liệu:** bộ sưu tập và mọi dữ liệu có thể quan sát từ các phần tử cũng giữ nguyên; điều này cần các phần tử bất biến hoặc chiến lược sao chép và đóng gói phù hợp.

Trong tài liệu kỹ thuật, từ “immutable” đôi khi được dùng theo nghĩa bất biến cấu trúc, đôi khi theo nghĩa bất biến sâu. Hãy nêu rõ mức bảo đảm thay vì chỉ dựa vào nhãn gọi.

## 3. So sánh trực tiếp

| Tiêu chí | Unmodifiable view | Bản sao bất biến về cấu trúc |
|---|---|---|
| Có gọi sửa trực tiếp qua kết quả được không? | Không | Không |
| Bộ sưu tập nguồn đổi sau đó thì kết quả có đổi theo không? | Có thể, vì chia sẻ bộ sưu tập nền | Không, đối với cấu trúc đã chụp |
| Có chia sẻ tham chiếu tới phần tử không? | Thường có | Thường có |
| Có tự làm phần tử bên trong bất biến không? | Không | Không |
| Mục đích điển hình | Cung cấp cửa sổ chỉ đọc lên dữ liệu đang sống | Truyền trạng thái cố định sang bước xử lý khác |
| Chi phí tạo ban đầu | Thường rất nhỏ vì tạo lớp bọc | Thường tỷ lệ với số phần tử cần sao chép |
| Nguy cơ chính | Thay đổi bên ngoài làm kết quả quan sát được đổi | Sao chép nông làm phần tử vẫn đổi; tốn bộ nhớ và thời gian |

Chi phí nêu trên là xu hướng thông thường, không phải độ phức tạp được cam kết cho mọi thư viện hoặc mọi đầu vào. **List.copyOf** có thể tận dụng lại bộ sưu tập đầu vào trong các trường hợp được phép, còn bộ sưu tập có cấu trúc đặc biệt có thể có chi phí khác.

Một cách để hình dung quan hệ tham chiếu:

~~~text
Ban đầu:
  source -----> [ A | B ] <----- unmodifiable view
                      |
  snapshot --> [ A | B ]       (cấu trúc riêng về mặt ngữ nghĩa)

Sau khi source thêm C:
  source -----> [ A | B | C ] <----- unmodifiable view

  snapshot --> [ A | B ]       (không nhận C)

Lưu ý: A, B có thể vẫn là cùng đối tượng được cả hai phía tham chiếu.
~~~

## 4. Vì sao “chỉ đọc” chưa đủ bảo đảm bất biến?

Trong lập trình, **alias** là những tham chiếu khác nhau cùng trỏ đến một đối tượng. Tác dụng phụ phát sinh khi một nơi sửa đối tượng còn nơi khác vẫn đang đọc đối tượng ấy.

Giả sử một hàm nhận view rồi thực hiện hai phép tính:

~~~java
List<Integer> shared = new ArrayList<>(List.of(1, 2, 3));
List<Integer> view = Collections.unmodifiableList(shared);

int sizeBefore = view.size(); // 3
shared.add(4);
int sizeAfter = view.size();  // 4
~~~

Việc **view** không cho gọi **add** không có nghĩa mọi lần đọc **view** trong cùng một chuỗi xử lý sẽ thấy cùng một trạng thái. Bản chất là view và nguồn cùng quan sát một cấu trúc đang thay đổi.

Trong luồng xử lý đồng thời, vấn đề còn khó hơn: việc chỉ bọc bằng **Collections.unmodifiableList** không cung cấp đồng bộ hóa, nhất quán của một lần duyệt hoặc an toàn luồng. Một luồng khác có thể sửa nguồn trong lúc luồng hiện tại đọc, dẫn đến kết quả không nhất quán hoặc ngoại lệ khi duyệt, tùy cấu trúc và cách truy cập.

**DOP** hướng tới việc biểu diễn dữ liệu và hợp đồng rõ ràng, giảm trạng thái biến đổi không kiểm soát và tách xử lý khỏi mô hình dữ liệu. Một snapshot ổn định thường giúp các hàm tính toán dựa trên cùng một phiên bản đầu vào dễ suy luận hơn. Nhưng nếu nghiệp vụ thực sự cần xem dữ liệu đang được cập nhật liên tục, view vẫn có giá trị khi hợp đồng nói rõ tính “sống” của nó.

## 5. Cách tạo bộ sưu tập trong Java và ý nghĩa của từng cách

### 5.1. Collections.unmodifiableList: view không cho sửa

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> liveView = Collections.unmodifiableList(source);

source.add("beta");
System.out.println(liveView); // [alpha, beta]
~~~

**liveView** là một cửa sổ chỉ đọc. Những người giữ được tham chiếu tới **source** vẫn có thể thay đổi nội dung.

### 5.2. new ArrayList: bản sao có thể sửa

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> mutableCopy = new ArrayList<>(source);

source.add("beta");
mutableCopy.add("gamma");

System.out.println(source);      // [alpha, beta]
System.out.println(mutableCopy); // [alpha, gamma]
~~~

**mutableCopy** không phản ánh các thay đổi cấu trúc về sau của **source**, nhưng chính nó vẫn có thể được sửa. “Đã sao chép” không đồng nghĩa với “bất biến”.

### 5.3. Collections.unmodifiableList(new ArrayList<>(...)): snapshot qua lớp bọc

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> snapshot =
    Collections.unmodifiableList(new ArrayList<>(source));

source.add("beta");
System.out.println(snapshot); // [alpha]
~~~

Đây cũng là một cách tạo snapshot không cho sửa qua tham chiếu trả về: danh sách nền mới được giữ kín bên trong lớp bọc. Điều kiện là **không làm lộ tham chiếu tới bản sao nền** ở nơi khác, và các phần tử vẫn có thể là đối tượng dùng chung.

### 5.4. List.copyOf: snapshot với API ngắn gọn

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> snapshot = List.copyOf(source);

source.add("beta");
System.out.println(snapshot); // [alpha]
~~~

**List.copyOf** nêu rõ chủ đích tạo kết quả không sửa được và giữ cấu trúc ở thời điểm gọi. Nó thường là lựa chọn gọn cho defensive copy ở ranh giới hàm khi phần tử đã có ngữ nghĩa bất biến phù hợp.

### 5.5. List.of: tạo trực tiếp bộ sưu tập không sửa được

~~~java
List<String> statusCodes = List.of("NEW", "READY", "DONE");
~~~

**List.of** tạo bộ sưu tập không sửa được từ các giá trị được truyền vào. Nó thích hợp cho tập giá trị cố định được xác định ngay khi tạo, thay vì sao chép một bộ sưu tập nguồn.

Các factory **List.of**, **List.copyOf**, **Set.of**, **Set.copyOf**, **Map.of** và **Map.copyOf** trong Java không cho phép phần tử, khóa hoặc giá trị **null** ở những vị trí tương ứng. Một số bộ sưu tập được bọc bằng **Collections.unmodifiableList** có thể chứa **null** nếu danh sách nền chứa **null**. Vì thế, đổi API cũng có thể thay đổi hợp đồng xác thực đầu vào.

## 6. Bản sao bất biến thường là sao chép nông

Giả sử một ánh xạ lưu quyền của người dùng. Giá trị trong ánh xạ lại là danh sách quyền có thể sửa.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> permissions = new ArrayList<>(List.of("read"));
Map<String, List<String>> source = new HashMap<>();
source.put("u-01", permissions);

Map<String, List<String>> outerCopy = Map.copyOf(source);

permissions.add("write");
System.out.println(outerCopy.get("u-01")); // [read, write]
~~~

**Map.copyOf** giữ bộ khóa và các ánh xạ khóa → giá trị tại thời điểm gọi. Tuy nhiên, giá trị ứng với **u-01** vẫn trỏ đến cùng đối tượng danh sách **permissions**; thay đổi danh sách đó được cả hai phía nhìn thấy.

Nếu mọi cấp trong mô hình là cấu trúc có thể thay đổi, cần quyết định cấp nào phải được sao chép để bảo đảm hợp đồng. Ví dụ, để giữ riêng cấu trúc của cả ánh xạ và các danh sách quyền:

~~~java
List<String> permissions = new ArrayList<>(List.of("read"));
Map<String, List<String>> source = new HashMap<>();
source.put("u-01", permissions);

Map<String, List<String>> temporary = new HashMap<>();
source.forEach((userId, rights) ->
    temporary.put(userId, List.copyOf(rights))
);

Map<String, List<String>> snapshot = Map.copyOf(temporary);

permissions.add("write");
System.out.println(snapshot.get("u-01")); // [read]
~~~

Ví dụ này an toàn ở các cấp đã nêu vì khóa và phần tử quyền đều là **String**, vốn bất biến. Nếu giá trị là những đối tượng có thể sửa, ta còn phải thiết kế cách sao chép hoặc chuyển đổi các đối tượng đó.

**Sao chép sâu (deep copy)** không chỉ có nghĩa gọi thêm một phương thức copy. Ta cần xác định phần nào của đồ thị dữ liệu được chia sẻ, phần nào độc lập, cách xử lý chu trình tham chiếu và các đối tượng đặc biệt như kết nối hoặc tài nguyên hệ thống. Trong nhiều hệ thống, chọn kiểu phần tử bất biến ngay từ đầu đơn giản và rõ ràng hơn việc sao chép sâu tùy ý.

## 7. Đóng gói bất biến tại ranh giới dữ liệu

Một tình huống phổ biến là đưa danh sách có thể sửa vào một đối tượng rồi trả nó ra cho các hàm khác. Nếu chỉ gắn nhãn final cho trường, ta không chặn được các thao tác sửa trên chính đối tượng danh sách.

### 7.1. Thiết kế còn rò rỉ trạng thái

~~~java
final class UnsafeOrder {
    private final List<String> skuCodes;

    UnsafeOrder(List<String> skuCodes) {
        this.skuCodes = skuCodes; // giữ alias đến danh sách bên ngoài
    }

    List<String> skuCodes() {
        return Collections.unmodifiableList(skuCodes);
    }
}

List<String> input = new ArrayList<>(List.of("KB-01"));
UnsafeOrder order = new UnsafeOrder(input);

input.add("MS-02");
System.out.println(order.skuCodes()); // [KB-01, MS-02]
~~~

Người đọc kết quả không được gọi **add** trực tiếp, nhưng người tạo đối tượng vẫn có thể sửa dữ liệu thông qua **input**. Hợp đồng dữ liệu của đơn hàng vì thế chưa ổn định.

### 7.2. Chụp dữ liệu khi khởi tạo bản ghi

~~~java
import java.util.ArrayList;
import java.util.List;

record Line(String sku, int quantity, long unitPriceVnd) {
    Line {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Số lượng/đơn giá không hợp lệ");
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

List<Line> draft = new ArrayList<>(
    List.of(new Line("KB-01", 1, 450_000))
);
Order order = new Order("O-01", draft);

draft.clear();
System.out.println(order.lines().size()); // 1

// order.lines().add(new Line("MS-02", 1, 180_000));
// Lời gọi trên sẽ ném UnsupportedOperationException.
~~~

Ví dụ dùng **record** của Java để mô tả dữ liệu. Trong compact constructor, phép gán **lines = List.copyOf(lines)** chuẩn hóa đầu vào trước khi được lưu vào trường của record. Kết quả là:

- Người gọi không sửa được các dòng của đơn hàng qua danh sách trả về.
- Những thay đổi cấu trúc về sau trên **draft** không ảnh hưởng đến **order**.
- **Line** chỉ chứa **String** và giá trị nguyên, nên trong ví dụ này bản thân mỗi dòng không có trạng thái con có thể sửa.
- Việc kiểm tra đầu vào giúp hợp đồng số lượng, đơn giá và mã đơn rõ ràng hơn.

Một kiểu **record** không tự động làm dữ liệu lồng nhau bất biến. Chính bước **List.copyOf** cùng với việc chọn kiểu phần tử đã tạo ra tính chất mong muốn trong ví dụ này.

### 7.3. Cập nhật bằng cách tạo phiên bản mới

Khi cần thêm dòng hàng, ta có thể tạo dữ liệu mới rồi dựng bản ghi mới:

~~~java
List<Line> revisedLines = new ArrayList<>(order.lines());
revisedLines.add(new Line("MS-02", 1, 180_000));

Order revisedOrder = new Order(order.orderId(), revisedLines);

System.out.println(order.lines().size());        // 1
System.out.println(revisedOrder.lines().size()); // 2
~~~

Biến **revisedLines** được phép sửa trong phạm vi xây dựng dữ liệu; khi đi qua ranh giới tạo **Order**, trạng thái được chụp và đóng gói. Đây là một cách thực dụng để giảm số lượng nơi có thể làm thay đổi dữ liệu dùng chung mà vẫn cho phép xây dựng dữ liệu thuận tiện.

Hàm xử lý bên ngoài có thể nhận **Order**, đọc các dòng và trả về kết quả mà không phải biết ai còn nắm danh sách nguồn hoặc khi nào danh sách ấy được cập nhật.

## 8. Khi nào nên chọn view, snapshot hoặc cấu trúc bất biến dài hạn?

### 8.1. Chọn unmodifiable view khi cần dữ liệu đang sống

Ví dụ một thành phần UI chỉ được đọc danh sách tác vụ do một bộ điều khiển duy nhất sở hữu. Nếu mục tiêu là hiển thị thay đổi mới nhất và quyền cập nhật thuộc riêng bộ điều khiển, view có thể phù hợp.

Hợp đồng phải nêu rõ kết quả có thể thay đổi theo thời gian; người sử dụng không được giả định trạng thái đọc ở thời điểm này sẽ giống thời điểm khác. Khi có nhiều luồng truy cập, cần cơ chế đồng bộ phù hợp.

### 8.2. Chọn snapshot khi cần đầu vào ổn định

Ví dụ một hàm tính tổng tiền, tạo báo cáo hoặc gửi dữ liệu tới tác vụ nền cần làm việc trên một phiên bản rõ ràng. Snapshot giúp tránh việc danh sách gốc bị thêm, xóa trong lúc hàm xử lý hoặc sau khi công việc được lên lịch.

Snapshot chỉ ổn định với những phần dữ liệu thực sự bất biến. Nếu nó chứa các đối tượng có thể thay đổi, phải giải quyết tiếp quyền sở hữu và tính bất biến của các phần tử.

### 8.3. Chọn cấu trúc bất biến có chia sẻ cấu trúc khi có nhiều phiên bản

Nếu chương trình thường xuyên tạo phiên bản mới của một tập dữ liệu lớn, việc chép toàn bộ danh sách mỗi lần có thể tốn thời gian và bộ nhớ. Các cấu trúc dữ liệu bền vững (persistent data structures) có thể tái sử dụng những phần không thay đổi giữa các phiên bản, đồng thời bảo đảm phiên bản cũ vẫn giữ nguyên.

Đây là một kỹ thuật khác với unmodifiable view thông thường. Tùy thư viện và kiểu cấu trúc, cập nhật có thể tạo ra một phiên bản mới với **structural sharing** thay vì sao chép toàn bộ. Cần đánh giá chi phí phân bổ, truy cập và bộ nhớ trên tải thực tế; không có cấu trúc nào luôn nhanh nhất.

## 9. Chi phí, tính cục bộ bộ nhớ và xử lý theo lô

Trong Data-Oriented Programming, tính bất biến giúp hợp đồng và luồng biến đổi dữ liệu rõ ràng. Nhưng việc sao chép liên tục cũng có chi phí:

- Một unmodifiable view thường tạo rất nhanh vì chỉ bọc tham chiếu đến bộ sưu tập nền.
- Một snapshot của **n** phần tử thường phải duyệt và lưu **n** tham chiếu, trừ trường hợp cài đặt có thể tái sử dụng cấu trúc.
- Sao chép sâu có thể cần nhiều cấp phát hơn nữa, tùy hình dạng đồ thị dữ liệu.
- Việc tạo snapshot lặp lại cho từng phần tử trong một vòng xử lý lớn có thể tạo áp lực lên bộ cấp phát và bộ thu gom rác.

Nếu xử lý hàng triệu mẫu dữ liệu theo lô, chỉ tạo snapshot tại các ranh giới cần nhất quán có thể hợp lý hơn việc sao chép trong mỗi vòng lặp. Với yêu cầu thông lượng cao, đôi khi cần bố trí dữ liệu thành các mảng đồng nhất liên tiếp thay vì nhiều đối tượng và danh sách lồng nhau, để cải thiện tính cục bộ hoặc hỗ trợ vector hóa/SIMD.

Sự lựa chọn về **quyền sửa dữ liệu** và sự lựa chọn về **bố trí dữ liệu trong bộ nhớ** là hai trục thiết kế khác nhau. Một danh sách không sửa được vẫn có thể chứa các đối tượng phân tán trong bộ nhớ; một mảng tối ưu cho SIMD vẫn có thể được cập nhật có kiểm soát trong một pha xử lý. Vì vậy, không nên coi bất biến tự thân là bảo đảm hiệu năng.

Một mô hình hữu ích trong xử lý theo lô là:

1. Nhận và xác thực dữ liệu đầu vào.
2. Chốt phiên bản hoặc quyền sở hữu dữ liệu cho pha xử lý.
3. Chạy các phép biến đổi trên dữ liệu có hợp đồng rõ ràng.
4. Công bố kết quả như phiên bản mới tại ranh giới phù hợp.

Trong ECS (Entity-Component-System), system có thể đọc component của một pha rồi xuất ra component đã cập nhật cho pha tiếp theo. Tùy yêu cầu về bộ nhớ và hiệu năng, quá trình này có thể dùng bộ đệm kép, cập nhật có kiểm soát hoặc cấu trúc bất biến. Việc thiết kế quyền sở hữu và thời điểm thay đổi quan trọng hơn việc chỉ bọc một danh sách bằng unmodifiable view.

## 10. Những hiểu lầm thường gặp

**Hiểu lầm 1: “Collections.unmodifiableList làm dữ liệu bất biến.”**

Không nhất thiết. Nó chặn thao tác sửa qua view nhưng thay đổi trên danh sách nền vẫn được quan sát qua view.

**Hiểu lầm 2: “List.copyOf là sao chép sâu.”**

Không. Nó bảo đảm cấu trúc bộ sưu tập kết quả không đổi, nhưng thường giữ lại tham chiếu đến các phần tử. Đối tượng phần tử có thể sửa vẫn có thể đổi.

**Hiểu lầm 3: “Chỉ cần khai báo final cho danh sách.”**

**final** ngăn gán lại biến hoặc trường, không ngăn thêm hoặc xóa phần tử trong đối tượng danh sách mà biến đó trỏ tới.

**Hiểu lầm 4: “Dùng bản sao là tự động an toàn khi nhiều luồng chạy đồng thời.”**

Việc sao chép từ một nguồn đang bị sửa đồng thời không tự bảo đảm ảnh chụp nhất quán. Cần đồng bộ hoặc cơ chế chốt phiên bản khi tạo snapshot. Cần bảo đảm cách công bố dữ liệu và trạng thái của các phần tử phù hợp với mô hình bộ nhớ và hợp đồng luồng của hệ thống.

**Hiểu lầm 5: “Không sửa được luôn là lựa chọn hiệu năng tốt nhất.”**

Một snapshot có thể giảm lỗi chia sẻ trạng thái nhưng tăng chi phí sao chép; một view có thể tiết kiệm bộ nhớ nhưng khó duy trì tính nhất quán. Chọn theo yêu cầu, sau đó đo chi phí thực tế.

**Hiểu lầm 6: “List.copyOf chỉ là cách viết khác của new ArrayList.”**

**new ArrayList<>(source)** tạo danh sách mới có thể sửa; **List.copyOf(source)** tạo danh sách không sửa được. Hai lựa chọn khác nhau về hợp đồng với người nhận.

## 11. Checklist thiết kế API

Trước khi trả về hoặc lưu giữ một bộ sưu tập, hãy trả lời:

1. Ai **sở hữu** dữ liệu nguồn và ai được phép sửa?
2. Bên nhận cần một **view cập nhật liên tục** hay một **snapshot tại thời điểm xác định**?
3. Các phần tử có thể thay đổi trạng thái bên trong không?
4. Có những đối tượng lồng nhau hoặc alias nào có thể làm rò rỉ thay đổi?
5. Dữ liệu có được truy cập đồng thời không, và snapshot được chụp nhất quán bằng cách nào?
6. Quy tắc về **null**, phần tử trùng, thứ tự và khóa có phù hợp với API tạo kết quả không?
7. Kích thước bộ sưu tập và tần suất sao chép có làm ảnh hưởng đáng kể đến hiệu năng hay không?

Một hợp đồng tốt có thể viết rõ: “Trả về danh sách không sửa được phản ánh các lần cập nhật của bộ điều khiển” hoặc “Trả về bản chụp có thứ tự, không thay đổi cấu trúc sau khi gọi; các phần tử là giá trị bất biến”. Hai mô tả này dẫn tới các kỳ vọng rất khác nhau.

## 12. Bài tập tự kiểm tra

### Bài 1. Dự đoán kết quả

~~~java
List<Integer> source = new ArrayList<>(List.of(1, 2));
List<Integer> a = Collections.unmodifiableList(source);
List<Integer> b = List.copyOf(source);
List<Integer> c = new ArrayList<>(source);

source.add(3);
c.add(4);
~~~

Hãy cho biết nội dung của **a**, **b** và **c**. Hàm nào trong ba kết quả chấp nhận lời gọi **add** trực tiếp?

**Đáp án:** **a = [1, 2, 3]**, **b = [1, 2]**, **c = [1, 2, 4]**; chỉ **c** chấp nhận **add** trực tiếp.

### Bài 2. Tìm nguyên nhân của trạng thái bất ngờ

Một hàm tạo **List.copyOf(customers)** và trả về cho bộ phận báo cáo. Về sau, báo cáo vẫn thấy tên khách hàng đổi. Bạn nghi ngờ điều gì? Hãy mô tả một thay đổi thiết kế có thể bảo đảm dữ liệu tên trong báo cáo ổn định.

**Gợi ý:** Các phần tử **Customer** có thể là đối tượng còn sửa được và được chia sẻ. Cân nhắc chuyển phần tử sang các bản ghi bất biến chứa dữ liệu cần cho báo cáo, hoặc sao chép những trường cần thiết khi tạo snapshot.

### Bài 3. Thiết kế hợp đồng của bộ nhớ đệm

Một hệ thống có danh sách trạng thái job liên tục thay đổi. Giao diện cần xem trạng thái mới nhất; mô-đun xuất báo cáo phải dùng trạng thái tại thời điểm bắt đầu xuất. Hãy đề xuất một cách cung cấp dữ liệu cho hai thành phần và giải thích khi nào cần đồng bộ.

**Gợi ý:** Giao diện có thể đọc một view hoặc API truy vấn hiện tại; báo cáo cần snapshot nhất quán. Nếu nguồn được nhiều luồng cập nhật, phải đồng bộ hoặc chốt phiên bản khi đọc/chụp.

### Bài 4. Chọn giải pháp theo chi phí

Một phép tính chạy mỗi khung hình trên nhiều triệu phần tử. Toàn bộ dữ liệu nguồn bị sao chép thành danh sách mới trước mọi phép cộng. Hãy đề xuất cách giảm chi phí mà vẫn duy trì quyền sửa dữ liệu rõ ràng.

**Gợi ý:** Định nghĩa pha đọc/ghi hoặc sử dụng bộ đệm theo phiên bản, chỉ chụp dữ liệu ở ranh giới cần thiết; cân nhắc mảng đồng nhất và đo hiệu năng. Tránh thay đổi chính sách đồng bộ chỉ vì muốn bỏ một phép copy.

## Tổng kết

**Bộ sưu tập không sửa được** mô tả những thao tác bị cấm qua một tham chiếu; một **unmodifiable view** vẫn có thể phản ánh thay đổi của nguồn. **Bản sao bất biến về cấu trúc** giữ lại trạng thái bộ sưu tập tại thời điểm chụp và từ chối sửa cấu trúc của kết quả. Cả hai khái niệm đều không tự làm các đối tượng phần tử trở nên bất biến. Trong thiết kế lấy dữ liệu làm trung tâm, hãy chọn theo nhu cầu về tính nhất quán, quyền sở hữu, thời điểm cập nhật và chi phí sao chép; dùng các kiểu dữ liệu và hợp đồng rõ ràng để tách phép biến đổi khỏi trạng thái chia sẻ.
