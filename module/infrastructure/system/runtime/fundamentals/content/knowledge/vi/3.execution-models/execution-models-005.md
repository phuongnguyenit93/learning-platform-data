# Biên dịch trong lúc chạy và thích nghi theo dữ liệu thực tế

## 1. Vấn đề: vì sao chương trình cần tối ưu sau khi đã bắt đầu chạy?

Khi xây dựng phần mềm, công cụ biên dịch thường chưa biết chính xác chương trình sẽ được dùng ra sao: hàm nào được gọi hàng triệu lần, nhánh điều kiện nào thường đúng, kiểu dữ liệu nào thường xuất hiện, hay một đường xử lý có trở thành điểm nghẽn trong môi trường triển khai hay không. Những thông tin đó chỉ trở nên rõ hơn khi **chương trình thực sự hoạt động**.

Một số hệ thống thực thi tận dụng cơ hội này bằng cách **biên dịch trong lúc chạy** (*just-in-time compilation*, viết tắt **JIT**) và **thích nghi theo quan sát runtime** (*adaptive optimization*). Hệ thống có thể bắt đầu bằng một cách thực thi đơn giản, đo đường mã được dùng nhiều, biên dịch phiên bản nhanh hơn rồi điều chỉnh khi hành vi thực tế thay đổi.

Đây là một chủ đề trong chương **Mô hình thực thi** của **RUNTIME_FUNDAMENTALS**, học phần *tìm hiểu runtime độc lập với ngôn ngữ lập trình*. Theo phạm vi của bài, **runtime** là quá trình hoạt động và môi trường thực thi của **chương trình/phần mềm nói chung**, không phải tên của runtime một ngôn ngữ cụ thể. Các nguyên lý ở đây có thể xuất hiện trong máy ảo, trình duyệt, hệ thống xử lý truy vấn, bộ giả lập hay những hệ thống có khả năng sinh và chạy mã động.

**Điểm cốt lõi:** chạy chương trình và biên dịch chương trình không nhất thiết là hai khoảng thời gian loại trừ nhau. Một hệ thống có thể **đang thực thi mã** đồng thời thu thập thông tin để **biên dịch lại một phần mã**, miễn là mọi phiên bản được sử dụng đều giữ đúng hành vi mà chương trình quy định.

## 2. Hai ý tưởng liên quan nhưng khác nhau

| Thuật ngữ | Câu hỏi nó trả lời | Đặc trưng |
| --- | --- | --- |
| **Biên dịch trước khi chạy (AOT — ahead-of-time)** | «Mã được chuyển đổi từ trước khi một lần chạy cụ thể bắt đầu như thế nào?» | Thường diễn ra khi build, cài đặt hoặc chuẩn bị triển khai; có thể dựa trên thông tin đo được từ những lần chạy trước |
| **Biên dịch trong lúc chạy (JIT — just-in-time)** | «Mã được biên dịch khi chương trình đã hoạt động như thế nào?» | Tạo mã thực thi trong quá trình chạy, theo nhu cầu, theo ngưỡng hoặc theo một chính sách khác |
| **Tối ưu thích nghi (adaptive optimization)** | «Hệ thống điều chỉnh chiến lược thực thi ra sao khi nhận thêm bằng chứng?» | Dùng thông tin quan sát để chọn vùng mã, mức tối ưu, giả định chuyên biệt, thời điểm biên dịch lại hoặc quay về phương án an toàn |
| **Tối ưu dựa trên hồ sơ thực thi (profile-guided optimization, PGO)** | «Thông tin thực tế nào giúp quyết định tối ưu?» | Dùng số lần gọi, độ nóng, nhánh, dạng dữ liệu, v.v.; hồ sơ có thể thu thập khi đang chạy hoặc từ một lần chạy khác |

**JIT không tự động đồng nghĩa với tối ưu thích nghi.** Một trình JIT có thể chỉ dịch mã đầu vào thành mã máy khi cần mà không thu thập hồ sơ để tự thay đổi chính sách. Ngược lại, một trình biên dịch AOT có thể dùng *profile* thu thập từ lần chạy thử hoặc môi trường sản xuất để tạo phiên bản tốt hơn cho lần triển khai sau.

Điểm giao nhau được bàn sâu trong bài là **JIT có phản hồi từ runtime**: vừa biên dịch khi chạy, vừa sử dụng dữ liệu quan sát được để lựa chọn và điều chỉnh cách biên dịch.

## 3. Một vòng đời thích nghi điển hình

Trong hệ thống có thông dịch hoặc nhiều cấp biên dịch, luồng có thể diễn ra như sau:

```mermaid
flowchart TD
    S["Bắt đầu chạy chương trình"] --> B["Thực thi bằng trình thông dịch hoặc mã cơ sở"]
    B --> P["Thu thập hồ sơ thực thi: số lần gọi, nhánh, dạng dữ liệu"]
    P --> D{"Đủ lợi ích dự kiến để tối ưu?"}
    D -->|"Chưa"| B
    D -->|"Có"| C["Biên dịch vùng mã nóng với thông tin quan sát"]
    C --> I["Kiểm tra và đưa phiên bản tối ưu vào sử dụng"]
    I --> G{"Các giả định tối ưu còn đúng?"}
    G -->|"Đúng"| F["Thực thi mã tối ưu"]
    F --> P
    G -->|"Không"| X["Quay về đường thực thi tổng quát / deoptimization"]
    X --> P
```

