# Độ phức tạp chu trình và số quyết định trong luồng điều khiển

Độ phức tạp chu trình (cyclomatic complexity) là chỉ số mô tả số đường đi độc lập trong luồng điều khiển của một đoạn mã. Chỉ số này thường được dùng để nhận diện hàm có nhiều nhánh rẽ, vòng lặp hoặc điều kiện cần được kiểm thử và bảo trì cẩn thận. Một hàm có nhiều điểm quyết định thường có nhiều cách thực thi khác nhau; người đọc cần hiểu nhiều trường hợp hơn, còn người viết test phải chọn dữ liệu để đi qua các nhánh quan trọng.

Trong kiểm tra chất lượng mã liên tục, complexity giúp nhóm tìm những hàm có luồng điều khiển khó kiểm soát, theo dõi thay đổi sau refactor và phát hiện mã mới làm tăng độ phức tạp. Tuy nhiên, đây là chỉ số cấu trúc, không phải số lỗi, không đo trực tiếp độ khó hiểu của con người và cũng không tự chứng minh rằng test đã bao phủ đầy đủ. Cần hiểu cách tính, phạm vi đo và giới hạn của nó trước khi đặt ngưỡng trong quality profile hoặc quality gate.

## Luồng điều khiển và điểm quyết định

Khi chương trình chạy, luồng điều khiển mô tả thứ tự các câu lệnh được thực thi. Trong một hàm tuần tự đơn giản, các câu lệnh thường chạy từ đầu đến cuối. Khi gặp điều kiện, vòng lặp hoặc cấu trúc rẽ nhánh, chương trình có thể đi theo nhiều hướng khác nhau.

Một điểm quyết định (decision point) là vị trí mà kết quả đánh giá điều kiện làm luồng điều khiển chọn giữa các nhánh. Các cấu trúc thường tạo điểm quyết định gồm:

- `if` và `else if`.
- `while` và `do-while`.
- `for` và vòng lặp điều kiện tương đương.
- Các nhánh của `switch` hoặc cấu trúc lựa chọn tương tự.
- Toán tử điều kiện ba ngôi `?:`.
- Một số biểu thức logic hoặc cấu trúc xử lý ngoại lệ, tùy cách công cụ phân tích mô hình hóa luồng điều khiển.

`else` tự nó không phải một điều kiện mới. Nó biểu diễn nhánh còn lại của một quyết định đã có. Ngược lại, mỗi `else if` đưa thêm một điều kiện cần đánh giá và thường làm tăng số đường đi độc lập.

Ví dụ:

```java
int shippingFee(int orderTotal, boolean isMember) {
    if (orderTotal >= 1_000_000) {
        return 0;
    }

    if (isMember) {
        return 15_000;
    }

    return 30_000;
}
```

Hàm có hai điểm quyết định: điều kiện kiểm tra tổng đơn hàng và điều kiện kiểm tra thành viên. Có ba đường đi độc lập cơ bản:

1. Đơn hàng đạt ngưỡng, trả phí bằng 0.
2. Đơn hàng chưa đạt ngưỡng và khách hàng là thành viên, trả phí 15.000.
3. Đơn hàng chưa đạt ngưỡng và khách hàng không phải thành viên, trả phí 30.000.

Với cấu trúc điều khiển đơn giản này, độ phức tạp chu trình bằng số điểm quyết định cộng một, tức (2 + 1 = 3). Con số 3 không có nghĩa hàm chỉ có ba bộ dữ liệu đầu vào; nó biểu thị ba đường đi độc lập cần được xem xét.

## Định nghĩa độ phức tạp chu trình

Độ phức tạp chu trình được Thomas McCabe đề xuất để lượng hóa cấu trúc luồng điều khiển. Có hai cách diễn giải tương đương thường gặp: đếm số điểm quyết định trong mã có cấu trúc, hoặc tính từ đồ thị luồng điều khiển (control flow graph).

### Cách tính theo điểm quyết định

Với một hàm có luồng điều khiển thông thường và các nhánh nhị phân, công thức đơn giản là:

\[
M = D + 1
\]

Trong đó:

