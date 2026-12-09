# Bộ đệm, ghi nhớ và vật hóa kết quả trung gian

Trong một hệ thống khai báo, người viết mô tả truy vấn, phép biến đổi, quy tắc hoặc trạng thái mong muốn. Engine quyết định cách thực hiện mô tả đó. Để chạy hiệu quả, engine thường phải giữ dữ liệu tạm thời, tái sử dụng kết quả đã tính hoặc biến một kết quả trung gian thành dữ liệu có thể đọc lại.

Ba kỹ thuật thường gặp là **buffering (đệm dữ liệu)**, **memoization (ghi nhớ kết quả tính toán)** và **materialization (vật hóa kết quả trung gian)**. Chúng đều có thể dùng bộ nhớ hoặc đĩa, nhưng giải quyết những vấn đề khác nhau:

- Buffer giữ dữ liệu tạm thời để điều phối tốc độ và cách trao đổi giữa các giai đoạn.
- Memoization lưu kết quả của phép tính theo đầu vào để tránh tính lại cùng một việc.
- Materialization thực sự đánh giá một biểu thức hoặc pipeline rồi lưu kết quả thành một tập dữ liệu có thể được đọc hoặc dùng lại.

Hiểu đúng ba kỹ thuật này giúp giải thích vì sao một truy vấn có thể cần nhiều bộ nhớ, vì sao cùng một phép tính không phải lúc nào cũng được chạy lại, và vì sao việc lưu một kết quả trung gian đôi khi làm chương trình nhanh hơn nhưng cũng có thể khiến engine mất cơ hội tối ưu.

## 1. Ba khái niệm và mục đích riêng

| Kỹ thuật | Câu hỏi nó giải quyết | Dữ liệu được giữ | Vòng đời thường gặp |
|---|---|---|---|
| Buffering | Làm sao producer và consumer trao đổi dữ liệu hiệu quả? | Một lượng dữ liệu đang chờ xử lý hoặc chuyển giao. | Ngắn, gắn với hoạt động của pipeline hoặc I/O. |
| Memoization | Có thể dùng lại kết quả của phép tính đã gặp với cùng đầu vào không? | Ánh xạ từ khóa/đầu vào sang kết quả đã tính. | Theo phạm vi cache, phiên làm việc hoặc vòng đời đối tượng. |
| Materialization | Có cần đánh giá biểu thức ngay và giữ toàn bộ kết quả để dùng ở bước sau không? | Một tập kết quả trung gian, có thể ở RAM hoặc đĩa. | Từ một truy vấn, giao dịch, phiên làm việc đến khi dữ liệu tạm bị xóa. |

Ví dụ dễ hình dung: một pipeline xử lý đơn hàng nhận dữ liệu từ mạng theo từng lô. Buffer giữ một số đơn đang chờ. Nếu hệ thống tính phí vận chuyển bằng một hàm thuần, memoization có thể tái sử dụng phí cho cùng vùng và hạng cân. Nếu cần dùng danh sách đơn đã lọc ở ba bước sau, engine có thể materialize danh sách đó để đọc lại.

Ba kỹ thuật có thể xuất hiện cùng lúc. Một engine có thể dùng buffer để ghi kết quả của phép join, materialize một bảng trung gian, rồi memoize kết quả tra cứu lặp lại trong quá trình xử lý bảng đó. Không nên gọi tất cả những vùng nhớ này là “cache” mà không nói rõ vai trò và quy tắc vòng đời.

## 2. Buffering: đệm dữ liệu giữa các giai đoạn

Buffer là vùng lưu tạm một lượng dữ liệu khi dữ liệu được tạo ra và tiêu thụ ở tốc độ hoặc đơn vị khác nhau. Producer ghi vào buffer; consumer đọc ra khi sẵn sàng. Buffer có thể giúp:

- Gom nhiều thao tác nhỏ thành một lần đọc/ghi lớn hơn.
- Hấp thụ dao động tốc độ giữa hai giai đoạn.
- Tách thời điểm producer tạo dữ liệu khỏi thời điểm consumer xử lý dữ liệu.
- Hạn chế việc hai thành phần phải đồng bộ sau từng phần tử.
- Tạo điểm kiểm soát luồng dữ liệu, chẳng hạn giới hạn lượng công việc đang chờ.