Đây là **một mô hình minh họa**, không phải vòng đời bắt buộc của mọi runtime. Có hệ thống biên dịch trực tiếp khi một hàm được gọi lần đầu; có hệ thống lấy mẫu thay vì chèn bộ đếm; có hệ thống không hỗ trợ quay lui (*deoptimization*), không có thông dịch, hoặc không nhiều cấp biên dịch.

### Những tác nhân chính

1. **Bộ thực thi ban đầu**: thông dịch mã trung gian, chạy mã đã biên dịch ít tối ưu, hoặc sử dụng một chiến lược tổng quát khác để chương trình có thể bắt đầu sớm.
2. **Bộ thu thập hồ sơ (profiler/feedback collector)**: quan sát tần suất và đặc điểm đường mã trong lúc chương trình hoạt động.
3. **Bộ quyết định (policy/hotness manager)**: cân nhắc vùng mã nào nên được biên dịch, với độ tối ưu nào và vào lúc nào.
4. **Bộ biên dịch**: chuyển mã/biểu diễn nội bộ thành phiên bản thực thi mới, có thể áp dụng những phép biến đổi an toàn dựa trên hồ sơ.
5. **Bộ quản lý phiên bản thực thi**: đưa mã mới vào sử dụng, hỗ trợ kiểm tra giả định, theo dõi thông tin khôi phục trạng thái và thay thế phiên bản khi cần.

Các thành phần trên là **vai trò logic**: một hệ thống thực tế có thể gộp hoặc phân tán chúng theo nhiều cách.

## 4. «Dữ liệu thực tế» là dữ liệu gì?

Trong ngữ cảnh tối ưu thực thi, **dữ liệu thực tế** chủ yếu là *thông tin về hành vi đã quan sát* của chương trình, ví dụ:

| Tín hiệu quan sát | Điều hệ thống có thể suy ra | Ứng dụng có thể có |
| --- | --- | --- |
| **Số lần gọi hàm** | Hàm có được sử dụng thường xuyên không? | Ưu tiên biên dịch hàm nóng |
| **Số lần lặp của vòng lặp** | Có điểm nóng nhỏ nhưng chạy rất nhiều lần không? | Tối ưu vòng lặp, có thể chuyển ngay sang mã tốt hơn khi vòng lặp đang chạy |
| **Tần suất đi qua từng nhánh** | Nhánh nào phổ biến hơn? | Sắp xếp đường mã thuận lợi, ưu tiên tối ưu nhánh thường gặp |
| **Kiểu/dạng đối tượng tại vị trí gọi** | Cùng vị trí gọi thường gặp một hay nhiều dạng dữ liệu? | Chuyên biệt thao tác, gọi hàm trực tiếp khi giả định được kiểm tra |
| **Đích gọi động** | Một lời gọi gián tiếp thực tế thường trỏ tới đâu? | Inline hoặc làm nhanh đường gọi phổ biến |
| **Thời gian tiêu tốn và mẫu lấy từ CPU** | Vùng mã nào chiếm phần đáng kể thời gian chạy? | Tránh phí công biên dịch vùng mã hiếm khi chạy |
| **Tỉ lệ vi phạm giả định / deopt** | Phiên bản tối ưu có liên tục gặp dữ liệu khác dự đoán không? | Thay đổi chiến lược, biên dịch lại hoặc ngừng chuyên biệt hóa |

Một hệ thống không nhất thiết thu thập tất cả những tín hiệu này. Có thể dùng **đếm trực tiếp** tại một số điểm mã, **lấy mẫu** trạng thái theo thời gian, hoặc kết hợp cả hai. Tính chính xác và chi phí của mỗi cách khác nhau.

Ví dụ, chương trình nhận 1 triệu bản ghi. Trong giai đoạn đầu, 98% bản ghi thuộc dạng A; sau khi đổi nguồn dữ liệu, phần lớn bản ghi lại thuộc dạng B. Đây là thay đổi **phân phối đầu vào quan sát được**, có thể khiến một phương án tối ưu cũ trở nên kém hiệu quả hoặc không còn đáp ứng điều kiện chuyên biệt.

Thông tin hồ sơ phục vụ **quyết định tối ưu**, không phải chứng minh rằng các đầu vào tương lai luôn giống đầu vào đã thấy. Không được đánh đồng «đã quan sát 98% A» với «chương trình chỉ cần xử lý A».

## 5. Xác định «mã nóng» (*hot code*)

**Mã nóng** là vùng mã được dùng nhiều hoặc chiếm chi phí đáng kể so với phần còn lại của công việc. Tùy runtime, đơn vị có thể là hàm, phương thức, đoạn thẳng, vòng lặp, vết thực thi (*trace*) hoặc đơn vị thực thi khác.

Một chính sách đơn giản có thể đánh dấu hàm nóng khi:

```text
call_count(function) >= HOT_THRESHOLD
```

Nhưng số lần gọi **không phải luôn là chỉ số tốt nhất**. Một hàm gọi 10 lần nhưng mỗi lần chạy vài giây có thể quan trọng hơn một hàm gọi 10.000 lần nhưng chỉ tiêu tốn rất ít thời gian. Runtime phức tạp có thể kết hợp bộ đếm, thời gian lấy mẫu, kích thước mã, trạng thái CPU, độ ổn định của hồ sơ và chi phí biên dịch dự kiến.