- (M) là độ phức tạp chu trình.
- (D) là số điểm quyết định được tính theo quy ước của công cụ.

Nếu một hàm có bốn điểm quyết định, giá trị complexity theo cách đếm này là 5. Hàm không có điểm quyết định có complexity bằng 1 vì vẫn có ít nhất một đường đi cơ bản từ đầu đến cuối.

Công thức này hữu ích để ước lượng nhanh với `if`, vòng lặp và cấu trúc đơn giản. Với `switch`, toán tử logic ngắn mạch, xử lý ngoại lệ hoặc cấu trúc đặc thù của ngôn ngữ, cách đếm có thể phụ thuộc định nghĩa của analyzer. Không nên tự đếm theo cú pháp rồi cho rằng mọi công cụ sẽ trả cùng kết quả.

### Cách tính bằng đồ thị luồng điều khiển

Đồ thị luồng điều khiển biểu diễn chương trình bằng các nút và cạnh:

- **Nút (node):** một câu lệnh hoặc một khối câu lệnh được xem là một đơn vị trong đồ thị.
- **Cạnh (edge):** một hướng chuyển tiếp có thể xảy ra từ nút này sang nút khác.
- **Thành phần liên thông (connected component):** một phần đồ thị có thể đi tới nhau theo cấu trúc được mô hình hóa.

Công thức tổng quát là:

\[
M = E - N + 2P
\]

Trong đó (E) là số cạnh, (N) là số nút và (P) là số thành phần liên thông. Với đồ thị của một hàm đơn, thường lấy (P = 1), nên:

\[
M = E - N + 2
\]

Mỗi cạnh bổ sung tạo ra một khả năng chuyển tiếp mới; các vòng lặp cũng được phản ánh trong cấu trúc đồ thị. Công thức đồ thị là định nghĩa tổng quát hơn, còn (D + 1) là cách đếm thuận tiện cho các cấu trúc điều khiển có dạng thông thường.

### Minh họa một nhánh điều kiện

```mermaid
flowchart TD
    A[Bắt đầu] --> B{Đơn hàng từ 1 triệu?}
    B -->|Có| C[Phí bằng 0]
    B -->|Không| D{Khách hàng là thành viên?}
    D -->|Có| E[Phí 15.000]
    D -->|Không| F[Phí 30.000]
    C --> G[Kết thúc]
    E --> G
    F --> G
```

Hai nút quyết định tạo ra ba đường đi độc lập từ đầu đến cuối. Khi thiết kế test, nhóm nên có ít nhất một trường hợp đại diện cho mỗi đường đi cơ bản, sau đó bổ sung các giá trị biên và điều kiện nghiệp vụ quan trọng.

## Ví dụ tính complexity từng bước

### Hàm tuần tự không có nhánh

```java
int normalizeScore(int score) {
    return Math.max(0, score);
}
```

Không có điểm quyết định trong luồng điều khiển. Theo công thức đơn giản, (M = 0 + 1 = 1). Hàm có một đường đi cơ bản.

### Hàm có một điều kiện

```java
String classify(int score) {
    if (score >= 50) {
        return "PASS";
    }
    return "FAIL";
}
```

Có một điểm quyết định `if`, vì vậy (M = 1 + 1 = 2). Hai đường đi là điều kiện đúng và điều kiện sai. Nhánh `return "FAIL"` không tạo thêm một quyết định mới.

### Hàm có `if` và `else if`

```java
String grade(int score) {
    if (score >= 90) {
        return "A";
    } else if (score >= 75) {
        return "B";
    } else if (score >= 60) {
        return "C";
    }
    return "D";
}
```

Có ba điểm quyết định: một `if` và hai `else if`. Complexity theo cách đếm cơ bản là (3 + 1 = 4). Bốn đường đi độc lập tương ứng với các khoảng điểm A, B, C và D. Test cần chú ý các ranh giới 90, 75 và 60, vì sai lệch ở toán tử `>=` có thể khiến kết quả phân loại không đúng.

### Hàm có vòng lặp và điều kiện

```java
int countEligible(List<Integer> scores) {
    int count = 0;
    for (int score : scores) {
        if (score >= 50) {
            count++;
        }
    }
    return count;
}
```

