# Thứ tự duyệt Map và tính ổn định của kết quả

Map là cấu trúc lưu trữ theo cặp key–value. Tuy nhiên, interface `Map` không quy định một thứ tự duyệt chung cho mọi implementation. Khi Spring Data KeyValue sử dụng adapter dựa trên Map, thứ tự kết quả có thể phụ thuộc vào loại Map nền, cách query engine lấy value và việc dữ liệu có thay đổi trong lúc duyệt hay không.

Vì vậy, ứng dụng không nên xem thứ tự phần tử trả về từ một lần truy vấn là thứ tự nghiệp vụ nếu chưa có hợp đồng sắp xếp rõ ràng. Muốn kết quả có thứ tự lặp lại được, hãy xác định tiêu chí sort và thêm một tiêu chí phụ duy nhất để phân biệt các phần tử có cùng giá trị sort.

## Map không có một thứ tự duyệt mặc định

Interface `Map` định nghĩa quan hệ giữa key và value, còn thứ tự duyệt phụ thuộc implementation. Các implementation phổ biến có hành vi khác nhau:

| Implementation | Hành vi duyệt thường gặp | Có nên dùng làm thứ tự nghiệp vụ? |
|---|---|---|
| `HashMap` | Không bảo đảm thứ tự cụ thể | Không |
| `LinkedHashMap` | Giữ thứ tự chèn theo mặc định; có thể cấu hình access-order | Chỉ khi thứ tự chèn/truy cập thực sự là yêu cầu |
| `TreeMap` | Duyệt theo thứ tự key dựa trên natural ordering hoặc comparator | Chỉ khi thứ tự key phù hợp với yêu cầu |
| `ConcurrentHashMap` | Không bảo đảm thứ tự; iterator có tính weakly consistent | Không |

Ví dụ cùng một tập dữ liệu có thể được lưu bằng các implementation khác nhau:

```java
Map<String, String> hashMap = new HashMap<>();
hashMap.put("c", "C");
hashMap.put("a", "A");
hashMap.put("b", "B");

Map<String, String> insertionOrder = new LinkedHashMap<>();
insertionOrder.put("c", "C");
insertionOrder.put("a", "A");
insertionOrder.put("b", "B");

Map<String, String> keyOrder = new TreeMap<>();
keyOrder.put("c", "C");
keyOrder.put("a", "A");
keyOrder.put("b", "B");
```

Với `LinkedHashMap` mặc định, thứ tự duyệt theo thứ tự chèn: `c`, `a`, `b`. Với `TreeMap` dùng thứ tự tự nhiên của chuỗi, thứ tự là `a`, `b`, `c`. Với `HashMap`, không có cam kết rằng thứ tự sẽ giống thứ tự chèn, thứ tự sắp xếp hay giữ nguyên qua các lần chạy.

Không nên dựa vào thứ tự quan sát được khi chạy thử một `HashMap`. Kích thước map, phân bố hash, việc resize, phiên bản JDK hoặc thay đổi dữ liệu có thể làm thứ tự duyệt khác đi. Một kết quả tình cờ ổn định trong vài lần chạy không tạo thành hợp đồng của API.

## LinkedHashMap và TreeMap có ý nghĩa khác nhau

`LinkedHashMap` mặc định duy trì thứ tự chèn. Khi cập nhật value của một key đã tồn tại, entry thường vẫn ở vị trí chèn ban đầu. Nếu xóa entry rồi chèn lại, entry xuất hiện ở vị trí cuối. Do đó, thứ tự này phản ánh lịch sử chèn vào map theo implementation, không nhất thiết phản ánh thời điểm cập nhật gần nhất hoặc thời gian nghiệp vụ của bản ghi.

`LinkedHashMap` cũng có thể được tạo ở chế độ access-order. Trong chế độ này, thao tác truy cập entry có thể làm thay đổi thứ tự duyệt. Cách dùng đó thường phục vụ chính sách như LRU, không phù hợp nếu ứng dụng muốn một danh sách có thứ tự cố định trong khi vẫn đọc dữ liệu.

`TreeMap` sắp xếp theo key, không theo thuộc tính của value. Nếu key là mã sản phẩm, kết quả sẽ theo thứ tự mã sản phẩm; điều đó không có nghĩa sản phẩm được sắp xếp theo giá, thời điểm tạo hoặc mức độ ưu tiên. Comparator của key cần nhất quán và các key phải có thể so sánh theo quy tắc đã chọn.