### Vì sao không biên dịch tối ưu mọi thứ ngay lập tức?

Biên dịch cũng cần CPU, bộ nhớ và thời gian. Nếu chương trình sắp kết thúc hoặc một hàm chỉ chạy vài lần, khoản thời gian bỏ ra để tối ưu có thể không bao giờ thu hồi được. Vì thế hệ thống cần cân bằng:

**Chi phí phải trả:** đo đạc + biên dịch + cấp phát/lưu mã + quản lý chuyển phiên bản.

**Lợi ích kỳ vọng:** giảm tổng thời gian CPU hoặc độ trễ trên những lần thực thi tương lai.

Ví dụ tính toán minh họa, không phải số liệu đo từ runtime thật:

- Một lượt biên dịch tối ưu tốn **20 ms**.
- Sau biên dịch, mỗi lượt thực thi phần mã đó nhanh hơn trung bình **50 ns**.
- Bỏ qua mọi chi phí khác, cần khoảng **400.000 lượt thực thi sau đó** mới bù được riêng 20 ms biên dịch:

\[
\text{Lượt hòa vốn} = \frac{20\ \text{ms}}{50\ \text{ns}} = 400{.}000
\]

Nếu chỉ còn 10.000 lượt thực thi, biên dịch có thể làm **tổng thời gian xử lý** tệ hơn dù mỗi lượt về sau nhanh hơn. Trong thực tế còn phải tính chi phí profiling, bộ nhớ cho mã, số lần biên dịch lại và khả năng làm tăng độ trễ ở thời điểm phát sinh biên dịch.

## 6. Biên dịch nhiều cấp (*tiered compilation*)

Một chiến lược thường gặp là cho cùng một vùng mã đi qua nhiều mức thực thi:

| Cấp minh họa | Mục tiêu | Đặc điểm |
| --- | --- | --- |
| **Thông dịch hoặc xử lý tổng quát** | Bắt đầu nhanh, hỗ trợ mọi trường hợp đầu vào | Chi phí chuẩn bị thấp, thực thi mỗi lượt có thể chậm hơn |
| **Mã biên dịch cơ sở (*baseline*)** | Tăng tốc sớm mà không dành nhiều thời gian tối ưu | Sinh mã nhanh, giữ thông tin hỗ trợ quan sát nếu cần |
| **Mã tối ưu** | Tối đa hóa lợi ích trên vùng mã được gọi nhiều | Dùng phân tích sâu, hồ sơ thực tế và các biến đổi có kiểm chứng |
| **Phiên bản thay thế hoặc quay lui** | Ứng phó thay đổi về kiểu dữ liệu, đường mã hoặc giả định | Quay về mã tổng quát, sửa cache hoặc tái biên dịch tùy hệ thống |

Không phải runtime nào cũng có đủ bốn cấp. Một số dùng hai cấp; một số chỉ thông dịch rồi biên dịch; một số luôn biên dịch trực tiếp nhưng dùng nhiều mức tối ưu.

```text
Thời điểm chạy       t0                t1                t2               t3
                      |                 |                 |                |
Mã một hàm           thông dịch ----> baseline -------> tối ưu -------> tối ưu
                                       ^                  ^               |
                                       |                  |               v
                                đã đủ nóng        profile ổn định    guard thất bại?
                                                                         |
                                                                    quay lui/biên dịch lại
```

Điểm quan trọng của **tiering** là không cần trả ngay toàn bộ chi phí tối ưu ở *startup*. Một chương trình hoạt động ngắn có thể chủ yếu dùng cấp đầu, trong khi một máy chủ chạy lâu có cơ hội thu hồi chi phí biên dịch cao hơn từ hàng triệu lần thực thi sau đó.

## 7. Những phép tối ưu hưởng lợi từ hồ sơ runtime

### 7.1. Chuyên biệt hóa theo kiểu hoặc dạng dữ liệu

Giả sử một điểm gọi thao tác `process(item)` có thể nhận nhiều dạng bản ghi. Khi phần lớn đầu vào thuộc dạng `NumericRecord`, runtime có thể tạo đường xử lý đặc biệt nhanh cho dạng đó. Tuy nhiên, nó **vẫn phải hỗ trợ** những dạng khác hợp lệ theo hợp đồng chương trình.

Giả mã dưới đây mô tả ý tưởng, không phải API của ngôn ngữ cụ thể:

```text
// Mô hình tổng quát: kiểm tra và xử lý mọi dạng bản ghi hợp lệ
function process_generic(item):
    handler = resolve_handler(item.kind)
    return handler(item)

// Mô hình tối ưu được phép dùng khi hồ sơ cho thấy NumericRecord rất phổ biến
function process_optimized(item):
    if guard(item.kind == NumericRecord):
        return fast_numeric_path(item)  // đường đã chuyên biệt hóa
    else:
        return process_generic(item)    // mọi trường hợp khác vẫn đúng
```

**Guard** là phép kiểm tra điều kiện mà phương án tối ưu dựa vào. Khi điều kiện không thỏa, hệ thống phải có cách xử lý chính xác: rẽ sang đường tổng quát, chuyển về mã ít tối ưu hơn, hoặc tái lập trạng thái để tiếp tục ở bộ thực thi khác.