Vòng lặp `for` có điều kiện tiếp tục lặp và câu lệnh `if` có một nhánh lựa chọn. Theo cách đếm điểm quyết định thông dụng, có hai điểm quyết định, nên (M = 3). Khi thiết kế test, cần xem danh sách rỗng, danh sách có phần tử đủ điều kiện và danh sách có phần tử không đủ điều kiện. Complexity không yêu cầu liệt kê mọi độ dài danh sách; nó mô tả các nhánh độc lập trong cấu trúc hàm.

### Hàm có nhiều điều kiện lồng nhau

```java
boolean canRefund(Order order, User user) {
    if (order == null) {
        return false;
    }

    if (order.isPaid()) {
        if (user.isAdmin()) {
            return true;
        }
        if (order.belongsTo(user)) {
            return order.isWithinRefundWindow();
        }
    }

    return false;
}
```

Hàm có bốn điểm quyết định theo cách đếm đơn giản: kiểm tra `order == null`, `order.isPaid()`, `user.isAdmin()` và `order.belongsTo(user)`. Complexity cơ bản là (4 + 1 = 5). Độ phức tạp tăng vì có nhiều nhánh cần hiểu và các nhánh sau phụ thuộc vào kết quả của nhánh trước.

Trong thực tế, người review còn cần xem hợp đồng của `order` và `user`, khả năng null của `user`, điều kiện thời hạn hoàn tiền và quy tắc phân quyền. Complexity không phát hiện tự động tất cả vấn đề nghiệp vụ; nó chỉ giúp chỉ ra cấu trúc có nhiều quyết định cần được kiểm tra.

## Cách công cụ đếm có thể khác nhau

Mặc dù định nghĩa đồ thị luồng điều khiển là nền tảng, analyzer có thể khác nhau ở cách xây dựng đồ thị và đếm cấu trúc ngôn ngữ. Khi đọc báo cáo, cần xem tài liệu của đúng công cụ và phiên bản đang sử dụng.

| Cấu trúc | Điều cần chú ý khi đếm |
|---|---|
| `if/else` | Thông thường một điều kiện `if` thêm một điểm quyết định; `else` là nhánh còn lại, không phải quyết định mới |
| `else if` | Mỗi điều kiện bổ sung thường thêm một điểm quyết định |
| `for`, `while`, `do-while` | Điều kiện lặp tạo nhánh tiếp tục hoặc thoát vòng lặp |
| `switch` | Công cụ có thể tính các nhánh case theo quy tắc riêng; số case và số decision node không nhất thiết được quy đổi giống nhau ở mọi analyzer |
| Toán tử `&&`, `||` | Có short-circuit; một số công cụ tính các điều kiện con riêng, công cụ khác dựa trên decision graph hoặc quy tắc ngôn ngữ |
| Toán tử `?:` | Thường tạo một điểm rẽ nhánh |
| `catch` và exception flow | Có analyzer đưa một số cạnh ngoại lệ vào mô hình, có analyzer không tính chúng theo cùng cách |
| Lambda và biểu thức trong callback | Có thể được đo như một đơn vị thực thi riêng hoặc gắn với phương thức bao quanh tùy công cụ |

Ví dụ, JaCoCo tính complexity từ số nhánh và số điểm quyết định trong bytecode theo công thức nội bộ của công cụ; exception handling không được tính như branch trong counter branch của JaCoCo. Công cụ phân tích mã nguồn khác có thể xây dựng control flow graph theo quy tắc riêng. Vì vậy, khi so sánh complexity giữa hai công cụ, không nên giả định con số hoàn toàn tương đương.

### Điều kiện kết hợp bằng toán tử logic

Xét biểu thức:

```java
if (isActive && hasPermission && isWithinLimit) {
    approve();
}
```

Ở cấp câu lệnh, đây là một `if`. Tuy nhiên, các toán hạng được đánh giá theo short-circuit: nếu `isActive` sai thì hai điều kiện sau có thể không được đánh giá. Một số metric hoặc công cụ kiểm thử điều kiện có thể xem các điều kiện con là những quyết định cần kiểm tra riêng.