Ví dụ, một chương trình đọc bản ghi từ tệp và gửi chúng qua mạng có thể đọc theo từng khối. Nếu gửi từng byte riêng lẻ, chi phí gọi I/O và giao thức có thể cao. Buffer gom dữ liệu thành khối vừa phải rồi gửi.

~~~text
Nguồn dữ liệu
     |
     v
  Producer
     |
     v
 +-----------+
 |  Buffer   |  <-- dữ liệu chờ, có giới hạn dung lượng
 +-----------+
     |
     v
  Consumer
     |
     v
 Kết quả / đích nhận
~~~

### Buffer trong engine truy vấn

Một engine cơ sở dữ liệu có thể dùng buffer ở nhiều lớp:

- Buffer pool giữ các trang dữ liệu hoặc chỉ mục được đọc từ đĩa để các thao tác sau truy cập nhanh hơn; trong vai trò này, nó cũng hoạt động như một cache trang.
- Bộ đệm của toán tử có thể giữ các hàng đang chờ ghép, sắp xếp hoặc tổng hợp.
- Bộ đệm I/O gom dữ liệu để đọc hoặc ghi theo khối.
- Hàng đợi giữa các toán tử cho phép một giai đoạn tạo dữ liệu trong khi giai đoạn khác tiêu thụ.

Không phải mọi buffer đều có cùng ý nghĩa. Buffer pool có thể giữ trang qua nhiều truy vấn; buffer của một toán tử có thể chỉ tồn tại trong thời gian chạy một kế hoạch. Cần xem thành phần sở hữu buffer, giới hạn dung lượng, chính sách thay thế và thời điểm giải phóng.

Một số toán tử như sort hoặc hash join cần giữ dữ liệu để hoàn tất công việc. Nếu dữ liệu vượt ngân sách bộ nhớ, engine có thể chia dữ liệu thành các phần và ghi tạm ra đĩa (spilling). Điều này giúp truy vấn vẫn chạy được với tập dữ liệu lớn, nhưng chi phí I/O tạm có thể làm truy vấn chậm đáng kể.

### Buffer và backpressure

Nếu producer liên tục tạo dữ liệu nhanh hơn consumer xử lý, buffer sẽ đầy. Hệ thống cần một chính sách:

- Tạm dừng hoặc làm chậm producer.
- Giảm tốc độ nhận dữ liệu.
- Từ chối hoặc bỏ dữ liệu nếu hợp đồng cho phép.
- Ghi dữ liệu ra nơi lưu trữ tạm có dung lượng lớn hơn.

Backpressure là cơ chế truyền ngược tín hiệu từ consumer để điều tiết producer. Nó đặc biệt quan trọng trong hệ thống streaming và xử lý bất đồng bộ. Một buffer không giới hạn có thể che giấu chênh lệch tốc độ trong thời gian ngắn nhưng cuối cùng tiêu thụ hết bộ nhớ. Buffer có giới hạn giúp hệ thống có hành vi dự đoán hơn, nhưng cần xử lý trường hợp đầy.

Buffering thường không có nghĩa là kết quả đã được tính xong và có thể truy vấn lại như một tập dữ liệu độc lập. Dữ liệu trong buffer thường là phần đang di chuyển qua pipeline.

## 3. Memoization: ghi nhớ kết quả của phép tính

Memoization là kỹ thuật lưu kết quả của một hàm theo đầu vào. Khi hàm được gọi lại với cùng khóa đầu vào, chương trình có thể lấy kết quả đã lưu thay vì thực hiện phép tính lần nữa.

~~~python
from functools import lru_cache

@lru_cache(maxsize=256)
def shipping_fee(zone, weight_band, rate_version):
    # Giả sử mỗi phiên bản trong RATE_TABLES là bất biến.
    return RATE_TABLES[rate_version][zone][weight_band]
~~~

Nếu hàm được gọi nhiều lần với cùng vùng giao hàng, hạng cân và phiên bản bảng giá, cache có thể trả lại phí đã tính. Đưa phiên bản vào khóa giúp kết quả của bảng giá mới không bị nhầm với kết quả cũ. Giới hạn kích thước giúp bộ nhớ không tăng vô hạn; khi cache đầy, một số mục cũ có thể bị loại bỏ theo chính sách của thư viện.

