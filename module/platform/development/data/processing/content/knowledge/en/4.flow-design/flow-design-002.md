# Luồng tuyến tính, phân nhánh, hợp nhất và đồ thị phụ thuộc

> **Chương:** Thiết kế luồng  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Biểu diễn đúng đường đi của dữ liệu, quan hệ phụ thuộc giữa các công đoạn và điều kiện để tạo kết quả đáng tin cậy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện và thiết kế **luồng tuyến tính (linear pipeline)**, **phân nhánh (branching/fan-out)**, **hợp nhất (merging/fan-in)** và **đồ thị phụ thuộc (dependency graph)**.
2. Phân biệt **phân tuyến theo điều kiện**, **phát dữ liệu đến nhiều nhánh**, **nối tập dữ liệu (union)**, **ghép theo khóa (join)** và **gộp kết quả tổng hợp**.
3. Xác định quan hệ phụ thuộc, điều kiện kích hoạt, điểm đồng bộ, nhánh lỗi, đầu ra và bất biến đối soát của mỗi công đoạn.
4. Minh họa các dạng luồng bằng **Java Collections và Stream API** trên một batch hữu hạn.
5. Nhận biết ảnh hưởng của phân nhánh và hợp nhất đến tính đúng đắn, thứ tự, trạng thái, độ trễ, thông lượng, tài nguyên và khả năng khôi phục khi chuyển sang batch, streaming hoặc xử lý phân tán.

## 1. Từ các phép toán riêng lẻ đến thiết kế luồng

Trong **DATA_PROCESSING**, ta thực hiện chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu. Nhưng một pipeline không chỉ là danh sách những hàm `map()`, `filter()` hay `collect()`: **cách công đoạn nhận dữ liệu, rẽ nhánh, chờ nhau và kết hợp kết quả** cũng quyết định tính đúng đắn.

Giả sử hệ thống bán hàng nhận dữ liệu từ **WEB** và **STORE**, muốn lập báo cáo tổng doanh thu theo sản phẩm, phát cảnh báo giao dịch có giá trị lớn và ghi lại những bản ghi bị lỗi. Các nhu cầu xuất hiện cùng lúc:

- Dữ liệu từ hai nguồn cần được đưa về định dạng chung.
- Bản ghi không hợp lệ phải đi vào nhánh cách ly, không nhập vào doanh thu.
- Sự kiện gửi lại cần loại trùng trước khi tính các chỉ số.
- Báo cáo doanh thu có thể tính theo từng kênh rồi cộng kết quả theo SKU.
- Nhánh cảnh báo cần nhận được cùng những sự kiện hợp lệ, duy nhất.
- Báo cáo cuối phải chờ các kết quả mà nó phụ thuộc.

Đây là một **đồ thị xử lý**, có đoạn tuyến tính, đoạn phân nhánh và đoạn hợp nhất:

~~~mermaid
flowchart LR
    W["Nguồn WEB"] --> U["Union dữ liệu thô"]
    S["Nguồn STORE"] --> U
    U --> N["Chuẩn hóa"]
    N --> V{"Kiểm tra hợp lệ?"}
    V -->|Không| Q["Quarantine / đối soát lỗi"]
    V -->|Có| D["Loại trùng theo eventId"]
    D --> BW["Nhánh doanh thu WEB"]
    D --> BS["Nhánh doanh thu STORE"]
    D --> A["Nhánh cảnh báo"]
    BW --> M["Hợp nhất số liệu theo SKU"]
    BS --> M
    R["Danh mục SKU"] --> J["Join thông tin danh mục"]
    M --> J
    J --> F["Báo cáo cuối"]
    A --> F
~~~

Trong sơ đồ, `Union`, `Join`, `Hợp nhất số liệu` đều có nhiều đầu vào nhưng **không phải cùng một phép toán**. Từng loại có ngữ nghĩa riêng, sẽ được làm rõ ở các phần sau.

## 2. Luồng tuyến tính: từng công đoạn nối tiếp nhau

**Luồng tuyến tính (linear pipeline)** có đường đi chính gồm một chuỗi công đoạn. Đầu ra của bước trước là đầu vào của bước sau:

~~~mermaid
flowchart LR
    A["Dữ liệu nguồn"] --> B["Chuẩn hóa"]
    B --> C["Lọc dữ liệu"]
    C --> D["Biến đổi"]
    D --> E["Tổng hợp"]
    E --> F["Ghi kết quả"]
~~~

Ví dụ: đọc dòng CSV chứa `sku`, `quantity`, `unitPriceVnd`; cắt khoảng trắng, chuẩn mã SKU, loại bản ghi có số lượng không hợp lệ, tính `amount = quantity × unitPriceVnd`, cộng doanh thu theo SKU rồi ghi bảng kết quả.

| Công đoạn | Hợp đồng đầu vào | Hợp đồng đầu ra | Bất biến hoặc kiểm tra |
| --- | --- | --- | --- |
| Đọc | Tệp đúng schema/phiên bản | Các bản ghi thô | Ghi nhận tổng số dòng đã đọc |
| Chuẩn hóa | Chuỗi đầu vào có thể khác định dạng | Mã SKU nhất quán | Không thay đổi ý nghĩa khóa |
| Kiểm tra/lọc | Bản ghi chuẩn hóa | Bản ghi hợp lệ | Mọi bản ghi loại có lý do |
| Biến đổi | Số lượng và đơn giá hợp lệ | Số tiền từng bản ghi | Không tràn số hoặc sai đơn vị |
| Tổng hợp | Sự kiện hợp lệ duy nhất | Tổng tiền theo SKU | Tổng theo SKU khớp tổng theo sự kiện |
| Sink | Bảng số liệu và metadata | Bản công bố có phiên bản | Ghi lại không nhân đôi tác động |

### 2.1. Khi nào luồng tuyến tính phù hợp?

Luồng tuyến tính dễ mô tả và kiểm tra khi dữ liệu có **một đường xử lý chính**, mỗi bước có hợp đồng rõ ràng và ít nhu cầu dùng lại kết quả trung gian. Tuy nhiên:

- **Lọc trước khi ghi nhận lý do** có thể làm mất khả năng đối soát.
- **Tổng hợp trước khi loại trùng** có thể cộng một sự kiện hai lần.
- **Đổi đơn vị sau khi cộng dữ liệu khác đơn vị** có thể tạo kết quả không có nghĩa.
- **Chọn thứ tự các phép toán** cần dựa vào ngữ nghĩa, không chỉ vào khả năng viết code ngắn.