Do đó, complexity do analyzer báo có thể khác cách một người đếm thủ công theo số từ khóa `if`. Khi mục tiêu là kiểm tra test, hãy đọc cả branch coverage và yêu cầu kiểm thử điều kiện phù hợp; không dùng một con số complexity để suy ra mọi tổ hợp điều kiện đã được kiểm tra.

## Complexity liên quan đến kiểm thử như thế nào?

Cyclomatic complexity được dùng như một chỉ báo về số đường đi độc lập trong luồng điều khiển. Trong một hàm có cấu trúc phù hợp với mô hình, complexity cung cấp số lượng đường đi cơ bản cần được xem xét để bao phủ các quyết định độc lập.

Nếu hàm có complexity bằng 1, nó không có nhánh rẽ theo cách công cụ đếm. Nếu complexity bằng 6, có sáu đường đi độc lập cơ bản theo mô hình đó. Đây có thể là điểm bắt đầu để thiết kế test path, nhưng không có nghĩa chỉ cần sáu test là đủ cho mọi hành vi.

### Đường đi độc lập không phải mọi tổ hợp đầu vào

Một hàm có nhiều điều kiện có thể có số tổ hợp đầu vào lớn hơn nhiều so với complexity. Ví dụ, ba điều kiện boolean độc lập có thể tạo tám tổ hợp giá trị, trong khi số complexity tùy cách đếm có thể nhỏ hơn. Một số tổ hợp có thể không khả thi do ràng buộc nghiệp vụ hoặc phụ thuộc dữ liệu.

Ngoài các đường đi cơ bản, test vẫn cần xem:

- Giá trị biên và ngưỡng so sánh.
- Đầu vào null, rỗng, sai định dạng hoặc vượt giới hạn.
- Nhánh lỗi và xử lý ngoại lệ.
- Điều kiện kết hợp và short-circuit.
- Trạng thái dữ liệu trước và sau khi thực thi.
- Tương tác với dependency, database hoặc dịch vụ ngoài.

### Complexity cao làm tăng chi phí test và review

Khi một hàm có nhiều điểm quyết định, người viết test cần hiểu nhiều đường xử lý hơn. Người review cũng phải kiểm tra tương tác giữa các điều kiện, thứ tự thực thi và trường hợp một nhánh ngăn nhánh khác chạy.

Điều này không có nghĩa mọi hàm complexity cao đều có lỗi. Nó cho biết hàm có nhiều cấu trúc cần xem xét, nên cần test phù hợp và review cẩn thận hơn. Nếu các nhánh phản ánh nhiều trách nhiệm khác nhau, có thể tách hàm hoặc tách chính sách nghiệp vụ thành các thành phần rõ ràng.

## Complexity cao không đồng nghĩa với mã khó hiểu trong mọi trường hợp

Cyclomatic complexity tập trung vào số đường đi độc lập. Nó không trực tiếp đo tên biến, độ sâu lồng nhau, mức độ trừu tượng, độ dài hàm, coupling hoặc mức độ quen thuộc của người đọc với nghiệp vụ.

Hai hàm có cùng complexity có thể khác nhau đáng kể:

- Một hàm có các điều kiện ngắn, tên biến rõ và mỗi nhánh thực hiện một hành động đơn giản.
- Một hàm khác có nhiều điều kiện lồng nhau, biểu thức boolean dài, nhiều trạng thái thay đổi và xử lý ngoại lệ đan xen.

Hai hàm có cùng số đường đi cơ bản nhưng hàm thứ hai có thể khó đọc và khó sửa hơn. Một số công cụ có thêm Cognitive Complexity để ước lượng mức gián đoạn trong luồng đọc, chẳng hạn do lồng nhau và chuyển hướng điều khiển. Cognitive Complexity là metric khác, không thể thay thế hoặc so sánh trực tiếp với cyclomatic complexity.

Khi review, hãy dùng complexity để tìm vùng cần xem xét, rồi đánh giá thêm cấu trúc, tên gọi, trách nhiệm, coupling, test và ngữ cảnh nghiệp vụ.