Sơ đồ trên giả định đường `fast_numeric_path` đã được xác minh tương đương về ngữ nghĩa với đường tổng quát đối với các đầu vào thỏa guard. Runtime thực tế phải xét cả hiệu ứng phụ, thứ tự quan sát, ngoại lệ, đồng bộ và các quy tắc ngôn ngữ/môi trường; **không thể tùy ý bỏ hành vi chỉ vì hiếm gặp trong dữ liệu đo**.

### 7.2. Inline dựa trên đích gọi thường gặp

Khi một lời gọi động thực tế thường dẫn tới cùng một hàm, trình tối ưu có thể thử **inline** phần thân hàm đó tại chỗ gọi, giảm chi phí gọi và mở đường cho tối ưu tiếp theo. Nếu đích gọi không còn phù hợp, đường kiểm tra phải chuyển sang xử lý đúng.

Việc inline có mặt trái: tăng kích thước mã máy, có thể làm giảm hiệu quả cache chỉ thị, tăng thời gian biên dịch và khiến phải biên dịch lại khi giả định không còn đúng. Vì thế hệ thống thường giới hạn độ sâu inline và kích thước mã.

### 7.3. Tối ưu đường nhánh, vòng lặp và biểu diễn dữ liệu

Nếu hồ sơ cho thấy nhánh nào hay đi qua, trình biên dịch có thể sắp xếp đường mã thuận lợi hơn. Một số hệ thống có thể giảm kiểm tra lặp lại, tối ưu phép tính trong vòng lặp, sử dụng thông tin giá trị/kiểu đã được bảo vệ hoặc áp dụng các phép tối ưu vốn cũng xuất hiện trong biên dịch AOT.

**Khác biệt không nằm ở tên phép tối ưu**, mà ở chỗ trình biên dịch có thể dùng **bằng chứng của lần chạy hiện tại** để chọn nơi áp dụng và biết khi nào giả định không còn hữu ích.

### 7.4. Inline cache tại điểm gọi

Một số hệ thống giữ một bộ nhớ đệm nhỏ về kết quả phân giải thao tác động (chẳng hạn tra cứu hàm hoặc thuộc tính). Khi dữ liệu có hình dạng/đích gọi giống lần trước, hệ thống có thể dùng đường nhanh. Trường hợp khác phải cập nhật hoặc dùng đường tổng quát.

*Inline caching* có thể phối hợp với JIT, nhưng bản thân nó là **kỹ thuật tăng tốc tra cứu/thực thi**, không nhất thiết yêu cầu tạo ra mã máy mới ở mỗi lần cập nhật cache.

## 8. Giả định có kiểm tra, deoptimization và biên dịch lại

Một tối ưu dựa vào thực tế rằng 99% yêu cầu thuộc dạng A phải **tiếp tục đúng** ở yêu cầu thứ 1.000.001 thuộc dạng B. Runtime có thể triển khai đường nhanh A kèm **guard**. Khi guard thất bại, các cơ chế thường gặp gồm:

1. **Fallback cục bộ**: giữ nguyên phiên bản tối ưu, nhưng chuyển riêng lượt hiện tại sang nhánh tổng quát.
2. **Deoptimization (giảm tối ưu/thoát mã tối ưu)**: rời phiên bản đã chuyên biệt hóa và tái lập trạng thái đủ để tiếp tục chính xác ở một cấp thực thi tổng quát hơn.
3. **Tái biên dịch**: dùng hồ sơ mới để tạo phiên bản phù hợp hơn, nếu chi phí hợp lý.

```mermaid
sequenceDiagram
    participant Input as Dữ liệu đầu vào
    participant Opt as Mã tối ưu cho dạng A
    participant Runtime as Bộ điều phối runtime
    participant Base as Mã tổng quát / cấp thấp hơn
    Input->>Opt: Trường hợp A
    Opt->>Opt: Guard đúng → đường nhanh
    Opt-->>Input: Kết quả đúng
    Input->>Opt: Trường hợp B
    Opt->>Runtime: Guard không thỏa
    Note over Runtime: Chọn fallback hoặc deoptimization
    Runtime->>Base: Chuyển trạng thái thực thi phù hợp
    Base-->>Input: Kết quả đúng cho B
```

Để deoptimization an toàn, runtime có thể phải lưu **thông tin ánh xạ trạng thái**: giá trị biến/đối tượng đang được giữ ở thanh ghi nào, điểm nào tương ứng trong bản mã tổng quát, trạng thái stack/điểm tiếp tục và thông tin hỗ trợ ngoại lệ hoặc bộ gom rác nếu có. Đây là lý do tối ưu thích nghi khó hơn việc «biên dịch lại một hàm cho nhanh».

### Guard thất bại không mặc nhiên là lỗi chương trình

Một giả định hiệu năng bị phá vỡ không có nghĩa là đầu vào sai. Nó có thể chỉ là dạng dữ liệu hợp lệ nhưng hiếm xuất hiện trong giai đoạn thu thập hồ sơ. Nếu runtime có fallback đúng, chương trình vẫn trả kết quả đúng, dù có thể chậm hơn ở lượt đó.