## MapKeyValueAdapter và thứ tự kết quả

`MapKeyValueAdapter` lưu trữ dữ liệu theo mô hình keyspace và key bằng một cấu trúc Map. Từ đó có thể xác định adapter làm việc với các value trong một keyspace, nhưng không nên suy ra rằng API truy vấn luôn trả về theo thứ tự chèn hoặc theo thứ tự key.

Thứ tự kết quả quan sát được phụ thuộc ít nhất vào:

1. Implementation Map được adapter sử dụng cho keyspace.
2. Cách adapter cung cấp các value cho query engine.
3. Query engine có áp dụng điều kiện sort hay không.
4. Dữ liệu có bị thêm, sửa hoặc xóa trong lúc đọc hay không.

Nếu phiên bản hoặc cấu hình adapter cho phép cung cấp Map nền tùy chỉnh, thứ tự có thể thay đổi theo implementation được cung cấp. Nếu adapter dùng Map mặc định, cần đọc hợp đồng và mã nguồn đúng phiên bản trước khi dựa vào chi tiết triển khai. Không nên lấy thứ tự từ một lần chạy để suy ra bảo đảm chung của Spring Data KeyValue.

Thứ tự duyệt của Map cũng không đồng nghĩa với thứ tự của một truy vấn domain. Query engine có thể lọc các value trước khi trả về kết quả; nếu không có tiêu chí sort được hỗ trợ và áp dụng rõ ràng, thứ tự còn lại không phải thứ tự nghiệp vụ được bảo đảm.

## Thứ tự duyệt, thứ tự sắp xếp và tính ổn định là ba khái niệm khác nhau

- **Thứ tự duyệt (iteration order):** thứ tự implementation Map cung cấp khi lặp qua entry hoặc value.
- **Thứ tự sắp xếp (sort order):** thứ tự được xác định bởi một hoặc nhiều tiêu chí so sánh.
- **Tính ổn định của kết quả (deterministic result order):** cùng một tập dữ liệu và cùng tiêu chí sort sẽ tạo ra cùng thứ tự kết quả.

Một collection có thể được duyệt theo cùng thứ tự trong một lần chạy nhưng đổi thứ tự ở lần chạy sau. Ngược lại, một danh sách được sắp xếp theo tiêu chí rõ ràng có thể cho kết quả lặp lại được nếu dữ liệu và các giá trị sort không thay đổi.

Tính ổn định về thứ tự cũng khác tính nhất quán của snapshot. Một danh sách được sắp xếp không tự bảo đảm tất cả phần tử được đọc tại cùng một thời điểm. Nếu dữ liệu thay đổi trong lúc truy vấn hoặc giữa các trang kết quả, thứ tự vẫn có thể đúng theo comparator nhưng tập phần tử có thể thay đổi.

## Sắp xếp theo thuộc tính nghiệp vụ

Giả sử entity sản phẩm có các thuộc tính `id`, `name`, `price` và `createdAt`. Nếu giao diện cần hiển thị sản phẩm mới nhất trước, tiêu chí phải dựa trên `createdAt`, không dựa trên thứ tự duyệt của Map.

Sau khi lấy danh sách sản phẩm, có thể sắp xếp tường minh:

```java
List<Product> products = loadProducts();

products.sort(
        Comparator.comparing(Product::getCreatedAt)
                .reversed()
                .thenComparing(Product::getId)
);
```

Trong ví dụ này, `createdAt` giảm dần là tiêu chí chính; `id` tăng dần là tiêu chí phụ để phân biệt các sản phẩm có cùng thời điểm tạo. Nếu chỉ sort theo `createdAt`, nhiều sản phẩm có cùng timestamp có thể giữ thứ tự đầu vào khác nhau. Thêm một khóa phụ duy nhất giúp kết quả có thứ tự toàn phần.

Nếu thuộc tính sort có thể là `null`, cần định nghĩa vị trí của giá trị null:

```java
Comparator<Product> byCreatedAt =
        Comparator.comparing(
                Product::getCreatedAt,
                Comparator.nullsLast(Comparator.naturalOrder())
        ).thenComparing(Product::getId);

products.sort(byCreatedAt);
```