## Vì sao complexity cao là tín hiệu cần điều tra?

Complexity cao thường xuất hiện khi một hàm đảm nhận nhiều quy tắc hoặc xử lý nhiều trạng thái. Điều đó có thể dẫn đến:

- Khó nắm được toàn bộ hành vi mà không lần theo nhiều nhánh.
- Khó thiết kế test bao phủ các đường đi và trường hợp biên.
- Tăng nguy cơ một thay đổi ở nhánh này ảnh hưởng nhánh khác.
- Khó review vì người đọc phải giữ nhiều điều kiện trong đầu.
- Dễ tạo duplication khi cùng quy tắc được triển khai ở nhiều nhánh hoặc nhiều hàm.
- Khó cô lập lỗi khi có nhiều điểm thoát, nhiều trạng thái hoặc nhiều xử lý ngoại lệ.

Đây là các nguy cơ có thể xảy ra, không phải quan hệ nhân quả tuyệt đối. Complexity cao nên được xem là dấu hiệu để điều tra chứ không phải bằng chứng rằng mã chắc chắn có lỗi.

## Cách đọc complexity trong báo cáo chất lượng

Khi analyzer báo complexity, cần xem metric ở đúng cấp độ và phạm vi:

1. **Giá trị của hàm hoặc phương thức:** tìm hàm nào có nhiều điểm quyết định nhất.
2. **Phân bố theo lớp và module:** xác định độ phức tạp tập trung ở đâu thay vì chỉ xem tổng dự án.
3. **Mã mới và mã cũ:** biết complexity tăng do PR hiện tại hay đã tồn tại từ trước.
4. **Xu hướng theo thời gian:** kiểm tra refactor có làm giảm complexity mà vẫn giữ hành vi không.
5. **Ngưỡng của công cụ:** hiểu metric đang đếm theo quy tắc nào và ngưỡng được cấu hình ở đâu.
6. **Mức độ quan trọng của chức năng:** hàm trong luồng thanh toán, xác thực hoặc phân quyền có thể cần review kỹ hơn hàm tiện ích ít rủi ro.

Không nên chỉ nhìn tổng complexity toàn repository. Tổng số có thể tăng đơn giản vì dự án có thêm nhiều chức năng; trung bình có thể che một hàm rất phức tạp; còn số lượng hàm vượt ngưỡng có thể cho biết rõ hơn các điểm nóng cần xử lý.

### Ví dụ cách đọc báo cáo

Giả sử một PR thêm hai phương thức:

| Phương thức | Complexity trước PR | Complexity sau PR | Diễn giải |
|---|---:|---:|---|
| `calculateTax` | 4 | 9 | Tăng 5 điểm; cần xem các nhánh thuế có thể tách theo quy tắc hoặc chiến lược riêng không |
| `formatReceipt` | 2 | 2 | Không thay đổi; vẫn cần review nếu logic định dạng có yêu cầu đặc biệt |

Nhóm nên tập trung vào `calculateTax`, xem từng điều kiện theo loại thuế, vùng áp dụng và ngoại lệ. Nếu các nhánh đại diện cho chính sách riêng, có thể tách thành các hàm hoặc strategy có tên rõ ràng. Nếu các điều kiện chỉ là kiểm tra dữ liệu đơn giản, có thể cải thiện bằng guard clause và tách phần tính toán. Không nên tách hàm chỉ để làm con số giảm nếu luồng mới khiến người đọc khó theo dõi hơn.

## Chọn ngưỡng complexity có cơ sở

Không có một ngưỡng complexity duy nhất phù hợp với mọi ngôn ngữ, framework và dự án. Công cụ có thể cảnh báo ở một mức, còn tổ chức có thể đặt ngưỡng khác cho quality profile hoặc quality gate.

Khi chọn ngưỡng, nên xem:

- Phân bố complexity hiện tại theo hàm và module.
- Ngôn ngữ và cách analyzer đếm cấu trúc đặc thù.
- Mức độ quan trọng của chức năng và rủi ro nghiệp vụ.
- Khả năng test, mức độ thay đổi và lịch sử lỗi.
- Chi phí refactor và nguy cơ tạo hồi quy.
- Mục tiêu cho mã mới so với chính sách quản lý mã cũ.