Memoization phù hợp nhất với hàm thuần (pure function): kết quả chỉ phụ thuộc vào các đối số, không thay đổi trạng thái bên ngoài và không tạo tác dụng phụ quan sát được. Nếu hàm còn phụ thuộc vào thời điểm hiện tại, người dùng đang đăng nhập, cấu hình thay đổi hoặc dữ liệu trong cơ sở dữ liệu, chỉ dùng đối số tường minh làm khóa có thể khiến kết quả cũ bị trả lại sai.

### Điều kiện để memoization đúng

Trước khi ghi nhớ kết quả, cần xác định:

1. **Khóa có đại diện đầy đủ cho đầu vào không?** Mọi yếu tố ảnh hưởng kết quả phải nằm trong khóa hoặc được cố định trong phạm vi cache.
2. **Hàm có thuần không?** Nếu hàm đọc hoặc ghi trạng thái ngoài, kết quả có thể thay đổi dù đối số không đổi.
3. **Dữ liệu nền có thay đổi không?** Nếu bảng giá hoặc cấu hình được cập nhật, cache cần hết hạn, bị vô hiệu hóa hoặc chứa phiên bản dữ liệu trong khóa.
4. **Giá trị trả về có an toàn để dùng chung không?** Nếu kết quả là đối tượng mutable và caller sửa nó, lần gọi sau có thể nhận dữ liệu đã bị biến đổi.
5. **Cache sống bao lâu và lớn đến đâu?** Cần chính sách giới hạn kích thước, hết hạn, loại bỏ và quan sát tỷ lệ hit/miss.

Ví dụ, ghi nhớ phép tính thuế dựa trên mã quốc gia và năm có thể hợp lý nếu bảng thuế bất biến trong phạm vi cache. Nếu bảng thuế được cập nhật, khóa nên bao gồm phiên bản bảng thuế hoặc cache phải được làm mới đúng lúc.

### Memoization khác cache nói chung

Memoization là một trường hợp cụ thể của caching. Nó ghi nhớ quan hệ giữa đầu vào của phép tính và kết quả của phép tính đó. Cache nói chung có thể lưu trang dữ liệu, phản hồi HTTP, ảnh, truy vấn, đối tượng hoặc bất kỳ nội dung nào cần truy cập lại nhanh hơn.

Không phải mọi cache đều là memoization. Buffer cũng không mặc nhiên là cache: buffer chủ yếu đệm dữ liệu đang được chuyển giao, còn cache/memoization nhằm tái sử dụng nội dung đã có. Một vùng nhớ có thể phục vụ cả hai vai trò trong một thiết kế, nhưng cần mô tả rõ từng hành vi.

## 4. Materialization: đánh giá và lưu kết quả trung gian

Materialization là việc thực sự thực thi một biểu thức, truy vấn hoặc pipeline rồi lưu kết quả thành một cấu trúc dữ liệu có thể đọc lại. Kết quả có thể được giữ trong RAM, vùng nhớ tạm, tệp hoặc bảng tạm trong cơ sở dữ liệu. “Vật hóa” ở đây không đồng nghĩa với lưu trữ lâu dài; nhiều kết quả chỉ tồn tại trong một lần chạy hoặc một phiên làm việc.

Materialization tạo ra một ranh giới đánh giá (evaluation boundary). Trước ranh giới đó, engine có thể giữ biểu thức ở dạng mô tả hoặc pipeline lười. Sau khi materialize, các bước tiếp theo đọc dữ liệu đã tạo thay vì yêu cầu engine tính lại toàn bộ biểu thức nguồn.

~~~text
Biểu thức / truy vấn / pipeline
             |
             v
       Engine đánh giá
             |
             v
    +-------------------+
    | Kết quả trung gian|  <-- RAM, bảng tạm hoặc tệp
    +-------------------+
        |           |
        v           v
     Bước A       Bước B
~~~

### Materialization trong Java Stream

Các phép toán trung gian như filter và map thường tạo pipeline lười. Chúng chưa duyệt nguồn ngay khi được gọi. Một thao tác kết thúc như sum, count hoặc collect kích hoạt quá trình đánh giá.

Nếu chỉ cần tổng tiền, có thể viết:

~~~java
long total = orders.stream()
    .filter(Order::isPaid)
    .mapToLong(Order::amount)
    .sum();