Tương tự, deoptimization có thể là hoạt động bình thường của hệ thống. Nhưng nếu nó diễn ra quá thường xuyên (*optimization thrashing*), chi phí chuyển đổi và biên dịch lại có thể vượt lợi ích dự kiến. Một runtime tốt thường có chính sách tránh lặp vô ích, ví dụ tạm giảm mức tối ưu hoặc đợi hồ sơ ổn định hơn.

## 9. Vòng lặp đang chạy và thay mã tại điểm an toàn

Với một vòng lặp rất dài, đợi hàm kết thúc rồi mới dùng mã tối ưu có thể làm lỡ cơ hội. Một số hệ thống hỗ trợ **on-stack replacement (OSR)**: chuyển một phần mã đang thực thi, thường tại một điểm được thiết kế sẵn trong vòng lặp, sang phiên bản khác mà vẫn giữ trạng thái cần thiết.

```text
Vòng lặp bắt đầu bằng mã cơ sở
        |
        v
  Nhiều lượt lặp → phát hiện mã nóng
        |
        v
  Biên dịch phiên bản vòng lặp tối ưu
        |
        v
  Đến điểm chuyển phù hợp (OSR entry)
        |
        v
  Chuyển trạng thái → tiếp tục ở mã tối ưu
```

OSR **không bắt buộc** trong mọi JIT và không phải cứ sinh mã mới là có thể thay thế bất kỳ vị trí CPU nào ngay lập tức. Hệ thống phải bảo đảm trạng thái sống của biến, điểm tiếp tục, ngữ nghĩa ngoại lệ, đồng bộ và những ràng buộc khác được bảo toàn.

Các hệ thống biên dịch ở luồng nền còn phải xử lý thời điểm một phiên bản mới sẵn sàng, cách thông báo cho các luồng đang chạy và khi nào có thể thu hồi phiên bản cũ. Việc **phát hành mã thực thi** liên quan cả đồng bộ trạng thái, quyền bộ nhớ và đôi khi thao tác đồng bộ cache chỉ thị tùy phần cứng.

## 10. Khác biệt giữa warm-up, tốc độ ổn định và độ trễ đuôi

Trong bài đo hiệu năng, hai lần chạy cùng chương trình có thể cho số liệu khác nhau vì tiến độ nóng lên (*warm-up*) và lịch biên dịch.

### Những giai đoạn thường thấy

| Giai đoạn | Điều có thể đang xảy ra | Hệ quả khi đo |
| --- | --- | --- |
| **Khởi động (startup)** | Nạp mã, khởi tạo hệ thống, thực thi bằng cấp tổng quát, có thể biên dịch một phần mã | Thời gian mở ứng dụng hoặc phản hồi đầu tiên có thể cao |
| **Nóng lên (warm-up)** | Thu thập hồ sơ, phát hiện điểm nóng, biên dịch và chuyển cấp | Throughput/latency thay đổi đáng kể giữa các đợt đo |
| **Ổn định tương đối (steady state)** | Đường mã phổ biến đã ở cấp phù hợp, ít thay đổi phiên bản hơn | Dễ so sánh hiệu quả thực thi dài hạn hơn |
| **Thay đổi tải/dữ liệu** | Kiểu dữ liệu hoặc nhánh phổ biến thay đổi, guard thất bại, hệ thống điều chỉnh | Có thể xuất hiện biến động hoặc đợt chậm tạm thời |

Không phải chương trình nào cũng đạt một trạng thái ổn định bền vững. Hệ thống đa thuê, tải theo mùa, máy chủ chạy nhiều loại yêu cầu hoặc chương trình ngắn có thể liên tục thay đổi profile.

### JIT nhanh hơn mỗi lượt nhưng vẫn có thể làm phản hồi chậm

Nếu biên dịch diễn ra trên đường xử lý yêu cầu, một yêu cầu có thể phải chờ biên dịch. Nếu biên dịch chạy nền, nó vẫn tiêu tốn CPU và bộ nhớ, có thể tranh chấp tài nguyên với luồng phục vụ. Vì vậy:

- **Throughput**: số công việc hoàn thành mỗi đơn vị thời gian có thể tăng sau warm-up.
- **Latency trung bình**: có thể giảm, nhưng phụ thuộc cả I/O, lập lịch và các thành phần khác.
- **Tail latency (p95/p99)**: có thể xấu đi trong đợt biên dịch, deopt, thu gom rác hoặc cạnh tranh CPU, dù mức trung bình tốt hơn.
- **Startup/cold start**: thường nhạy với chi phí chuẩn bị mã và bộ đếm hơn một máy chủ chạy nhiều giờ.

Không thể khẳng định «dùng JIT thì chắc chắn nhanh hơn AOT» hoặc «càng tối ưu càng tốt». Lựa chọn phải dựa vào mục tiêu: thời gian khởi động, hiệu năng ổn định, bộ nhớ, mức độ trễ chấp nhận được và sự đa dạng của workload.

## 11. Bảo toàn ngữ nghĩa: ranh giới không được vượt qua

Thay đổi đường thực thi là hợp lệ **chỉ khi hành vi quan sát được của chương trình vẫn tuân thủ ngữ nghĩa và hợp đồng hệ thống**. Điều này đặt ra các yêu cầu:

- **Đúng với mọi đầu vào hợp lệ**: profile phản ánh quá khứ, không thể dùng để bỏ hẳn trường hợp chưa thấy nếu chương trình vẫn cho phép.
- **Bảo toàn tác dụng phụ**: thứ tự và tính hiển thị của I/O, thao tác đồng bộ, cập nhật trạng thái và ngoại lệ phải tuân theo quy tắc áp dụng.
- **Chuyển trạng thái chính xác**: fallback/deopt không được làm mất giá trị sống, thực thi lại tác dụng phụ đã xảy ra hoặc bỏ qua tác dụng phụ bắt buộc.
- **Phối hợp với quản lý bộ nhớ**: nếu runtime có GC, mã được sinh ra phải cung cấp thông tin cần thiết cho việc tìm tham chiếu, di chuyển đối tượng và các điểm an toàn theo thiết kế.
- **Tôn trọng bảo vệ hệ điều hành/phần cứng**: vùng mã máy được sinh ra cần được cấp và cho phép thực thi bằng cơ chế hợp lệ; một số hệ thống sử dụng nguyên tắc không đồng thời ghi và thực thi cùng một vùng nhớ (W^X) hoặc chính sách sandbox tương ứng.

Ví dụ, việc thấy 1 triệu lần một biểu thức luôn nhận giá trị khác 0 **không cho phép** xóa bỏ xử lý trường hợp giá trị 0 nếu trường hợp này vẫn hợp lệ và có hành vi được định nghĩa. Trình biên dịch chỉ được loại bỏ kiểm tra khi có **chứng minh phù hợp** hoặc phải bảo vệ giả định bằng guard/fallback.

### Profile không phải là một mệnh lệnh

Hồ sơ thực thi là **bằng chứng thống kê** giúp dự đoán đâu là cơ hội tối ưu; nó không thay thế quy tắc ngữ nghĩa. «Nhánh này chưa từng xảy ra» có thể khiến hệ thống đặt nhánh đó sang đường chậm, nhưng không khiến nhánh ấy biến mất khỏi những trường hợp mà chương trình phải xử lý.

## 12. Ví dụ xuyên suốt: dịch vụ xử lý bản ghi

Xét một dịch vụ nhận bản ghi qua mạng và thực hiện phép tính phù hợp với từng dạng bản ghi. Giai đoạn đầu, 95% bản ghi là `NumericRecord`; sau một lần thay đổi nguồn gửi, tỉ lệ ấy giảm còn 30%.

### Trước khi biết profile

Dịch vụ sử dụng một đường tổng quát: xác định dạng bản ghi, tìm xử lý phù hợp rồi tạo kết quả. Đường này đúng cho cả `NumericRecord`, `TextRecord` và những dạng hợp lệ khác.

### Sau một khoảng thời gian chạy

Runtime quan sát vị trí xử lý được gọi rất thường xuyên và gần như luôn nhận `NumericRecord`. Nó quyết định chi phí biên dịch đáng bỏ ra, sinh một đường nhanh cho dạng đó và gắn guard để xử lý đúng các trường hợp khác.

### Khi tải thay đổi

Sau khi hệ thống đổi nguồn dữ liệu, nhiều lần gọi không còn thỏa guard. Tùy thiết kế, mỗi lần gọi có thể đi qua fallback; runtime có thể thu thập profile mới, chọn giữ đường tổng quát hoặc tạo phiên bản tối ưu cho phân phối đầu vào mới.

| Mốc | Quan sát | Quyết định khả dĩ | Rủi ro hiệu năng |
| --- | --- | --- | --- |
| Ban đầu | Chưa biết dạng phổ biến | Dùng mã tổng quát/cấp cơ sở | Mỗi lượt có thể chậm hơn |
| Nhiều lượt tiếp theo | `NumericRecord` chiếm 95% | Tạo mã chuyên biệt kèm guard | Tốn tài nguyên biên dịch |
| Sau khi đổi nguồn | `NumericRecord` chỉ còn 30% | Fallback nhiều hơn, theo dõi lại profile | Tăng chi phí guard/deopt |
| Khi đã ổn định | Phân phối mới rõ hơn | Giữ phiên bản tổng quát hoặc tối ưu lại | Có nguy cơ tối ưu quá mức rồi lại đổi tải |

Đây là **ví dụ về chính sách khả dĩ**, không phải đặc tả rằng mọi runtime sẽ đưa ra cùng quyết định hoặc đúng các ngưỡng phần trăm này. Giá trị cần học là cơ chế liên kết **quan sát → quyết định → biên dịch → kiểm tra giả định → điều chỉnh**.

## 13. Những đánh đổi và giới hạn quan trọng

| Lợi ích có thể có | Chi phí hoặc giới hạn |
| --- | --- |
| Tăng tốc đường mã nóng dựa trên hành vi thật | Cần CPU cho profiling và biên dịch |
| Chuyên biệt hóa theo phân phối dữ liệu hiện tại | Phân phối thay đổi có thể gây fallback/deopt |
| Trì hoãn tối ưu để giảm startup so với việc tối ưu mọi mã từ đầu | Đầu ra đầu tiên có thể chậm; cần thời gian warm-up |
| Biên dịch lại theo tải hoặc môi trường | Tăng độ phức tạp, nguy cơ biên dịch quá nhiều |
| Giữ nhiều phiên bản mã để chuyển cấp | Chiếm bộ nhớ **code cache**, tăng áp lực cache chỉ thị và quản lý vòng đời mã |
| Tự điều chỉnh khi ứng dụng hoạt động lâu | Chương trình ngắn có thể kết thúc trước khi thu hồi chi phí |