Ví dụ, nhóm có thể dùng một ngưỡng cảnh báo để yêu cầu review bổ sung khi phương thức vượt một mức nhất định, và một ngưỡng cao hơn để tạo issue nghiêm trọng hơn. Các con số phải được chọn sau khi xem dữ liệu dự án và thử nghiệm trên các module đại diện; không nên sao chép một ngưỡng từ dự án khác mà không kiểm chứng.

### Dùng quality gate cho mã mới

Với repository lâu năm, có thể bắt đầu bằng cách ngăn complexity của mã mới vượt ngưỡng đã thống nhất hoặc không cho PR làm tăng complexity của hàm đang thay đổi vượt mức chấp nhận. Cách này giúp không tạo thêm điểm nóng trong khi nhóm lập kế hoạch cải thiện mã cũ.

Gate cần chỉ rõ:

- Metric và đơn vị đo đang dùng.
- Cấp độ áp dụng: function, class, file hay project.
- Phạm vi mã mới và baseline.
- Ngưỡng cảnh báo hoặc điều kiện không đạt.
- Cách xử lý khi metric không áp dụng hoặc thiếu dữ liệu.
- Quy trình ngoại lệ và người phê duyệt.

Không nên chặn PR chỉ vì tổng complexity toàn dự án cao do mã lịch sử, nếu mục tiêu gate là kiểm soát thay đổi hiện tại. Đồng thời, không nên dùng gate mã mới để bỏ qua các vulnerability hoặc bug nghiêm trọng trong mã cũ.

## Cải thiện hàm có complexity cao

Mục tiêu refactor là làm rõ trách nhiệm và giảm số quyết định cần xử lý trong cùng một đơn vị mã, đồng thời giữ nguyên hành vi được yêu cầu. Không phải cứ chia một hàm thành nhiều hàm nhỏ là complexity tổng thể sẽ giảm; metric có thể chỉ được phân bổ sang các phương thức khác.

### Dùng guard clause để làm rõ điều kiện thoát

Guard clause xử lý sớm các điều kiện không hợp lệ hoặc trường hợp đặc biệt, giúp giảm lồng nhau. Ví dụ:

```java
boolean canRefund(Order order, User user) {
    if (order == null || user == null) {
        return false;
    }

    if (!order.isPaid()) {
        return false;
    }

    if (user.isAdmin()) {
        return true;
    }

    return order.belongsTo(user) && order.isWithinRefundWindow();
}
```

Guard clause có thể giúp luồng đọc tuyến tính hơn, nhưng số điều kiện logic vẫn tồn tại. Vì vậy, complexity không nhất thiết giảm đáng kể. Giá trị chính là làm rõ các trường hợp loại trừ và giảm mức lồng nhau.

### Tách trách nhiệm theo quy tắc nghiệp vụ

Nếu một hàm xử lý nhiều chính sách, có thể tách từng chính sách thành phương thức hoặc thành phần riêng với tên thể hiện ý nghĩa. Ví dụ, quy tắc hoàn tiền cho quản trị viên, khách hàng thường và đơn hàng quá hạn có thể được tách thành các hàm nhỏ.

Việc tách chỉ hữu ích khi ranh giới mới có ý nghĩa nghiệp vụ, dễ kiểm thử và không làm luồng gọi trở nên khó hiểu. Nếu tạo nhiều phương thức chỉ chuyển tiếp tham số mà không làm rõ trách nhiệm, code có thể dài hơn mà không dễ bảo trì hơn.

### Dùng bảng quyết định khi có nhiều tổ hợp quy tắc

Khi logic gồm nhiều điều kiện kết hợp, bảng quyết định có thể giúp nhóm nhìn rõ tổ hợp đầu vào và kết quả mong đợi trước khi viết mã. Sau đó, có thể triển khai bằng cấu trúc rõ ràng như strategy, rule object hoặc map theo trạng thái nếu phù hợp.