Comparator phải phản ánh quy tắc nghiệp vụ. Ví dụ, giá tiền cần so sánh bằng kiểu số thích hợp như `BigDecimal`, ngày giờ cần xác định múi giờ hoặc kiểu thời gian đã chuẩn hóa, còn chuỗi cần xác định quy tắc phân biệt hoa thường và locale nếu chúng ảnh hưởng kết quả.

Nếu query API hoặc backend hỗ trợ sort ở tầng truy vấn, ưu tiên dùng khả năng đó khi phù hợp để tránh tải và sắp xếp lượng dữ liệu lớn trong ứng dụng. Tuy nhiên, phải xác minh adapter thực sự hỗ trợ thuộc tính và hướng sort đang yêu cầu. Nếu không có hỗ trợ, sắp xếp ở ứng dụng chỉ phù hợp khi số lượng dữ liệu đọc vào có giới hạn chấp nhận được.

## Sắp xếp trước khi phân trang

Phân trang cần một thứ tự xác định. Nếu ứng dụng lấy một tập kết quả không có sort rồi cắt thành các trang, cùng một bản ghi có thể xuất hiện ở trang khác nhau giữa các lần gọi.

Quy trình khái quát:

1. Xác định tiêu chí sort nghiệp vụ.
2. Thêm tiêu chí phụ duy nhất, thường là ID.
3. Áp dụng thứ tự sort.
4. Chọn phần tử cho trang cần trả về.

Ví dụ:

```java
List<Product> ordered = loadProducts();
ordered.sort(
        Comparator.comparing(Product::getCreatedAt)
                .thenComparing(Product::getId)
);

int from = Math.min(page * size, ordered.size());
int to = Math.min(from + size, ordered.size());
List<Product> pageItems = ordered.subList(from, to);
```

Ví dụ minh họa thứ tự xử lý; mã thực tế cần kiểm tra `page`, `size` không âm, tránh tràn số khi tính chỉ số và chọn cách trả trang phù hợp với API ứng dụng. Việc tải toàn bộ rồi sort trong bộ nhớ có thể không phù hợp khi tập dữ liệu lớn.

Ngay cả khi có thứ tự toàn phần, offset pagination vẫn có thể dịch chuyển kết quả khi dữ liệu mới được thêm hoặc bị xóa giữa hai lần gọi. Với luồng dữ liệu thay đổi thường xuyên, có thể cân nhắc cursor/keyset pagination dựa trên cặp giá trị sort cuối cùng, chẳng hạn `(createdAt, id)`. Để các trang phản ánh cùng một tập dữ liệu, hệ thống còn cần snapshot, watermark hoặc một quy tắc giới hạn dữ liệu nhất quán.

## Cập nhật đồng thời trong lúc duyệt

Các Map thông thường như `HashMap` và `LinkedHashMap` không hỗ trợ việc nhiều luồng sửa đổi đồng thời mà không có đồng bộ phù hợp. Duyệt một map rồi sửa cấu trúc map từ luồng khác có thể dẫn đến hành vi không mong muốn hoặc `ConcurrentModificationException`. Cơ chế fail-fast chỉ nhằm phát hiện một số sửa đổi cấu trúc; nó không phải bảo đảm đồng bộ hay cơ chế xử lý xung đột.

`ConcurrentHashMap` hỗ trợ truy cập đồng thời tốt hơn, nhưng iterator của nó là weakly consistent: iterator có thể quan sát một phần cập nhật xảy ra trong quá trình duyệt và không đại diện cho snapshot bất biến tại một thời điểm duy nhất. Nó cũng không cam kết thứ tự duyệt.

Do đó, cần tách hai yêu cầu:

- Muốn tránh lỗi cấu trúc khi nhiều luồng truy cập: chọn cấu trúc dữ liệu và cơ chế đồng bộ phù hợp.
- Muốn một kết quả truy vấn ổn định theo snapshot: cần một cơ chế snapshot/transaction hoặc thiết kế đọc phù hợp với backend.

Chỉ dùng một Map thread-safe không tự giải quyết mọi yêu cầu về thứ tự, snapshot hay tính nhất quán nghiệp vụ.

## Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Map luôn duyệt theo thứ tự chèn | Chỉ một số implementation như LinkedHashMap mặc định có hành vi này |
| HashMap giữ thứ tự vì lần chạy thử đang cho kết quả giống nhau | HashMap không bảo đảm thứ tự duyệt |
| TreeMap sắp xếp value | TreeMap sắp xếp theo key hoặc comparator của key |
| ConcurrentHashMap có thứ tự ổn định | Iterator không bảo đảm thứ tự và có thể quan sát cập nhật đồng thời |
| Repository trả về danh sách nên thứ tự đã xác định | Kiểu collection trả về không tự tạo ra tiêu chí sort |
| Sort theo một thuộc tính luôn tạo thứ tự duy nhất | Các phần tử có cùng giá trị sort vẫn có thể đổi chỗ; cần tie-breaker |
| Sort ổn định đồng nghĩa snapshot ổn định | Thứ tự xác định không bảo đảm tập dữ liệu không đổi giữa các lần đọc |
| Map adapter trong bộ nhớ giữ dữ liệu sau restart | Thứ tự duyệt và durability là hai vấn đề độc lập; dữ liệu Map vẫn gắn với vòng đời tiến trình |

## Kiểm thử thứ tự và tính ổn định

Khi thứ tự có ảnh hưởng đến API hoặc giao diện, hãy viết kiểm thử dựa trên hợp đồng sort mong muốn thay vì kỳ vọng thứ tự ngẫu nhiên của Map.

Một bộ kiểm thử hữu ích nên bao gồm:

1. Tạo nhiều phần tử theo thứ tự chèn khác với thứ tự nghiệp vụ.
2. Tạo hai phần tử có cùng giá trị sort chính nhưng ID khác nhau.
3. Cập nhật value của một key đã tồn tại.
4. Xóa rồi chèn lại một key nếu ứng dụng dùng LinkedHashMap và cần hiểu thứ tự chèn.
5. Thêm dữ liệu trong khi duyệt nếu hệ thống có truy cập đồng thời.
6. Chạy lại truy vấn nhiều lần và xác nhận thứ tự theo comparator, không theo thứ tự Map.
7. Kiểm tra các trang khi dữ liệu mới được thêm hoặc xóa giữa hai lần lấy trang.

Nếu ứng dụng dựa vào thứ tự chèn của `LinkedHashMap`, hãy kiểm thử rõ hành vi cập nhật, xóa và chèn lại. Nếu dùng `TreeMap`, kiểm thử comparator và các key có giá trị tương đương theo comparator. Nếu dùng `ConcurrentHashMap`, không viết kiểm thử đòi hỏi một thứ tự iterator cụ thể.

## Hướng dẫn lựa chọn

| Nhu cầu | Hướng tiếp cận |
|---|---|
| Chỉ cần lưu và tra cứu theo key | Dùng Map phù hợp, không phụ thuộc thứ tự duyệt |
| Cần giữ thứ tự chèn | Dùng LinkedHashMap nếu adapter cho phép cấu hình Map đó và semantics này đáp ứng nghiệp vụ |
| Cần duyệt theo key | Dùng TreeMap với comparator rõ ràng, nếu kiểu key và adapter hỗ trợ |
| Cần truy cập đồng thời | Chọn Map thread-safe và xác định riêng chính sách snapshot |
| Cần sắp xếp theo thuộc tính entity | Dùng sort ở query/backend nếu được hỗ trợ, hoặc sort danh sách đã đọc với comparator |
| Cần phân trang ổn định | Dùng sort toàn phần có tie-breaker; cân nhắc cursor và snapshot khi dữ liệu thay đổi |

Với Spring Data KeyValue, hãy xem Map là cơ chế lưu trữ key–value và xác minh implementation thực tế của adapter. Nếu yêu cầu sản phẩm phụ thuộc vào thứ tự, hãy biến thứ tự thành tiêu chí sort tường minh ở tầng truy vấn hoặc tầng ứng dụng, thay vì dựa vào thứ tự duyệt nội bộ.

## Kết luận

Map không có một thứ tự duyệt chung. HashMap và ConcurrentHashMap không bảo đảm thứ tự, LinkedHashMap giữ thứ tự chèn theo cấu hình mặc định, còn TreeMap sắp xếp theo key. MapKeyValueAdapter không nên được xem là cam kết thứ tự nghiệp vụ nếu adapter và query engine chưa cung cấp hợp đồng sort rõ ràng. Để kết quả lặp lại được, hãy sắp xếp theo thuộc tính nghiệp vụ, thêm ID làm tie-breaker, xử lý rõ null và phân biệt thứ tự ổn định với snapshot dữ liệu. Điều này đặc biệt quan trọng khi kết quả được phân trang hoặc được đọc trong lúc có cập nhật đồng thời.