Với chương trình có ít mã chạy lặp lại, thời gian sống ngắn hoặc giới hạn bộ nhớ nghiêm ngặt, chi phí JIT có thể vượt lợi ích. Với dịch vụ lâu dài, lặp nhiều phép xử lý và có phân phối dữ liệu tương đối ổn định, JIT thích nghi có thể mang lại lợi ích lớn. Cả hai nhận định đều cần **đo trên workload đại diện**.

Một số môi trường hạn chế việc sinh mã thực thi động; khi đó hệ thống có thể dùng AOT, thông dịch hoặc giải pháp phù hợp với cơ chế bảo vệ nền tảng. Khả năng hỗ trợ JIT phụ thuộc môi trường triển khai chứ không chỉ phụ thuộc vào mã nguồn.

## 14. Đo lường JIT thích nghi như thế nào?

Một phép đo hợp lý nên xác định rõ điều cần tối ưu và cách tạo tải:

1. **Định nghĩa workload**: loại yêu cầu, kích thước dữ liệu, phân phối kiểu/nhánh, mức đồng thời, tỉ lệ I/O và thời lượng chạy.
2. **Phân biệt thời gian khởi động và thời gian ổn định**: đo cả *cold start*, warm-up và giai đoạn sau khi nhiều vùng mã đã được biên dịch.
3. **Đo nhiều lần**: tránh kết luận từ một lần chạy có nhiễu do hệ điều hành, tải máy, cache, GC hoặc lập lịch CPU.
4. **Theo dõi cả tài nguyên**: thời gian CPU của trình biên dịch, bộ nhớ mã sinh ra, số lần biên dịch/recompile, tần suất deopt, biến động độ trễ.
5. **Giữ phép so sánh công bằng**: cùng công việc, kết quả đúng, dữ liệu đầu vào tương đương và điều kiện phần cứng/môi trường được ghi nhận.
6. **Đánh giá khi phân phối thay đổi**: xem hiệu năng sau khi workload chuyển từ loại A sang B, đặc biệt với ứng dụng chạy lâu.

Một bảng đo tối thiểu có thể trông như sau:

| Chỉ số | Lý do đo |
| --- | --- |
| Thời gian đến kết quả đầu tiên | Kiểm tra chi phí startup và biên dịch ban đầu |
| Throughput sau warm-up | Đánh giá lợi ích lâu dài của mã tối ưu |
| p50 / p95 / p99 latency | Phân biệt hiệu năng điển hình và đợt chậm bất thường |
| CPU dành cho JIT / profiling | Biết tài nguyên tối ưu tiêu tốn |
| Bộ nhớ code cache và tổng RSS | Biết chi phí lưu mã và dấu chân bộ nhớ |
| Số lần deopt/recompile | Kiểm tra độ ổn định của giả định và chính sách |

**Cạm bẫy:** một benchmark chỉ lặp đi lặp lại một hàm với một dạng dữ liệu duy nhất có thể làm phiên bản chuyên biệt trông rất tốt, nhưng không phản ánh dịch vụ thực tế gặp nhiều dạng đầu vào. Ngược lại, chỉ đo vài yêu cầu đầu tiên dễ bỏ qua lợi ích sau warm-up. Cần chọn bộ số liệu phù hợp với mục tiêu vận hành thực tế.

### Cách diễn giải một kết quả minh họa

Giả sử phương án A trả phản hồi đầu tiên sau 30 ms, phương án B sau 70 ms; nhưng ở giai đoạn ổn định B đạt throughput cao hơn 40%. Nếu ứng dụng là công cụ chạy một thao tác rồi thoát, A có thể phù hợp hơn. Nếu ứng dụng là dịch vụ xử lý hàng triệu yêu cầu mỗi giờ, B có thể đáng cân nhắc; vẫn phải so sánh p99, bộ nhớ, chi phí biên dịch và độ ổn định trong tải thật. **Không chọn theo một chỉ số duy nhất.**

## 15. Phân biệt các khái niệm thường bị nhầm

| Nhận định | Đánh giá và giải thích |
| --- | --- |
| «Mã đã chạy thì không thể biên dịch được nữa.» | **Sai.** JIT tạo mã mới trong quá trình chương trình đang hoạt động. |
| «JIT luôn dùng hồ sơ thực thi để thích nghi.» | **Sai.** Có JIT chỉ biên dịch theo nhu cầu; thích nghi dựa trên profile là khả năng bổ sung. |
| «Chỉ có runtime của một ngôn ngữ cụ thể mới có JIT.» | **Sai.** JIT và biên dịch động cũng có thể xuất hiện trong bộ xử lý truy vấn, trình duyệt, bộ giả lập và các hệ thống thực thi khác. |
| «PGO luôn xảy ra lúc runtime.» | **Sai.** Hồ sơ có thể được thu ở lần chạy trước rồi dùng cho biên dịch AOT. |
| «Thấy 99% đầu vào thuộc loại A thì được bỏ loại B.» | **Sai.** Tối ưu phải giữ đúng hành vi hợp lệ, thường bằng guard và fallback. |
| «Deoptimization chứng tỏ chương trình tính sai.» | **Sai.** Đó có thể là cơ chế bình thường khi giả định hiệu năng không còn đúng. |
| «Hàm được gọi nhiều lần chắc chắn nên tối ưu ngay.» | **Chưa đủ dữ kiện.** Cần xét thời gian còn lại, chi phí biên dịch và lợi ích kỳ vọng. |
| «Biên dịch lại không ảnh hưởng request đang chạy.» | **Không thể khẳng định.** Dù biên dịch nền, CPU và bộ nhớ vẫn có thể bị tranh chấp; một số hệ thống còn phải chuyển phiên bản tại điểm phù hợp. |
| «JIT chắc chắn nhanh hơn AOT.» | **Sai.** Kết quả phụ thuộc workload, chính sách, compiler, mục tiêu startup và tài nguyên. |
| «Mã nóng luôn là hàm được gọi nhiều nhất.» | **Sai nếu tổng quát hóa.** Một vòng lặp hoặc hàm ít gọi nhưng nặng có thể là điểm nghẽn lớn. |