Không nên chuyển mọi `if` thành cấu hình hoặc polymorphism một cách máy móc. Chọn cách biểu diễn đơn giản nhất giúp người đọc hiểu quy tắc và test được các trường hợp quan trọng.

### Giảm trùng lặp nhưng giữ ranh giới đúng

Nếu nhiều nhánh thực hiện cùng một đoạn xử lý, có thể trích xuất phần chung. Tuy nhiên, hai nhánh giống cú pháp chưa chắc cùng ý nghĩa nghiệp vụ. Chỉ hợp nhất khi chúng thực sự chia sẻ một quy tắc và có cùng lý do thay đổi.

## Bảo vệ hành vi khi refactor

Trước khi thay đổi hàm phức tạp, cần có bằng chứng về hành vi hiện tại và hành vi mong đợi. Test giúp phát hiện hồi quy khi các nhánh được di chuyển hoặc tách thành phương thức khác.

Một trình tự thực tế:

1. Đọc hàm và liệt kê các điểm quyết định, điều kiện đầu vào và điểm thoát.
2. Xác định các quy tắc nghiệp vụ mà từng nhánh đại diện.
3. Viết hoặc bổ sung test cho các đường đi độc lập và các giá trị biên quan trọng.
4. Refactor từng bước nhỏ, giữ thay đổi có thể review.
5. Chạy lại test và phân tích coverage để xem các nhánh có được thực thi.
6. So sánh complexity trước và sau ở cùng cấp độ đo.
7. Review cấu trúc mới, tên gọi, coupling và khả năng hiểu của luồng gọi.

Nếu complexity giảm nhưng branch coverage giảm hoặc test quan trọng bị xóa, không thể kết luận refactor đã cải thiện chất lượng. Tương tự, complexity tăng đôi chút có thể là hợp lý nếu mã mới biểu diễn rõ một quy tắc nghiệp vụ bắt buộc và có test phù hợp.

## Liên hệ complexity với coverage và các chỉ số khác

Complexity, coverage và duplication cung cấp những góc nhìn khác nhau:

| Chỉ số | Nó cho biết | Nó không chứng minh |
|---|---|---|
| Cyclomatic complexity | Số đường đi độc lập theo mô hình luồng điều khiển | Mã chắc chắn khó hiểu hoặc có lỗi |
| Branch coverage | Tỷ lệ nhánh được thực thi trong test | Assertion đúng hoặc mọi tổ hợp đầu vào đã được kiểm tra |
| Line coverage | Tỷ lệ dòng được thực thi | Mọi nhánh trên dòng hoặc mọi hành vi đã được xác minh |
| Duplication | Mức độ lặp lại theo thuật toán của công cụ | Các đoạn giống nhau chắc chắn nên hợp nhất |

Một hàm complexity cao nhưng branch coverage thấp có thể cần thêm test cho các nhánh chưa chạy. Một hàm complexity cao và branch coverage cao vẫn có thể khó bảo trì vì quá nhiều trách nhiệm hoặc điều kiện lồng nhau. Một hàm complexity thấp nhưng duplication cao có thể đang lặp lại cùng quy tắc ở nhiều nơi.

Đọc kết hợp các metric giúp xác định hành động phù hợp: bổ sung test, refactor cấu trúc, loại bỏ logic trùng lặp hoặc điều tra lỗi. Không nên gộp tất cả thành một điểm chất lượng duy nhất mà không giữ lại dữ liệu chi tiết.

## Những sai lầm thường gặp khi sử dụng complexity

- **Coi complexity là số lỗi:** complexity cao là tín hiệu cấu trúc, không phải bug đã xác nhận.
- **Đếm mọi từ khóa theo cảm tính:** cách tính `switch`, short-circuit và exception flow có thể khác giữa công cụ.
- **Cho rằng complexity bằng số test cần viết:** số đường đi độc lập không bao phủ mọi tổ hợp đầu vào và yêu cầu nghiệp vụ.
- **Chỉ xem tổng complexity dự án:** tổng số che khuất hàm hoặc module là điểm nóng.
- **Chỉ tối ưu để đạt ngưỡng:** chia hàm máy móc có thể làm cấu trúc tổng thể khó theo dõi hơn.
- **Nhầm cyclomatic với cognitive complexity:** hai metric có mục tiêu và cách tính khác nhau.
- **Bỏ qua mã cũ vì gate chỉ kiểm tra mã mới:** điểm nóng lịch sử vẫn có thể ảnh hưởng chức năng và rủi ro.
- **Không kiểm tra test sau refactor:** con số giảm không chứng minh hành vi được giữ nguyên.
- **So sánh số liệu giữa các analyzer mà không xem định nghĩa:** cùng tên metric không bảo đảm cách tính giống nhau.
- **Dùng một ngưỡng cho mọi loại hàm:** mức phù hợp phụ thuộc ngôn ngữ, chức năng và rủi ro.