Một pipeline có nhánh lỗi vẫn có thể có **đường xử lý chính tuyến tính**. Mục tiêu thiết kế là thể hiện trung thực các đường dữ liệu quan trọng, không ép mọi trường hợp thành một chuỗi duy nhất.

## 3. Phân nhánh: một nguồn dữ liệu, nhiều đường xử lý

**Phân nhánh (branching/fan-out)** xuất hiện khi đầu ra của một công đoạn được đưa đến nhiều công đoạn phía sau. Có ít nhất hai kiểu cần phân biệt:

### 3.1. Phân tuyến loại trừ theo điều kiện

Một bản ghi được **phân loại vào đúng một trong các nhánh** theo một điều kiện đã định, ví dụ `valid` hoặc `invalid`:

~~~mermaid
flowchart TD
    A["Bản ghi chuẩn hóa"] --> B{"Hợp lệ?"}
    B -->|Có| C["Xử lý nghiệp vụ"]
    B -->|Không| D["Quarantine + reason"]
~~~

Ví dụ dùng Java:

~~~java
Map<Boolean, List<Sale>> routed = normalized.stream()
    .collect(Collectors.partitioningBy(sale -> isValid(sale)));
List<Sale> valid = routed.get(true);
List<Sale> invalid = routed.get(false);
~~~

Đây là **đoạn mã minh họa**; `Sale`, `normalized` và `isValid` sẽ được định nghĩa tùy chương trình cụ thể. Với một predicate tổng quát trả `true/false`, mỗi bản ghi được xếp vào một nhóm, nên có bất biến:

\[
N_{\text{input}}=N_{\text{valid}}+N_{\text{invalid}}
\]

Nếu thêm trạng thái *pending* hay *unknown*, phải định nghĩa các nhóm sao cho **đầy đủ và không chồng lấn**, hoặc mô tả rõ trường hợp một bản ghi thuộc nhiều nhóm. Không nên ngầm xem *unknown* là *valid*.

### 3.2. Phát cùng dữ liệu tới nhiều nhánh (broadcast/fan-out)

Một sự kiện bán hàng **hợp lệ, duy nhất** có thể đồng thời phục vụ tổng hợp doanh thu và kiểm tra giao dịch giá trị lớn:

~~~mermaid
flowchart TD
    A["Sự kiện hợp lệ đã loại trùng"] --> B["Tổng hợp doanh thu"]
    A --> C["Cảnh báo giá trị lớn"]
    A --> D["Thống kê số lượng"]
~~~

Trong ví dụ này, một sự kiện có thể xuất hiện ở **nhiều nhánh hợp lệ**. Không được cộng số bản ghi đầu ra của các nhánh rồi coi đó là số **sự kiện duy nhất** của nguồn.

**Lưu ý về Java Stream API:** một đối tượng `Stream` đã thực thi terminal operation không thể sử dụng lại. Muốn chạy nhiều phép tổng hợp trên cùng dữ liệu trong bộ nhớ, có thể giữ `List` hoặc một `Collection` hợp lệ, rồi tạo **stream mới cho mỗi nhánh**. Đây là cách mô phỏng phân nhánh, không phải cơ chế gửi sự kiện liên tục có bảo đảm giao nhận.

### 3.3. Phân nhánh theo khóa hoặc vùng dữ liệu

Ta cũng có thể phân luồng theo `channel`, `country`, `productId` hoặc `orderId` để xử lý khác nhau hoặc song song:

~~~java
Map<String, List<Sale>> byChannel = accepted.stream()
    .collect(Collectors.groupingBy(Sale::channel));
~~~

Nếu sau đó cần tổng hợp theo SKU trên **cả hai kênh**, phải có công đoạn hợp nhất phù hợp. Khi xử lý trạng thái theo một khóa, việc phân vùng còn phải giữ các bản ghi liên quan được xử lý nhất quán; không được tùy tiện thay đổi số worker làm đảo thứ tự nghiệp vụ.

### 3.4. Phân nhánh lỗi là một phần của đường dữ liệu

Với một pipeline có yêu cầu đối soát, nhánh lỗi cần ít nhất:

- Bản ghi gốc hoặc tham chiếu đến bản ghi gốc.
- Mã lý do (`INVALID_QUANTITY`, `UNKNOWN_SKU`, `EVENT_ID_CONFLICT`...).
- Thời điểm, nguồn, phiên bản hợp đồng và định danh tương quan.
- Trạng thái xử lý: mới phát hiện, chờ sửa, đã tái xử lý hoặc đã kết thúc theo quy tắc.

Chỉ đếm số lỗi rồi bỏ nội dung có thể khiến không thể sửa hoặc kiểm chứng báo cáo. Mặt khác, dữ liệu lỗi có thể chứa thông tin nhạy cảm; vùng cách ly cần kiểm soát truy cập và thời hạn lưu phù hợp.

## 4. Hợp nhất: nhiều đầu vào tạo một kết quả

Từ **hợp nhất (merge/fan-in)** có thể chỉ nhiều thao tác khác nhau. Hãy xác định chính xác hợp đồng trước khi triển khai.

| Kiểu hợp nhất | Ý nghĩa | Đầu ra | Ví dụ |
| --- | --- | --- | --- |
| **Union / concat** | Nối các bản ghi từ nhiều nguồn có schema tương thích | Tập bản ghi gồm mọi lần xuất hiện | Kết hợp sự kiện WEB và STORE |
| **Merge theo thứ tự** | Trộn các luồng đã sắp xếp theo một khóa/thời điểm | Một luồng theo quy tắc thứ tự đã chọn | Trộn hai dãy sự kiện có sequence |
| **Join** | Ghép bản ghi giữa hai nguồn theo khóa/điều kiện | Bản ghi được bổ sung thông tin | Gắn SKU với danh mục sản phẩm |
| **Fan-in tổng hợp** | Kết hợp các kết quả từng nhánh bằng quy tắc gộp | Một tổng hợp chung | Cộng doanh thu WEB và STORE theo SKU |
| **Barrier / đồng bộ phụ thuộc** | Đợi những kết quả cần thiết cùng hoàn thành | Tín hiệu hoặc đầu vào cho bước kế tiếp | Chỉ xuất báo cáo khi các nhánh bắt buộc xong |

### 4.1. Union không tự loại trùng

Giả sử:

~~~text
WEB:   [W-01, W-02, W-02]
STORE: [S-01, S-02]
Union: [W-01, W-02, W-02, S-01, S-02]
~~~