## 16. Tự kiểm tra và câu hỏi vận dụng

**Câu 1.** Một chương trình khởi động bằng mã ít tối ưu. Sau 10.000 lượt gọi, runtime biên dịch một hàm thành mã máy. Đây là JIT, adaptive optimization, hay cả hai? Cần thêm thông tin nào để kết luận?

**Câu 2.** Một phiên bản tối ưu được sinh vì các yêu cầu trước đó hầu hết mang dạng A. Khi nhận dạng B hợp lệ, runtime phải làm gì để giữ đúng ngữ nghĩa?

**Câu 3.** Một chương trình xử lý một tệp nhỏ rồi thoát sau 100 ms. Một lượt biên dịch tối ưu mất 40 ms và chỉ tiết kiệm vài ms trên toàn bộ phần xử lý còn lại. Có nên xem đây là tối ưu chắc chắn có lợi?

**Câu 4.** Một máy chủ đạt throughput tốt hơn sau warm-up nhưng p99 tăng đột biến khi đổi loại tải. Hãy nêu ít nhất hai thành phần hoặc hiện tượng cần quan sát.

**Câu 5.** Một trình biên dịch AOT sử dụng số liệu lấy từ lần chạy thử hôm trước để chọn nhánh tối ưu. Đây có phải là JIT của lần chạy hiện tại không? Nó có dùng ý tưởng profile-guided không?

**Câu 6.** Một vòng lặp dài đang chạy bằng mã cơ sở. Runtime đã biên dịch vòng lặp thành mã tối ưu nhưng hàm chứa vòng lặp chưa kết thúc. Kỹ thuật nào có thể cho phép chuyển sang mã mới tại điểm phù hợp?

### Gợi ý trả lời

1. **Chắc chắn là biên dịch trong lúc chạy (JIT)** nếu mã thực sự được biên dịch khi chương trình đang hoạt động. Để khẳng định tối ưu **thích nghi theo profile**, cần biết quyết định/chất lượng mã có dựa trên dữ liệu quan sát được (ví dụ số lượt gọi, nhánh, kiểu) hay không.
2. **Kiểm tra giả định** và có **đường xử lý đúng** cho B: fallback, deoptimization hoặc một phiên bản tương đương về ngữ nghĩa; không được âm thầm bỏ qua B.
3. **Không.** Chi phí 40 ms có thể lớn hơn toàn bộ thời gian tiết kiệm trước lúc chương trình kết thúc.
4. Kiểm tra **số lần guard thất bại/deoptimization**, **tái biên dịch**, **CPU do JIT tiêu thụ**, **GC**, tranh chấp tài nguyên và đường xử lý chậm theo phân phối tải.
5. **Không phải JIT của lần chạy hiện tại** vì biên dịch đã được thực hiện trước lần chạy. Nó vẫn là **tối ưu dựa trên hồ sơ thực thi (PGO)**.
6. **On-stack replacement (OSR)** nếu hệ thống hỗ trợ chuyển trạng thái tại điểm an toàn/phù hợp.

## 17. Ghi nhớ để áp dụng trong runtime nói chung

Một mô hình JIT thích nghi có thể được đọc theo chuỗi:

```text
Thực thi ban đầu
    ↓
Quan sát hành vi và phân phối dữ liệu thực tế
    ↓
Ước lượng lợi ích so với chi phí biên dịch
    ↓
Biên dịch / chuyên biệt hóa một phần mã
    ↓
Thực thi phiên bản mới có kiểm tra giả định
    ↓
Giữ nguyên, fallback, deopt hoặc tối ưu lại khi cần
```

Trong **runtime của chương trình và phần mềm nói chung**, **JIT** trả lời *khi nào mã được biên dịch*, còn **tối ưu thích nghi** trả lời *tại sao và dựa trên thông tin nào hệ thống quyết định thay đổi chiến lược thực thi*. Phối hợp hai khả năng này giúp chương trình học từ đường chạy thực tế về mặt **hiệu năng**, nhưng phải luôn bảo toàn hành vi đúng và kiểm soát chi phí đo đạc, biên dịch, chuyển phiên bản và bộ nhớ. Đây là nền tảng để hiểu các mô hình thông dịch, bytecode, tiered compilation, profiling và tối ưu thực thi trong nhiều loại phần mềm khác nhau.