## Quy trình dùng complexity trong kiểm tra liên tục

Nhóm có thể đưa complexity vào quy trình commit, PR và CI theo các bước sau:

1. **Chọn analyzer và định nghĩa metric:** ghi rõ công cụ, phiên bản và cách đếm.
2. **Đo baseline:** lấy phân bố complexity theo hàm, lớp và module; xác định các điểm nóng hiện tại.
3. **Chọn ngưỡng thử nghiệm:** dùng dữ liệu dự án để xác định mức cần cảnh báo hoặc review thêm.
4. **Tập trung vào mã mới:** hiển thị hàm có complexity tăng trong PR và đánh giá tác động của thay đổi.
5. **Kết hợp coverage:** kiểm tra nhánh quan trọng có test và xem các nhánh chưa được thực thi.
6. **Triage theo ngữ cảnh:** ưu tiên hàm trong luồng nghiệp vụ quan trọng, có lịch sử lỗi hoặc thường xuyên thay đổi.
7. **Refactor có kiểm soát:** tách trách nhiệm, làm rõ điều kiện và giữ test hồi quy.
8. **Đo lại và review:** so sánh metric trước/sau, xác minh hành vi và đánh giá cấu trúc mới.
9. **Theo dõi xu hướng:** kiểm tra số hàm vượt ngưỡng, phân bố theo module và các thay đổi trong quality profile.

## Checklist đọc và xử lý complexity

- [ ] Đã xác định analyzer, phiên bản và định nghĩa complexity đang dùng.
- [ ] Đã xem complexity ở cấp hàm/phương thức thay vì chỉ nhìn tổng dự án.
- [ ] Đã liệt kê các điểm quyết định và nhánh chính.
- [ ] Đã xem các điều kiện lồng nhau, short-circuit, vòng lặp và xử lý ngoại lệ.
- [ ] Đã xác định hàm thuộc mã mới hay mã tồn đọng.
- [ ] Đã xem mức độ quan trọng, tần suất thay đổi và lịch sử lỗi của khu vực.
- [ ] Đã kiểm tra branch coverage và các trường hợp biên liên quan.
- [ ] Có test bảo vệ hành vi trước khi refactor.
- [ ] Refactor làm rõ trách nhiệm và tên gọi, không chỉ nhằm giảm con số.
- [ ] Đã chạy lại test, phân tích và review cấu trúc sau thay đổi.
- [ ] Ngưỡng quality gate có căn cứ và phù hợp với phạm vi đo.

## Kết luận

Độ phức tạp chu trình mô tả số đường đi độc lập trong luồng điều khiển. Với cấu trúc thông thường, có thể ước lượng bằng số điểm quyết định cộng một; định nghĩa tổng quát được tính từ đồ thị luồng điều khiển theo công thức (M = E - N + 2P). Chỉ số này giúp tìm hàm có nhiều nhánh cần kiểm thử và review, nhưng không đại diện đầy đủ cho khả năng đọc hiểu hoặc chất lượng test. Cách đếm cấu trúc đặc thù phụ thuộc analyzer, nên cần dùng đúng định nghĩa của công cụ, xem metric ở cấp hàm và kết hợp branch coverage, bối cảnh nghiệp vụ cùng review. Khi đưa complexity vào CI, hãy bảo vệ mã mới bằng ngưỡng có cơ sở và cải thiện điểm nóng cũ qua refactor nhỏ, có test và có bằng chứng trước/sau.