**Union theo ngữ nghĩa giữ mọi lần xuất hiện** vẫn chứa `W-02` hai lần. Nếu muốn loại trùng, cần một **công đoạn riêng** với khóa và quy tắc so sánh rõ ràng. Trong Java có thể mô phỏng nối hai nguồn bằng `Stream.concat(web.stream(), store.stream())`; gọi `distinct()` chỉ thích hợp khi định nghĩa `equals/hashCode` chính là ngữ nghĩa trùng mong muốn. Đối với giao dịch, thường cần khóa nghiệp vụ như `eventId` và chính sách xử lý xung đột.

Khi hai nguồn có schema khác nhau, cần **chuẩn hóa về schema chung hoặc gắn nhãn nguồn** trước khi union. Mã định danh trùng giữa hai nguồn chưa chắc là cùng sự kiện; phải xác định phạm vi duy nhất của ID.

### 4.2. Join khác fan-in cộng số liệu

Giả sử danh mục có:

| SKU | Nhóm hàng |
| --- | --- |
| PEN | STATIONERY |
| BOOK | BOOKS |

**Join** theo SKU thêm nhóm hàng vào bản ghi hoặc bảng tổng hợp. Join có thể làm tăng số dòng nếu khóa bên danh mục **không duy nhất**, vì một bản ghi đầu vào ghép với nhiều bản ghi tham chiếu. Với hợp đồng một SKU ↔ một nhóm hàng, nên kiểm tra tính duy nhất của bảng danh mục.

**Fan-in tổng hợp** lại nhận những tổng số đã tính riêng theo kênh rồi **cộng số lượng và doanh thu** cho cùng SKU:

| Nhánh | SKU | Số lượng | Doanh thu |
| --- | --- | ---: | ---: |
| WEB | PEN | 2 | 10.000 VND |
| WEB | BOOK | 1 | 20.000 VND |
| STORE | PEN | 3 | 15.000 VND |

Sau fan-in:

| SKU | Số lượng | Doanh thu |
| --- | ---: | ---: |
| PEN | 5 | 25.000 VND |
| BOOK | 1 | 20.000 VND |

Để hợp nhất được, các nhánh phải dùng **cùng định nghĩa doanh thu, đơn vị tiền, kỳ thời gian và quy tắc loại trùng**. Không thể cộng số liệu `USD` và `VND`, hoặc số liệu gộp và số liệu đã trừ hoàn tiền, mà không có phép chuyển đổi và quy tắc được thống nhất.

### 4.3. Khi nào có thể gộp các tổng hợp từng phần?

Phép cộng số lượng và tổng tiền có tính kết hợp về mặt toán học:

\[
(a+b)+c=a+(b+c)
\]

Vì vậy, có thể tổng hợp theo từng phân vùng rồi cộng các kết quả **nếu các đầu vào không bị tính trùng và sử dụng số học phù hợp**. Tuy nhiên, phép trừ trạng thái, lấy bản ghi mới nhất, trung bình cộng hoặc join theo thời gian cần chú ý hơn:

- **Trung bình cộng:** không cộng hai trung bình của hai nhánh rồi chia đôi nếu số phần tử khác nhau. Cần gộp cặp `(sum, count)`, sau đó tính `sum / count`.
- **Last-write-wins:** phải định nghĩa rõ version/timestamp đáng tin cậy và cách xử lý đồng hạng.
- **Join:** cần quy tắc quan hệ khóa, độ nhiều và khi không tìm thấy bản ghi.
- **Số thực dấu phẩy động:** thứ tự cộng có thể dẫn tới sai số làm tròn; tiền nên dùng kiểu số phù hợp như `long` với đơn vị nhỏ nhất và kiểm tra overflow, hoặc `BigDecimal`.

## 5. Đồ thị phụ thuộc: mô tả việc gì cần đợi việc gì

**Đồ thị phụ thuộc (dependency graph)** biểu diễn các công đoạn hoặc tác vụ thành **đỉnh (node)**, quan hệ bắt buộc trước/sau thành **cạnh có hướng (directed edge)**. Đồ thị giúp biết:

1. Bước nào có thể bắt đầu ngay và bước nào cần đầu ra của bước khác?
2. Hai nhánh nào độc lập và có thể chạy đồng thời?
3. Điểm nào phải **đợi** nhiều kết quả?
4. Khi một bước lỗi, những bước nào không còn đủ điều kiện chạy?
5. Công đoạn nào nằm trên đường xử lý chậm nhất và giới hạn thời gian hoàn tất?

Ví dụ mô tả theo tên tác vụ:

~~~mermaid
flowchart LR
    A["A: Đọc dữ liệu"] --> B["B: Chuẩn hóa"]
    B --> C["C: Kiểm tra"]
    C --> D["D: Tổng hợp theo WEB"]
    C --> E["E: Tổng hợp theo STORE"]
    C --> F["F: Phát cảnh báo"]
    D --> G["G: Gộp theo SKU"]
    E --> G
    G --> H["H: Báo cáo cuối"]
    F --> H
~~~

Ở đây, `G` phụ thuộc **cả D lẫn E**; `H` phụ thuộc **G và F**. D, E và F có thể được lên lịch độc lập **sau C**, tùy tài nguyên và cơ chế triển khai.

### 5.1. DAG và thứ tự topo

Với pipeline một lượt không có vòng lặp điều khiển, đồ thị thường là **đồ thị có hướng không chu trình (Directed Acyclic Graph, DAG)**. Một **thứ tự topo** hợp lệ là thứ tự mà mọi công đoạn chỉ xuất hiện **sau các công đoạn nó phụ thuộc**.

Với ví dụ trên, thứ tự `A, B, C, D, E, F, G, H` hợp lệ; `A, B, C, F, E, D, G, H` cũng hợp lệ. Nhưng `G` xuất hiện trước `D` hoặc `E` là sai quan hệ phụ thuộc.

**Đồ thị không tự thực thi:** DAG mô tả điều kiện trước/sau. Việc có chạy song song thật hay không phụ thuộc vào scheduler, số worker, tài nguyên và cách đồng bộ. Dùng Java `Stream API` không tự tạo scheduler cho một DAG nhiều công đoạn.

### 5.2. Phân biệt phụ thuộc dữ liệu và phụ thuộc điều khiển