~~~

Pipeline xử lý phần tử để tính tổng; chương trình không cần giữ một danh sách mới gồm toàn bộ đơn đã lọc.

Nếu nhiều bước sau cần cùng danh sách đơn đã lọc, có thể materialize:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.toList());

long total = paidOrders.stream()
    .mapToLong(Order::amount)
    .sum();

long count = paidOrders.size();
~~~

Lời gọi collect là thao tác kết thúc và tạo một danh sách kết quả. Danh sách này có thể được duyệt hoặc dùng lại ở các bước tiếp theo. Đổi lại, chương trình phải giữ các phần tử trong bộ nhớ. Với tập dữ liệu lớn, chi phí cấp phát và giữ danh sách có thể vượt lợi ích của việc dùng lại. Ví dụ trên dùng Collectors.toList để phù hợp với các phiên bản Java có Stream API từ Java 8.

Một số toán tử trung gian cũng cần trạng thái hoặc lưu dữ liệu nội bộ. Ví dụ sorted thường phải quan sát và sắp xếp toàn bộ phần tử trước khi phát kết quả theo thứ tự; distinct cần theo dõi phần tử đã gặp. Vì vậy, một pipeline nhìn có vẻ lười không có nghĩa mọi giai đoạn đều xử lý từng phần tử độc lập và không dùng bộ nhớ.

### Materialization trong SQL

Một bảng tạm minh họa rõ việc vật hóa:

~~~sql
CREATE TEMP TABLE paid_orders AS
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID';

SELECT customer_id, SUM(amount)
FROM paid_orders
GROUP BY customer_id;
~~~

Truy vấn đầu tiên được thực thi và kết quả được ghi vào bảng tạm. Truy vấn thứ hai đọc dữ liệu đã vật hóa. Nếu cần dùng tập đơn đã thanh toán cho nhiều phép phân tích, bảng tạm có thể tránh đọc và lọc lại nguồn nhiều lần.

Đây là cú pháp minh họa; từ khóa và phạm vi tồn tại của bảng tạm có khác biệt nhỏ giữa các hệ quản trị cơ sở dữ liệu.

Tuy nhiên, một biểu thức WITH (CTE) không phải lúc nào cũng đồng nghĩa với việc tạo bảng tạm. Tùy hệ quản trị và cấu trúc truy vấn, optimizer có thể inline (mở rộng biểu thức vào truy vấn bên ngoài), materialize, hoặc chọn cách khác. Một số hệ quản trị có cú pháp hoặc gợi ý để yêu cầu/khuyến khích materialization. Cần xem tài liệu và kế hoạch thực thi của đúng hệ quản trị đang dùng, không suy luận chỉ từ hình thức SQL.

### Khi materialization có lợi

- Một kết quả trung gian đắt tiền được dùng nhiều lần.
- Các bước sau cần đọc lại, sắp xếp, lập chỉ mục hoặc phân tích cùng một tập dữ liệu.
- Cần tạo ranh giới để đo đạc, kiểm tra hoặc quan sát dữ liệu trung gian.
- Cần cố định một ảnh chụp dữ liệu cho các bước tiếp theo trong cùng phạm vi giao dịch hoặc quy trình.
- Một pipeline cần tách producer và consumer hoặc cần hỗ trợ retry từ một điểm đã lưu.

### Khi materialization có thể gây hại

- Kết quả lớn hơn nhiều so với bộ nhớ khả dụng, dẫn đến cấp phát lớn hoặc spilling ra đĩa.
- Kết quả chỉ được dùng một lần, trong khi pipeline có thể xử lý từng phần tử mà không cần giữ toàn bộ.
- Ranh giới vật hóa ngăn optimizer đẩy điều kiện lọc xuống nguồn hoặc gộp các phép biến đổi.
- Dữ liệu nguồn thay đổi sau khi kết quả được tạo, khiến kết quả trung gian trở nên cũ so với mục tiêu nghiệp vụ.
- Chi phí ghi và đọc lại kết quả lớn hơn chi phí tính lại biểu thức ban đầu.

Materialization là một quyết định về thời điểm đánh giá và lưu trữ. Nó không tự động làm dữ liệu bền vững, nhất quán hoặc mới nhất. Những thuộc tính đó phụ thuộc vào nơi lưu, phạm vi giao dịch, chính sách cập nhật và hợp đồng của hệ thống.