| Loại phụ thuộc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Phụ thuộc dữ liệu** | Bước sau cần kết quả của bước trước | Tổng hợp cần bản ghi đã được loại trùng |
| **Phụ thuộc điều khiển** | Bước sau chỉ được chạy sau điều kiện hoặc phê duyệt | Chỉ công bố khi đối soát đạt |
| **Phụ thuộc nguồn ngoài** | Bước sau cần dữ liệu/dịch vụ tham chiếu sẵn sàng | Join cần snapshot danh mục phiên bản đúng |
| **Phụ thuộc thời gian** | Bước sau chờ mốc kỳ/window/watermark | Chốt báo cáo sau thời gian cho phép đến muộn |

Không phải mọi cạnh đều chuyển một tập bản ghi. Có cạnh biểu thị **điều kiện hoàn thành hoặc xác nhận**. Khi thiết kế, nên ghi rõ vì sao cạnh tồn tại và đầu ra gì phải được bảo đảm.

### 5.3. Đường găng (critical path) và thời gian hoàn tất

Giả sử thời gian xử lý theo giây trong một lần chạy batch:

| Tác vụ | A | B | C | D | E | F | G | H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Thời gian | 2 | 3 | 1 | 4 | 6 | 2 | 2 | 1 |

Giả định tài nguyên đủ để D, E, F chạy song song, không có chi phí điều phối và mọi đầu vào đã sẵn sàng. Sau `A→B→C`, ba nhánh tốn lần lượt **4, 6, 2 giây**. `G` đợi D và E, nên sau đó cần **2 giây**; `H` đợi G và F, cần thêm **1 giây**.

Thời gian hoàn tất lý tưởng theo đường găng `A→B→C→E→G→H` là:

\[
2+3+1+6+2+1=15\ \text{giây}
\]

Tổng thời gian các bước nếu chạy hoàn toàn tuần tự là 21 giây. **Tách nhánh chỉ rút ngắn thời gian nếu chúng thực sự có thể chạy đồng thời và không nghẽn tài nguyên dùng chung.** Nếu tăng quá nhiều nhánh làm sink hoặc CPU quá tải, độ trễ có thể tăng.

### 5.4. Đồ thị có chu trình thì sao?

Các quy trình có vòng phản hồi, retry hoặc xử lý lặp có thể được mô tả bằng đồ thị có chu trình. Tuy nhiên, nếu một hệ thống điều phối **yêu cầu DAG**, hãy biểu diễn một lần xử lý như DAG và đặt cơ chế lặp bên ngoài, hoặc dùng công đoạn/kiến trúc hỗ trợ iteration rõ ràng.

Không nên vẽ cạnh dữ liệu quay về công đoạn trước mà không quy định **điều kiện dừng, giới hạn retry, cách lưu trạng thái và ngữ nghĩa tính lại**: chu trình tùy tiện có thể tạo vòng lặp vô hạn hoặc nhân đôi tác động.

## 6. Thiết kế một đồ thị luồng từ yêu cầu nghiệp vụ

Một cách thiết kế có thể kiểm chứng là đi từ **hợp đồng dữ liệu** đến **các cạnh phụ thuộc**:

| Bước thiết kế | Câu hỏi cần trả lời | Kết quả mong đợi |
| --- | --- | --- |
| **1. Xác định source và sink** | Dữ liệu ở đâu? Báo cáo/cảnh báo cần những gì? | Danh sách đầu vào và đầu ra có schema |
| **2. Liệt kê phép biến đổi** | Cần normalize, validate, filter, dedup, join, aggregate nào? | Công đoạn có trách nhiệm rõ ràng |
| **3. Phân loại đường dữ liệu** | Bản ghi nào đi nhánh nào? Nhánh có độc quyền hay cùng nhận dữ liệu? | Điều kiện routing và fan-out |
| **4. Chọn kiểu hợp nhất** | Union bản ghi, join khóa hay cộng tổng từng nhánh? | Quy tắc fan-in và bất biến |
| **5. Vẽ quan hệ phụ thuộc** | Cần dữ liệu gì trước khi chạy? Có phải đợi nhánh nào? | DAG hoặc quy trình có chu trình đã kiểm soát |
| **6. Quy định lỗi và retry** | Nhánh lỗi, thiếu một nhánh, replay hoặc timeout xử lý ra sao? | Trạng thái thành công/tạm/thiếu và khả năng khôi phục |
| **7. Đặt chỉ số và kiểm chứng** | Đo tính đúng, latency, throughput, resource ra sao? | Bộ dữ liệu thử, đối soát và tiêu chí chấp nhận |

### 6.1. Mẫu mô tả hợp đồng một công đoạn

~~~yaml
stageId: aggregate_revenue_by_sku
input: "Các SALE hợp lệ, duy nhất, có sku và giá VND"
output: "revenueBySku: {sku, units, revenueVnd}"
dependsOn:
  - validated_and_deduplicated_sales
groupKey: sku
invariants:
  - "Mỗi eventId đóng góp tối đa một lần"
  - "Tổng revenueBySku bằng tổng số tiền của đầu vào đã chấp nhận"
onInvalidInput: "Không tổng hợp; chuyển tới nhánh cách ly theo mã lỗi"
onFailure: "Báo lỗi; không công bố kết quả cuối thiếu dữ liệu"
~~~

Đây chỉ là **mẫu tài liệu minh họa**, không phải file cấu hình bắt buộc của framework. Một điều khoản tương tự có thể được viết thành bảng hoặc schema riêng, miễn là rõ ràng và có thể kiểm tra.

### 6.2. Không có một nơi hợp nhất duy nhất cho mọi thứ

Một pipeline có thể cần nhiều điểm hợp nhất: `Union` để gom dữ liệu các nguồn, `Join` để bổ sung danh mục, `fan-in` để cộng từng phần và `barrier` để chờ xác nhận đối soát. Nên đặt tên rõ:

- `union_source_events`
- `join_product_catalog`
- `merge_channel_revenue`
- `wait_for_metrics_and_alerts`

Tên công đoạn diễn tả **ngữ nghĩa** sẽ dễ kiểm tra hơn tên chung chung như `merge1`.

## 7. Ví dụ Java 17: luồng tuyến tính, phân nhánh và fan-in

Ví dụ dùng **hai nguồn dữ liệu hữu hạn** WEB và STORE; mỗi bản ghi bán hàng có `eventId`, kênh, SKU, số lượng và đơn giá VND. Bảng danh mục sản phẩm dùng để kiểm tra SKU và bổ sung nhóm hàng.

### 7.1. Dữ liệu đầu vào và kết quả cần đạt

| Nguồn | `eventId` | SKU | Số lượng | Đơn giá | Xử lý |
| --- | --- | --- | ---: | ---: | --- |
| WEB | W-01 | ` pen ` | 2 | 5.000 VND | Hợp lệ; chuẩn hóa SKU |
| WEB | W-02 | BOOK | 1 | 20.000 VND | Hợp lệ; đủ điều kiện cảnh báo |
| WEB | W-02 | BOOK | 1 | 20.000 VND | Gửi lại cùng sự kiện |
| STORE | S-01 | PEN | 3 | 5.000 VND | Hợp lệ |
| STORE | S-02 | rỗng | 1 | 10.000 VND | Không hợp lệ |
| STORE | S-03 | UNKNOWN | 1 | 4.000 VND | Không có SKU trong danh mục |

Quy tắc:

- `eventId` được giả định **duy nhất trong toàn bộ hai nguồn**. Nếu ID chỉ duy nhất trong từng nguồn, phải dùng khóa ghép `(source, eventId)` hoặc namespace khác.
- Chỉ nhận `WEB` và `STORE`; SKU được cắt khoảng trắng, viết hoa bằng `Locale.ROOT`; số lượng > 0 và giá ≥ 0.
- Đơn giá tính bằng **VND nguyên**; kiểm tra tràn số.
- Bản ghi trùng ID và cùng nội dung chuẩn hóa: chỉ tính một lần; ID trùng nhưng payload khác: cách ly **xung đột**.
- Sau loại trùng, phân nhánh tính tổng theo kênh và cảnh báo giao dịch có số tiền **ít nhất 20.000 VND**.
- Tổng doanh thu hai kênh được **fan-in theo SKU**. Danh mục gắn nhóm hàng để hiển thị.

Kết quả mong đợi: **6 bản ghi đầu vào = 3 sự kiện hợp lệ duy nhất + 1 duplicate + 2 bản ghi cách ly**. Doanh thu **PEN = 25.000 VND**, **BOOK = 20.000 VND**, tổng **45.000 VND**; cảnh báo sự kiện **W-02**.

### 7.2. Mã hoàn chỉnh

Lưu thành **FlowDesignDemo.java** và chạy với **Java 17 trở lên**:

~~~java
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FlowDesignDemo {
    record Sale(
        String eventId, String channel, String sku,
        long quantity, long unitPriceVnd
    ) {}

    record Metric(long units, long revenueVnd) {
        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    static String normalizedCode(String value) {
        return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
    }

    static Sale normalize(Sale raw) {
        return new Sale(
            raw.eventId() == null ? "" : raw.eventId().trim(),
            normalizedCode(raw.channel()),
            normalizedCode(raw.sku()),
            raw.quantity(),
            raw.unitPriceVnd()
        );
    }

    static boolean valid(
        Sale sale, Map<String, String> categoryBySku
    ) {
        if (sale.eventId().isBlank()
            || !Set.of("WEB", "STORE").contains(sale.channel())
            || !categoryBySku.containsKey(sale.sku())
            || sale.quantity() <= 0
            || sale.unitPriceVnd() < 0) {
            return false;
        }
        try {
            Math.multiplyExact(sale.quantity(), sale.unitPriceVnd());
            return true;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    public static void main(String[] args) {
        Map<String, String> categoryBySku = Map.of(
            "PEN", "STATIONERY",
            "BOOK", "BOOKS"
        );

        List<Sale> web = List.of(
            new Sale("W-01", "WEB", " pen ", 2, 5000),
            new Sale("W-02", "WEB", "BOOK", 1, 20000),
            new Sale("W-02", "WEB", "BOOK", 1, 20000)
        );
        List<Sale> store = List.of(
            new Sale("S-01", "STORE", "PEN", 3, 5000),
            new Sale("S-02", "STORE", "", 1, 10000),
            new Sale("S-03", "STORE", "UNKNOWN", 1, 4000)
        );

        // Hai source -> union -> stage chuan hoa (tuyen tinh).
        List<Sale> normalized = Stream.concat(
            web.stream(), store.stream()
        ).map(FlowDesignDemo::normalize).toList();

        // Branch routing: moi ban ghi thuoc mot nhom true/false.
        Map<Boolean, List<Sale>> routed = normalized.stream()
            .collect(Collectors.partitioningBy(
                sale -> valid(sale, categoryBySku)
            ));
        List<Sale> quarantine = new ArrayList<>(routed.get(false));

        // Stage loai trung: tranh nhan ban ghi replay la su kien moi.
        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int duplicates = 0;
        for (Sale sale : routed.get(true)) {
            Sale previous = uniqueById.putIfAbsent(sale.eventId(), sale);
            if (previous != null) {
                if (previous.equals(sale)) {
                    duplicates++;
                } else {
                    quarantine.add(sale); // Trong thuc te gan reason CONFLICT.
                }
            }
        }

        // Fan-out theo channel: moi nhom tinh metric cuc bo.
        Map<String, List<Sale>> byChannel = uniqueById.values().stream()
            .collect(Collectors.groupingBy(
                Sale::channel, TreeMap::new, Collectors.toList()
            ));

        Map<String, Metric> totalBySku = new TreeMap<>();
        for (List<Sale> branch : byChannel.values()) {
            Map<String, Metric> partial = branch.stream()
                .collect(Collectors.toMap(
                    Sale::sku,
                    sale -> new Metric(
                        sale.quantity(),
                        Math.multiplyExact(
                            sale.quantity(), sale.unitPriceVnd()
                        )
                    ),
                    Metric::plus,
                    TreeMap::new
                ));

            // Fan-in tong hop: cong cac metric cua cung SKU.
            partial.forEach((sku, metric) ->
                totalBySku.merge(sku, metric, Metric::plus)
            );
        }

        // Nhanh broadcast doc lap: canh bao ban ghi gia tri lon.
        List<String> alerts = uniqueById.values().stream()
            .filter(sale -> Math.multiplyExact(
                sale.quantity(), sale.unitPriceVnd()
            ) >= 20_000L)
            .map(Sale::eventId)
            .sorted()
            .toList();

        // Join/lookup danh muc SKU cho dau ra cuoi.
        totalBySku.forEach((sku, metric) ->
            System.out.printf(
                "%s (%s): units=%d revenue=%d VND%n",
                sku, categoryBySku.get(sku),
                metric.units(), metric.revenueVnd()
            )
        );
        System.out.printf(
            "input=%d accepted=%d duplicate=%d quarantine=%d%n",
            normalized.size(), uniqueById.size(),
            duplicates, quarantine.size()
        );
        System.out.println("alerts=" + alerts);

        // Kiem chung ket qua trong pham vi batch vi du.
        long revenue = totalBySku.values().stream()
            .mapToLong(Metric::revenueVnd)
            .reduce(0L, Math::addExact);
        if (normalized.size()
                != uniqueById.size() + duplicates + quarantine.size()
            || revenue != 45_000L
            || !new Metric(5, 25_000).equals(totalBySku.get("PEN"))
            || !new Metric(1, 20_000).equals(totalBySku.get("BOOK"))
            || !alerts.equals(List.of("W-02"))) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }
    }
}
~~~

Chạy:

~~~bash
javac FlowDesignDemo.java
java FlowDesignDemo
~~~

Kết quả ổn định theo dữ liệu minh họa:

~~~text
BOOK (BOOKS): units=1 revenue=20000 VND
PEN (STATIONERY): units=5 revenue=25000 VND
input=6 accepted=3 duplicate=1 quarantine=2
alerts=[W-02]
~~~

### 7.3. Đối chiếu mã với sơ đồ luồng

| Thành phần thiết kế | Đoạn mã liên quan | Ý nghĩa |
| --- | --- | --- |
| **Union nguồn** | `Stream.concat(web.stream(), store.stream())` | Nối hai nguồn hữu hạn, giữ cả bản ghi gửi lại |
| **Luồng tuyến tính** | `map(FlowDesignDemo::normalize)` | Chuẩn hóa từng bản ghi trước kiểm tra |
| **Routing loại trừ** | `partitioningBy(valid)` | Tách hợp lệ và cách ly; mỗi bản ghi vào một nhóm |
| **Loại trùng** | `putIfAbsent` theo `eventId` | Bảo đảm mỗi ID hợp lệ tác động một lần trong batch |
| **Phân nhánh theo kênh** | `groupingBy(Sale::channel)` | Tách WEB/STORE để tính metric riêng |
| **Fan-in** | `totalBySku.merge(..., Metric::plus)` | Cộng metric của cùng SKU từ các nhánh |
| **Nhánh broadcast** | Stream mới từ `uniqueById.values()` | Cùng dữ liệu đã loại trùng phục vụ cảnh báo |
| **Join danh mục** | `categoryBySku.get(sku)` | Bổ sung nhóm hàng để hiển thị |
| **Barrier đối soát** | Kiểm tra các bất biến cuối chương trình | Chỉ chấp nhận kết quả khi số liệu phù hợp |

Ví dụ dùng **batch và cấu trúc dữ liệu trong bộ nhớ**. Việc tách nhánh thành `List` và gọi các stream liên tiếp **không có nghĩa các nhánh thực sự chạy đồng thời**. Java Stream API là công cụ biểu đạt các phép xử lý; streaming liên tục, chạy phân tán, queue và checkpoint đòi hỏi thiết kế vận hành bổ sung.

**Giới hạn của ví dụ:** nhánh `quarantine` chỉ giữ bản ghi chưa ghi mã lỗi và chưa lưu bền vững; join dùng snapshot danh mục đơn giản; `eventId` được giả định duy nhất trên cả hai nguồn. Khi có nhiều sự kiện hợp lệ cùng `eventId` nhưng payload khác, ứng dụng thực phải ghi rõ nguyên nhân xung đột và xử lý tiếp. Nên lưu bản ghi nguồn, phiên bản hợp đồng, dữ liệu tham chiếu và metadata để tái chạy đúng; không nên coi bộ nhớ của một lần chạy là trạng thái loại trùng bền vững.

## 8. Batch, streaming và phân tán: cùng sơ đồ, khác cách vận hành

### 8.1. Batch

Với batch hữu hạn, có thể đọc đủ dữ liệu, tạo các dataset trung gian rồi ghép kết quả từng nhánh. Một báo cáo cuối ngày thường cần:

- Xác định **batchId**, kỳ dữ liệu, snapshot nguồn và danh mục tham chiếu.
- Đảm bảo nhánh bắt buộc đã hoàn tất **trước khi công bố** số liệu chính thức.
- Nếu một nhánh thất bại, ghi trạng thái thất bại hoặc tạm thời, không công bố bảng tổng thiếu một phần như kết quả đầy đủ.
- Hỗ trợ **chạy lại (rerun)** với kết quả giống nhau và ghi sink không gây nhân đôi dữ liệu.

Một pipeline batch phân tán có thể thực hiện map/partial aggregate trên nhiều nút rồi hợp nhất. Khi đó chi phí shuffle, dung lượng dữ liệu trung gian và độ lệch phân bố khóa ảnh hưởng trực tiếp đến tốc độ.

### 8.2. Streaming liên tục

Ở streaming, nguồn dữ liệu có thể **không có điểm kết thúc**, nên không thể chờ “mọi sự kiện đã đến” trước khi chạy fan-in hoặc join. Hợp đồng thường cần:

| Vấn đề | Câu hỏi thiết kế |
| --- | --- |
| **Thời gian** | Dùng event time, ingestion time hay processing time? |
| **Cửa sổ** | Tumbling, sliding hay session window? Biên cửa sổ theo múi giờ nào? |
| **Watermark** | Khi nào có thể công bố cửa sổ; xử lý sự kiện quá muộn ra sao? |
| **Join giữa luồng** | Ghép theo khóa và khoảng thời gian nào; giữ state bao lâu? |
| **Fan-in** | Hai nhánh được đồng bộ theo cùng kỳ/window/version hay cập nhật bất đồng bộ? |
| **Phát lại** | Một sự kiện chạy qua nhiều nhánh có làm sink nhận tác động trùng không? |
| **Backpressure** | Khi một nhánh chậm, nguồn và nhánh còn lại sẽ chịu điều tiết thế nào? |
| **Khôi phục** | State, checkpoint và kết quả sink được khôi phục nhất quán ra sao? |

Ví dụ doanh thu mỗi cửa sổ **[10:00, 10:05)** theo event time. Sự kiện của WEB xảy ra lúc 10:04 nhưng tới lúc 10:08 vẫn thuộc cửa sổ 10:00–10:05; pipeline cần chính sách dữ liệu muộn. Một nhánh đã chốt ở 10:06 trong khi nhánh kia đang chờ bản ghi 10:04 có thể khiến báo cáo cuối **thiếu**, nếu không có hợp đồng về watermark, thời gian chờ hoặc cập nhật lại kết quả.

**Union hai stream không bảo đảm thứ tự toàn cục**: thời điểm đến của các sự kiện có thể xen kẽ. Nếu cần cập nhật trạng thái theo `orderId`, hãy thiết kế thứ tự logic và phân vùng theo khóa thay vì trông chờ thứ tự vật lý của phép merge.

### 8.3. Xử lý phân tán

Một đồ thị có nhiều nhánh không đồng nghĩa tự động chạy phân tán. Khi có nhiều máy/nút xử lý, cần xem:

1. **Phân vùng:** dữ liệu cùng khóa được gửi đến đâu; thay đổi số worker có ảnh hưởng thứ tự/trạng thái?
2. **Fan-out:** một sự kiện có phải được chuyển đến mọi consumer cần nó không; cách xác nhận đã nhận?
3. **Fan-in:** kết quả từng phân vùng được đánh dấu bằng window/version nào để tránh gộp sai kỳ?
4. **Nút chậm và skew:** một khóa nóng có thể khiến một nhánh chậm hơn hẳn các nhánh khác.
5. **Retry:** khi một node thất bại, phần đã hoàn thành phải được phát lại an toàn và sink xử lý idempotent.
6. **Chi phí tài nguyên:** số nhánh tăng có thể tăng mạng, RAM, lưu trạng thái, checkpoint và chi phí điều phối.

### 8.4. Những lựa chọn khi một nhánh thất bại

| Chính sách | Ý nghĩa | Phù hợp khi |
| --- | --- | --- |
| **Fail whole report** | Không công bố báo cáo cuối nếu nhánh bắt buộc lỗi | Báo cáo tài chính, đối soát cần đủ dữ liệu |
| **Partial with explicit status** | Công bố tạm kèm cờ `INCOMPLETE` và danh sách nhánh thiếu | Dashboard hỗ trợ ra quyết định có chấp nhận dữ liệu tạm |
| **Retry/backoff** | Thử lại lỗi tạm thời trong giới hạn | Phụ thuộc API/DB gián đoạn |
| **Quarantine selected records** | Tách dữ liệu vi phạm hợp đồng, tiếp tục dữ liệu đạt | Lỗi bản ghi được phép xử lý tách biệt |
| **Recompute/upsert** | Tính lại và thay kết quả theo version/window | Late events hoặc nhánh muộn được hợp đồng hỗ trợ |

Không có chính sách chung cho mọi pipeline. Quy tắc phải nêu rõ **kết quả nào là tạm**, **kết quả nào là cuối**, và **ai hoặc hệ thống nào sử dụng chúng**.

## 9. Kiểm chứng thiết kế đồ thị trước khi đưa vào vận hành

Đồ thị hợp lệ về cú pháp chưa chắc cho kết quả đúng. Một bộ kiểm chứng nên bao gồm:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Một sự kiện hợp lệ từ WEB | Đi đúng nhánh nghiệp vụ; được tính một lần |
| Một sự kiện hợp lệ từ STORE | Kết quả được fan-in theo SKU phù hợp |
| Một sự kiện trùng | Không làm doanh thu tăng; `duplicate_count` tăng |
| SKU không có trong danh mục | Đi nhánh lỗi với mã lý do, không tham gia tổng |
| Sự kiện giá trị lớn | Được tính doanh thu và xuất hiện ở nhánh cảnh báo |
| Một bản ghi qua nhiều nhánh broadcast | Không bị coi thành nhiều sự kiện nguồn khác nhau |
| Fan-in hai nhánh có cùng SKU | Tổng units/revenue bằng tổng các metric nhánh |
| Fan-in hai nhánh khác đơn vị/kỳ | Bị phát hiện là không tương thích; không cộng âm thầm |
| Một nhánh chậm hoặc thiếu | Báo cáo chờ hoặc đánh dấu tạm đúng chính sách |
| Một nhánh lỗi sau khi nhánh khác ghi sink | Khôi phục/ghi lại không nhân đôi tác động |
| Đổi partition hoặc worker count | Giữ bất biến theo khóa, không bỏ sót/trùng |
| Event time đến muộn | Thuộc đúng window và tạo bản sửa đổi nếu hợp đồng cho phép |

### 9.1. Chỉ số quan sát theo công đoạn và cạnh

| Nhóm | Chỉ số ví dụ | Mục đích |
| --- | --- | --- |
| **Đầu vào và đối soát** | `input_count`, `valid_count`, `duplicate_count`, `quarantine_count` | Biết mọi bản ghi đi đâu |
| **Theo nhánh** | `branch_input_count`, `branch_output_count`, `branch_error_count` | Phát hiện nhánh thiếu dữ liệu hoặc lỗi |
| **Theo hợp nhất** | `merge_pending`, `window_version`, `join_miss_count` | Phát hiện chờ nhánh hoặc join không đầy đủ |
| **Độ trễ** | `stage_duration`, `queue_wait`, `end_to_end_p95`, `data_freshness` | Xác định đường găng và độ mới |
| **Thông lượng** | `arrival_rate`, `completed_rate`, `consumer_lag` | Phát hiện tồn đọng |
| **Tài nguyên** | CPU, heap/GC, disk I/O, network, state size | Tìm nút thắt, kiểm soát chi phí |
| **Phục hồi** | `retry_count`, `checkpoint_age`, `recovery_time` | Đánh giá tính đúng khi có lỗi |

**Đối soát cần đúng ngữ nghĩa của phân nhánh:**

- Với nhánh **loại trừ**, tổng số đầu ra các nhánh cộng lại bằng số đầu vào nếu mỗi bản ghi được phân loại đúng một lần.
- Với nhánh **broadcast**, tổng đầu ra các nhánh có thể **lớn hơn** số sự kiện nguồn và đó là hành vi mong đợi.
- Với **union**, số bản ghi đầu ra trước lọc bằng tổng số bản ghi từ các nguồn, kể cả bản ghi trùng (theo ngữ nghĩa giữ mọi lần xuất hiện).
- Với **join**, số dòng đầu ra phụ thuộc vào độ nhiều của quan hệ khóa và kiểu join; không được mặc định giữ nguyên số dòng.
- Với **aggregation**, số nhóm đầu ra thường ít hơn số bản ghi nguồn; nên đối soát **đại lượng tổng** và số sự kiện đã đóng góp, không dựa riêng vào số dòng.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Một pipeline phải là chuỗi thẳng.” | Có thể rẽ nhánh, hợp nhánh, nhiều source/sink và quan hệ phụ thuộc. |
| “Mọi nhánh đều loại trừ nhau.” | Phân tuyến theo điều kiện có thể loại trừ, còn broadcast cho nhiều nhánh cùng nhận một sự kiện. |
| “Union tự loại trùng.” | Nối nguồn có thể giữ bản ghi trùng; dedup cần khóa và hợp đồng riêng. |
| “Join và merge đều là cộng dữ liệu.” | Join ghép bản ghi theo quan hệ; fan-in aggregation cộng kết quả; union nối bản ghi. |
| “Một SKU join với danh mục sẽ luôn có đúng một dòng.” | Nếu danh mục có nhiều bản ghi cùng khóa, join có thể nhân dòng. |
| “Có DAG thì các nhánh chạy song song.” | Đồ thị mô tả phụ thuộc; scheduler và tài nguyên quyết định thực thi. |
| “Gộp trung bình của hai nhánh bằng trung bình hai con số.” | Cần gộp tổng và số lượng nếu cỡ mẫu khác nhau. |
| “Java `stream()` là event streaming.” | Java Stream API trên List không tự có luồng sự kiện vô hạn, state hay backpressure. |
| “Báo cáo có thể công bố khi nhánh nhanh nhất xong.” | Phải biết báo cáo phụ thuộc nhánh nào và chính sách khi nhánh khác chưa hoàn tất. |
| “Tăng worker luôn tăng hiệu năng.” | Có thể nghẽn tại fan-in, partition nóng, mạng, checkpoint hoặc sink. |

## 11. Tự kiểm tra

### Câu hỏi

1. Pipeline nhận dữ liệu từ hai nguồn WEB và STORE, mỗi nguồn có 10 bản ghi. Nếu union giữ mọi lần xuất hiện, đầu ra ngay sau union có bao nhiêu bản ghi? Nếu hai bản ghi là cùng một sự kiện, có tự biến thành 19 không?
2. Sau xác thực, một sự kiện vừa cần đi vào tính doanh thu vừa cần kiểm tra gian lận. Đây là phân tuyến loại trừ hay broadcast? Vì sao?
3. Nhánh WEB có `PEN: 2 sản phẩm, 10.000 VND`; STORE có `PEN: 3 sản phẩm, 15.000 VND`. Fan-in tổng hợp cho PEN là gì?
4. Hai phân vùng có trung bình nhiệt độ là **20°C từ 2 bản ghi** và **30°C từ 8 bản ghi**. Trung bình kết hợp đúng là bao nhiêu? Vì sao không lấy `(20+30)/2`?
5. Trong DAG `A→B`, `A→C`, `B→D`, `C→D`, D có được chạy sau khi B xong nhưng C chưa xong không? Một thứ tự topo hợp lệ là gì?
6. Báo cáo ngày chỉ nhận kết quả sau hai nhánh WEB/STORE. Khi STORE lỗi, có được công bố kết quả của WEB như báo cáo đầy đủ không?
7. Khi streaming, một sự kiện có event time 10:04 nhưng nhận lúc 10:08; cửa sổ [10:00, 10:05) đã công bố. Thiết kế cần quy định điều gì?
8. Vì sao tăng số worker ở nhánh đầu chưa chắc rút ngắn thời gian báo cáo nếu bước fan-in hoặc sink đang nghẽn?

### Đáp án gợi ý

1. **20 bản ghi** ngay sau union; việc loại trùng là một công đoạn khác có quy tắc nhận diện sự kiện, không tự xảy ra.
2. **Broadcast/fan-out** vì cùng sự kiện hợp lệ được dùng cho cả hai mục tiêu, chứ không bị phân tuyến độc quyền.
3. **PEN: 5 sản phẩm, 25.000 VND**, với giả định hai nhánh không tính trùng và dùng cùng quy tắc doanh thu.
4. **28°C**, vì tổng theo trọng số là `(20×2 + 30×8)/(2+8) = 28`. Mỗi trung bình phải đi cùng số lượng mẫu.
5. **Không**, D phải đợi cả B và C. Một thứ tự topo hợp lệ là `A, B, C, D`; cũng có thể `A, C, B, D`.
6. **Không** nếu hợp đồng yêu cầu báo cáo đầy đủ; chỉ công bố tạm khi đã có chính sách và gắn nhãn `INCOMPLETE`.
7. Cần quy định **event time, watermark, allowed lateness, cửa sổ, bản sửa đổi/upsert hay kênh sự kiện quá muộn**.
8. Vì thời gian hoàn tất còn phụ thuộc vào **đường găng và năng lực của điểm gộp/sink**; xử lý nhanh thêm một nhánh không giúp nếu nhánh khác hoặc công đoạn chung đang giới hạn tốc độ.

## Ghi nhớ

- **Luồng tuyến tính:** mỗi công đoạn chính nhận kết quả công đoạn trước, phù hợp khi có một đường xử lý tuần tự.
- **Phân nhánh:** có thể **phân tuyến loại trừ** hoặc **phát cùng dữ liệu đến nhiều nơi**; cần đối soát theo đúng kiểu nhánh.
- **Hợp nhất:** phân biệt **union/concat**, **join**, **gộp các tổng hợp từng phần** và **đợi nhiều điều kiện hoàn thành**.
- **Đồ thị phụ thuộc:** chỉ rõ bước nào phụ thuộc bước nào; với DAG, thứ tự topo phải tôn trọng các cạnh, còn thời gian hoàn tất phụ thuộc đường găng và tài nguyên.
- **Tính đúng đắn:** phụ thuộc vào khóa, loại trùng, đơn vị, ngữ nghĩa phép gộp và sự đầy đủ các nhánh, không chỉ vào việc sơ đồ chạy hết.
- **Batch, streaming, phân tán:** cần bổ sung hợp đồng về trạng thái, cửa sổ thời gian, dữ liệu muộn, backpressure, lỗi, retry, checkpoint và kiểm chứng kết quả.

Trong **DATA_PROCESSING**, thiết kế một pipeline tốt là làm rõ **dữ liệu chảy theo đường nào, tại sao phải tách hay hợp nhất ở đó, kết quả nào cần đợi và điều kiện nào chứng minh đầu ra đúng**. Khi những quan hệ này được mô tả rõ, việc hiện thực bằng **Java Collections và Stream API** hoặc mở rộng sang xử lý batch, streaming, phân tán sẽ có nền tảng nhất quán.