## 5. So sánh ba kỹ thuật trong cùng một pipeline

Giả sử một hệ thống phân tích đơn hàng cần đọc dữ liệu, lọc đơn đã thanh toán, tính phí, rồi tạo nhiều báo cáo.

| Giai đoạn | Kỹ thuật có thể dùng | Mục tiêu |
|---|---|---|
| Đọc bản ghi từ nguồn theo lô | Buffering | Giảm số lần I/O và điều tiết tốc độ đọc. |
| Tính phí vận chuyển theo vùng và hạng cân | Memoization | Tránh tính lại cùng một hàm thuần với đầu vào lặp lại. |
| Giữ danh sách đơn đã thanh toán để tạo nhiều báo cáo | Materialization | Đánh giá một lần và cho phép các báo cáo đọc lại kết quả. |
| Gửi báo cáo đến nơi nhận chậm | Buffering/backpressure | Hạn chế số thông điệp đang chờ và điều tiết producer. |

Điểm cần nhớ:

- Buffer giữ dữ liệu để chuyển tiếp; nó không nhất thiết đại diện cho một phép tính đã hoàn thành.
- Memoization giữ kết quả của phép tính để dùng lại khi khóa đầu vào khớp.
- Materialization giữ một tập kết quả đã được đánh giá, thường tạo ra một ranh giới rõ ràng giữa các giai đoạn.

Một hệ thống có thể gọi một cấu trúc là cache hoặc buffer theo cách đặt tên nội bộ. Khi phân tích, hãy dựa vào hành vi thực tế: dữ liệu được giữ để chờ xử lý, để tái sử dụng phép tính, hay để đọc lại kết quả của một giai đoạn đã hoàn thành?

## 6. Tác động tới ngữ nghĩa và quyền tối ưu của engine

Trong lập trình khai báo, engine có thể biến đổi kế hoạch thực thi nếu vẫn giữ đúng ngữ nghĩa. Ba kỹ thuật trên ảnh hưởng đến khả năng đó theo những cách khác nhau.

### Buffer thường giữ nguyên kết quả logic

Thay đổi kích thước buffer hoặc cách chia lô thường không làm thay đổi kết quả logic nếu thứ tự và hợp đồng truyền dữ liệu được giữ đúng. Tuy nhiên, nếu hệ thống có thứ tự quan sát được, timeout, retry hoặc tác dụng phụ, thay đổi cách đệm có thể ảnh hưởng hành vi vận hành. Ví dụ, xử lý theo lô có thể làm thay đổi thời điểm ghi log hoặc thời điểm dữ liệu xuất hiện ở đích.

### Memoization đòi hỏi tính đúng của khóa và tính ổn định

Với hàm thuần, memoization có thể thay thế việc tính lại bằng việc lấy kết quả cũ mà không đổi ngữ nghĩa. Với hàm phụ thuộc trạng thái, cache hit có thể bỏ qua một lần đọc hoặc một tác dụng phụ vốn phải xảy ra. Khi đó, việc memoize có thể làm thay đổi hành vi.

Ví dụ, không nên memoize một hàm gửi email chỉ vì nó nhận địa chỉ và nội dung làm tham số. Gọi hàm lần thứ hai có ý nghĩa là gửi email lần nữa; trả lại một giá trị cũ không thực hiện hành động đó. Tương tự, hàm đọc tồn kho thay đổi theo thời gian cần chính sách nhất quán và hết hạn rõ ràng.

### Materialization giới hạn tối ưu xuyên qua ranh giới

Khi kết quả được vật hóa, engine có thể phải hoàn tất và lưu giai đoạn đó trước khi bước tiếp theo chạy. Điều này có thể ngăn một số tối ưu xuyên giai đoạn, chẳng hạn đẩy điều kiện lọc từ truy vấn ngoài xuống truy vấn trong. Nhưng nếu kết quả được dùng nhiều lần hoặc rất tốn chi phí tính toán, ranh giới đó có thể có lợi.

Vì vậy, không có quy tắc chung rằng materialization luôn tốt hoặc luôn xấu. Optimizer có thể tự quyết định vật hóa khi chi phí ước tính cho thấy có lợi; người phát triển nên kiểm tra kế hoạch và số liệu thực tế trước khi ép engine theo một lựa chọn.

## 7. Kiểm thử và đo lường

Các kỹ thuật giữ dữ liệu tạm thời thường làm thay đổi hiệu năng, mức dùng bộ nhớ và thời điểm thực thi. Cần kiểm thử cả tính đúng lẫn chi phí vận hành.

### Với buffer

- Kiểm tra kết quả khi buffer rỗng, đầy và khi producer nhanh hơn consumer.
- Kiểm tra chính sách khi đầy: chờ, từ chối, bỏ dữ liệu hay ghi tạm.
- Đo kích thước buffer, độ trễ, thông lượng, số lần I/O và lượng dữ liệu bị spilling.
- Kiểm tra hủy tác vụ, lỗi I/O và giải phóng tài nguyên để tránh dữ liệu mắc kẹt hoặc rò rỉ bộ nhớ.

### Với memoization

- Kiểm tra lần gọi đầu là cache miss và lần gọi cùng khóa là cache hit.
- Kiểm tra hai đầu vào khác nhau không bị dùng nhầm chung một kết quả.
- Kiểm tra thay đổi phiên bản dữ liệu, hết hạn và vô hiệu hóa cache.
- Kiểm tra an toàn luồng khi nhiều yêu cầu đồng thời cùng tính một khóa.
- Đo tỷ lệ hit/miss, thời gian tính toán tiết kiệm được, kích thước cache và chi phí tra cứu.

### Với materialization

- So sánh kết quả của pipeline vật hóa với pipeline chạy trực tiếp.
- Kiểm tra dữ liệu rỗng, tập dữ liệu lớn và trường hợp lỗi giữa lúc ghi.
- Xác minh phạm vi tồn tại, khả năng đọc lại, tính nhất quán và thời điểm xóa dữ liệu tạm.
- Đo bộ nhớ đỉnh, dung lượng tạm trên đĩa, thời gian tạo và đọc lại kết quả.
- Với SQL, so sánh kế hoạch thực thi và số liệu trước/sau khi dùng bảng tạm hoặc ép vật hóa.

Một phép đo hữu ích nên xem toàn bộ chi phí: tạo kết quả, ghi, đọc lại, đồng bộ, vô hiệu hóa và dọn dẹp. Chỉ đo thời gian của bước tính toán có thể khiến một giải pháp có vẻ nhanh dù tổng quy trình chậm hơn.

## 8. Nguyên tắc lựa chọn

Trước khi thêm buffer, memoization hoặc materialization, hãy xác định nút thắt và thời gian sống của dữ liệu.

1. Nếu vấn đề là hai giai đoạn có tốc độ khác nhau hoặc I/O quá nhỏ lẻ, xem xét buffering và backpressure.
2. Nếu cùng một phép tính thuần lặp lại với cùng đầu vào, xem xét memoization; xác định đầy đủ khóa và chính sách hết hạn.
3. Nếu một kết quả trung gian đắt tiền được dùng nhiều lần hoặc cần một ranh giới đọc lại, xem xét materialization.
4. Nếu pipeline có thể xử lý tuần tự từng phần tử và kết quả chỉ dùng một lần, ưu tiên cách xử lý streaming để tránh giữ toàn bộ tập dữ liệu.
5. Đo trên dữ liệu đại diện và xác minh engine thực sự thực hiện theo kế hoạch mong muốn.

Không nên thêm cơ chế lưu tạm chỉ vì “cache sẽ nhanh hơn”. Mỗi cơ chế đều có chi phí: bộ nhớ, I/O, đồng bộ, độ trễ, tính cũ của dữ liệu, độ phức tạp vô hiệu hóa và nguy cơ thay đổi ngữ nghĩa.

## Ghi nhớ

Buffering điều phối dữ liệu đang di chuyển; memoization tái sử dụng kết quả phép tính theo đầu vào; materialization đánh giá và lưu một kết quả trung gian để các bước sau đọc lại. Ba kỹ thuật có thể kết hợp trong cùng một engine khai báo, nhưng mỗi kỹ thuật có mục đích, vòng đời và rủi ro riêng. Hãy chọn dựa trên hợp đồng ngữ nghĩa, cách engine lập kế hoạch, lượng dữ liệu, số lần dùng lại và số liệu đo được.
