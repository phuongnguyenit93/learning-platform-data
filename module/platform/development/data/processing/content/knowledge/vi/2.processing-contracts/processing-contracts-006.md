# Xác định yêu cầu về thứ tự và độ mới dữ liệu

> **Chương:** Hợp đồng xử lý  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Quy định rõ dữ liệu phải được áp dụng theo thứ tự nào, kết quả được phép trễ bao lâu và xử lý ra sao khi dữ liệu đến muộn, thiếu hoặc bị gửi lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thứ tự xảy ra sự kiện**, **thứ tự nhận**, **thứ tự xử lý** và **thứ tự công bố kết quả**.
2. Chọn yêu cầu thứ tự thích hợp: không cần thứ tự, theo từng khóa, theo phân vùng hoặc thứ tự toàn cục; nêu được chi phí của mỗi lựa chọn.
3. Xác định rõ **khóa sắp thứ tự, số thứ tự (sequence), cơ chế xử lý sự kiện đến sai thứ tự, trùng và thiếu** trong một hợp đồng xử lý.
4. Phân biệt **độ trễ (latency)**, **độ mới của kết quả (freshness)**, **độ chậm so với nguồn (lag)** và **mức hoàn tất theo thời gian sự kiện (watermark)**.
5. Viết yêu cầu có thể đo và kiểm chứng cho batch hoặc streaming; thực hành kiểm tra thứ tự bằng Java Collections và Stream API.

## 1. Vì sao thứ tự và độ mới là một phần của hợp đồng xử lý?

Trong **DATA_PROCESSING**, pipeline có thể chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu. Nhưng trước khi chọn thao tác Java Collections, Stream API hay hệ thống streaming/phân tán, cần biết **ngữ nghĩa của đầu ra**:

- Khi hai sự kiện đến ngược thứ tự, kết quả có được phép khác không?
- Sự kiện đến muộn thuộc báo cáo nào và làm thay đổi kết quả đã công bố hay không?
- Sau bao lâu dashboard phải nhìn thấy bản ghi hợp lệ?
- Nếu không có dữ liệu mới, đó là nguồn đang yên lặng hay pipeline đã bị kẹt?
- Nếu thiếu một sự kiện trung gian, pipeline nên đợi, báo thiếu hay vẫn công bố trạng thái tạm?

Ví dụ, tồn kho hiện tại của mặt hàng `PEN` là **10**. Nguồn phát hai thao tác theo đúng thứ tự nghiệp vụ:

| Sequence | Thao tác | Ý nghĩa |
| ---: | --- | --- |
| 101 | `SET(20)` | Kiểm kê và đặt lại tồn kho thành 20 |
| 102 | `ADD(-3)` | Bán 3 sản phẩm sau lần kiểm kê |

Áp dụng đúng thứ tự cho kết quả **17**. Nếu sự kiện `ADD(-3)` đến trước rồi `SET(20)` đến sau và hệ thống xử lý ngay theo thứ tự nhận, kết quả lại là **20**. **Cả hai phép toán đơn lẻ đều hợp lệ, nhưng thứ tự xử lý quyết định tính đúng đắn.**

Ngoài ra, nếu dashboard cần phục vụ nhập hàng trong vòng vài giây, việc tính đúng nhưng công bố quá muộn cũng không đạt yêu cầu. Vì vậy, hợp đồng xử lý phải xác định **thứ tự, độ mới, ngoại lệ và khả năng kiểm chứng** cùng nhau.

~~~mermaid
flowchart TD
    A["Nguồn sự kiện"] --> B["Đọc và xác định khóa"]
    B --> C["Kiểm tra sequence / sự kiện trùng"]
    C --> D{"Đủ dữ liệu để xử lý đúng thứ tự?"}
    D -->|Có| E["Biến đổi, join, tổng hợp"]
    D -->|Chưa đủ| F["Đệm có giới hạn + đánh dấu chờ"]
    F -->|Nhận được bản ghi thiếu| D
    F -->|Quá hạn / vượt giới hạn| G["Báo thiếu, cách ly hoặc sửa nguồn"]
    E --> H["Ghi kết quả cùng mốc đã xử lý"]
    H --> I["Đo độ trễ và độ mới"]
~~~

## 2. Những loại thứ tự cần phân biệt

Một dòng sự kiện không tự có một thứ tự duy nhất phù hợp cho mọi mục đích. Những mốc sau thường khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thứ tự nghiệp vụ / logic** | Thao tác nào phải xảy ra trước thao tác nào? | Kiểm kê `SET` trước khi bán `ADD(-3)` |
| **Event time** | Sự kiện được ghi nhận là đã xảy ra lúc nào? | `SET` lúc 10:00:01, `ADD` lúc 10:00:02 |
| **Ingestion / arrival order** | Hệ thống nhận bản ghi nào trước? | Do mạng, `ADD` đến lúc 10:00:03, `SET` đến lúc 10:00:05 |
| **Processing order** | Công đoạn thực thi bản ghi theo thứ tự nào? | Worker nhận `ADD` trước nhưng có thể đợi `SET` |
| **Commit / publication order** | Kết quả nào được ghi hoặc hiển thị trước? | Sink phải tránh bản cập nhật cũ ghi đè bản mới |

**Event time không nhất thiết là khóa sắp thứ tự tin cậy cho mọi thao tác.** Đồng hồ của các máy có thể lệch; nhiều sự kiện có cùng timestamp; bản ghi bị gửi lại vẫn giữ timestamp cũ. Với các cập nhật không giao hoán như `SET` và `ADD`, thường cần **số phiên bản/sequence do một nguồn có thẩm quyền cấp**, hoặc một quy tắc thứ tự logic rõ ràng.

### 2.1. Cần bảo đảm thứ tự ở phạm vi nào?

| Cấp yêu cầu | Ý nghĩa | Phù hợp khi | Lưu ý |
| --- | --- | --- | --- |
| **Không yêu cầu thứ tự** | Có thể xử lý bản ghi độc lập, kết quả không phụ thuộc thứ tự | Chuẩn hóa mã, kiểm tra định dạng từng bản ghi | Vẫn phải xét trùng, lỗi và độ đầy đủ |
| **Theo khóa (per-key ordering)** | Mọi sự kiện cùng `productId`/`orderId` được áp dụng đúng thứ tự | Cập nhật tồn kho, trạng thái đơn hàng | Các khóa khác có thể chạy song song |
| **Theo phân vùng (partition ordering)** | Thứ tự được giữ trong từng phân vùng dữ liệu | Nguồn và consumer cùng tuân thủ quy tắc phân vùng | Không suy ra có thứ tự giữa các phân vùng |
| **Toàn cục (total/global ordering)** | Mọi sự kiện có một thứ tự thống nhất | Một số quy trình cần tuần tự hóa toàn hệ thống | Tốn đồng bộ, dễ tạo điểm nghẽn |
| **Thứ tự một phần (partial ordering)** | Chỉ các sự kiện có quan hệ phụ thuộc mới cần giữ thứ tự | Workflow gồm nhiều thực thể hoặc quan hệ nhân quả | Phải mô tả rõ quan hệ phụ thuộc |

Không nên yêu cầu **global order** chỉ vì cần đúng thứ tự **trong từng đơn hàng**. Với khóa `orderId`, đơn A và đơn B có thể xử lý song song; duy trì thứ tự theo từng đơn thường đáp ứng nghiệp vụ và giúp tăng thông lượng.

**Điều kiện quan trọng:** Thứ tự trong một phân vùng chỉ đủ cho từng khóa nếu nguồn bảo đảm các sự kiện của cùng khóa đi vào đúng phân vùng và có quy tắc xử lý tuần tự/nhất quán. Thay đổi cách phân vùng hoặc mở rộng worker mà không chuyển trạng thái đúng cách có thể phá vỡ giả định đó.

### 2.2. Khi nào phép tổng hợp có thể không cần thứ tự?

Phép cộng các giá trị hợp lệ thường có tính giao hoán:

\[
a+b=b+a
\]

Do đó, cộng tổng số lượng theo từng sự kiện **có thể** không phụ thuộc thứ tự áp dụng. Tuy nhiên điều này **không cho phép** bỏ qua các điều kiện khác: sự kiện trùng làm cộng hai lần; dữ liệu thiếu làm tổng thấp hơn; quy tắc kiểm tra tồn kho âm hoặc phát cảnh báo trung gian có thể phụ thuộc thứ tự; join theo phiên bản dữ liệu cũng có thể phụ thuộc thời gian.

Một phép tính tối hậu không phụ thuộc thứ tự **không có nghĩa toàn bộ pipeline có thể xử lý tùy ý mà vẫn đúng**.

## 3. Định nghĩa hợp đồng thứ tự một cách kiểm chứng được

Với một luồng cập nhật tồn kho, có thể quy định:

| Trường hợp cần làm rõ | Ví dụ điều khoản |
| --- | --- |
| **Đơn vị xử lý** | Mỗi bản ghi là một cập nhật tồn kho của một sản phẩm |
| **Khóa thứ tự** | `productId` |
| **Nguồn sequence** | Nguồn có thẩm quyền cấp số nguyên dương, tăng liên tục **theo từng `productId`** |
| **Phạm vi bắt đầu** | Với dữ liệu minh họa, chuỗi bắt đầu từ sequence 1; hệ thống chạy thật phải lưu phiên bản khởi tạo/checkpoint |
| **Phép toán** | `SET(quantity)` hoặc `ADD(delta)`; phải áp dụng đúng thứ tự sequence |
| **Phát lại / duplicate** | Cùng khóa và sequence, cùng nội dung: một tác động duy nhất; khác nội dung: báo xung đột |
| **Đến sai thứ tự** | Tạm đệm bản ghi có sequence lớn hơn `nextExpected`, không áp dụng sớm |
| **Thiếu sequence** | Sau thời hạn chờ hoặc vượt giới hạn bộ đệm: đánh dấu **INCOMPLETE**, thông báo để khôi phục; không tự bỏ qua phiên bản |
| **Đầu ra** | Gắn `lastAppliedSequence` cùng giá trị tồn kho; sink từ chối bản cập nhật có phiên bản cũ hơn |
| **Khôi phục** | Lưu state/checkpoint và kết quả sink nhất quán để retry không làm thay đổi sai |

Điều khoản **sequence tăng liên tục** chỉ dùng khi nguồn thật sự cam kết **không bỏ số**. Một số hệ thống chỉ cung cấp sequence **tăng đơn điệu nhưng có thể nhảy số**; khi đó thiếu số trung gian không luôn là sự kiện bị mất. Phải chọn quy tắc dựa trên khả năng của nguồn, không tự suy ra từ tên trường `sequence`.

### 3.1. Kịch bản đến sai thứ tự

Giả sử quy tắc của ví dụ là sequence **liên tục**, bắt đầu từ 1 và phải áp dụng theo từng sản phẩm:

| Thứ tự nhận | Khóa | Sequence | Thao tác | Xử lý đúng |
| ---: | --- | ---: | --- | --- |
| 1 | PEN | 1 | `SET(20)` | Áp dụng: tồn kho PEN = 20; `nextExpected = 2` |
| 2 | PEN | 3 | `ADD(+5)` | Đệm chờ sequence 2 |
| 3 | BOOK | 1 | `SET(7)` | Áp dụng độc lập: BOOK = 7 |
| 4 | PEN | 2 | `ADD(-3)` | Áp dụng seq 2: PEN = 17, rồi seq 3: PEN = 22 |
| 5 | PEN | 2 | `ADD(-3)` gửi lại | Xác nhận trùng, không tính lần hai |

Kết quả cuối: **PEN = 22**, **BOOK = 7**. Khi nhận PEN sequence 3 mà chưa có sequence 2, đầu ra hiện thời của PEN chỉ được khẳng định **đã áp dụng tới sequence 1**; không được công bố nó như trạng thái mới nhất đã hoàn chỉnh.

### 3.2. Cửa sổ sắp xếp và khoảng đệm

Batch hữu hạn có thể thu thập dữ liệu, nhóm theo khóa và sắp xếp trước khi áp dụng. Streaming là nguồn có thể kéo dài không giới hạn, nên **không thể cứ chờ đến khi toàn bộ luồng hoàn tất để sort**.

Một pipeline streaming thường cần:

1. Giữ `nextExpectedSequence` cho từng khóa.
2. Áp dụng ngay khi sequence bằng giá trị đang chờ, sau đó xả những bản ghi liên tiếp đã đệm.
3. Kiểm tra trùng và xung đột cho các sequence đã thấy.
4. Theo dõi tuổi của khoảng trống, giới hạn số bản ghi/byte trong bộ đệm và có đường sửa chữa dữ liệu thiếu.
5. Đánh dấu kết quả chưa hoàn tất khi khoảng trống chưa được giải quyết; không tự ý tăng `nextExpected`.

Ví dụ bộ đệm 10.000 bản ghi không bảo đảm đúng nếu một bản ghi bị mất vĩnh viễn; nó chỉ trì hoãn việc phải xử lý tình huống **gap**. Giới hạn đệm cần gắn với yêu cầu độ trễ và tài nguyên.

## 4. Độ mới dữ liệu (freshness) phải được định nghĩa theo góc nhìn sử dụng

**Độ mới (freshness)** diễn đạt kết quả hiện đang phản ánh dữ liệu đến thời điểm nào và cách nguồn đã thay đổi so với kết quả đang có. Không nên đánh đồng độ mới với thời gian chạy của một hàm `map()` hay `filter()`.

### 4.1. Những mốc thời gian cơ bản

| Mốc | Mô tả |
| --- | --- |
| `eventTime` | Thời điểm sự kiện xảy ra theo nguồn |
| `ingestedAt` | Thời điểm pipeline tiếp nhận sự kiện |
| `processedAt` | Thời điểm xử lý một bản ghi hoàn tất |
| `publishedAt` | Thời điểm kết quả có thể được đọc từ sink |
| `observedAt` | Thời điểm người dùng/hệ thống giám sát kiểm tra kết quả |

Mốc cần được lưu bằng kiểu thời gian rõ ràng (ví dụ `Instant`/UTC), dùng đồng hồ có chính sách đồng bộ và kiểm soát sai lệch. Nếu timestamp nguồn nằm trong tương lai vì lệch đồng hồ, phép trừ đơn giản có thể cho độ trễ âm.

### 4.2. Độ trễ và độ mới khác nhau như thế nào?

| Chỉ số | Cách xác định (ví dụ) | Chỉ số trả lời điều gì? |
| --- | --- | --- |
| **Ingest-to-publish latency** | `publishedAt - ingestedAt` cho từng bản ghi đủ điều kiện | Pipeline cần bao lâu từ lúc nhận đến lúc kết quả hiển thị? |
| **Event-to-publish latency** | `publishedAt - eventTime`, nếu mốc thời gian tin cậy | Từ lúc sự kiện xảy ra đến lúc kết quả hiện lên mất bao lâu? |
| **Update age** | `observedAt - lastPublishedAt` | Bao lâu rồi kết quả chưa được cập nhật? |
| **Event-time age** | `observedAt - max(eventTime của các bản ghi đã phản ánh)` | Kết quả bao phủ sự kiện gần nhất cách hiện tại bao xa? |
| **Sequence lag** | `sourceLatestSequence - lastAppliedSequence` trên cùng khóa | Pipeline còn cách phiên bản mới nhất của nguồn bao nhiêu bước? |
| **Queue/consumer lag** | Số bản ghi/offset còn chờ hoặc độ lệch theo thời gian so với nguồn | Có tồn đọng dữ liệu ở kênh nhận không? |
| **Batch freshness** | Thời điểm dữ liệu mới nhất được đưa vào báo cáo và thời điểm hoàn tất lô | Báo cáo được cập nhật qua kỳ dữ liệu nào? |

**Đặc biệt lưu ý:** `update age` và `event-time age` có thể tăng ngay cả khi pipeline hoạt động đúng nhưng **nguồn không phát sinh sự kiện mới**. Để phân biệt *nguồn im lặng* với *pipeline chậm*, cần kết hợp **heartbeat của nguồn, watermark, source high-water mark, offset lag, tốc độ đến và trạng thái xử lý**.

### 4.3. Một ví dụ về độ mới và tính đầy đủ

Tại 10:00:10:

- Nguồn PEN đã phát tới **sequence 3**.
- Sink đang công bố `stock=20, lastAppliedSequence=1` vì **sequence 2 còn thiếu**; sequence 3 đã có nhưng đang đệm.
- `lastPublishedAt=10:00:02`, vậy **update age = 8 giây**.
- **Sequence lag = 3 - 1 = 2**; đây là số bước phiên bản chưa áp dụng, không nhất thiết bằng số bản ghi còn trong hàng đợi.

Nếu chỉ nhìn `lastPublishedAt` và không biết sequence nguồn, có thể kết luận sai rằng hệ thống đơn giản là không có đơn hàng mới. Hai chỉ số cùng nhau cho thấy **kết quả hiện tại chưa hoàn tất vì một khoảng trống thứ tự**.

### 4.4. Freshness SLA/SLO: phải có ranh giới, phân vị, ngoại lệ

Một phát biểu như *“Dữ liệu phải gần thời gian thực”* không đủ để kiểm chứng. Ví dụ một hợp đồng đo được:

> Với các sự kiện hợp lệ, có chuỗi sequence đầy đủ khi nhận và không phụ thuộc dữ liệu nguồn đang thiếu, **p95 ingest-to-publish latency ≤ 2 giây** theo cửa sổ theo dõi 15 phút; báo cáo riêng số sự kiện không đủ điều kiện do gap, số lỗi và tỷ lệ xuất bản đúng hạn. Trạng thái đang thiếu sequence phải hiển thị `INCOMPLETE`, kèm `lastAppliedSequence` và `gapAge`.

Đây là **giả định cho bài học**, không phải ngưỡng tiêu chuẩn. Điều kiện loại trừ phải rõ và **không được dùng để giấu** sự kiện khó xử lý: cần đo riêng tỷ lệ gap, dữ liệu lỗi, sự kiện trễ và thời gian khôi phục. Một SLO chỉ dựa vào sự kiện “xử lý thành công” có thể nhìn rất tốt dù rất nhiều sự kiện hợp lệ đang nằm trong bộ đệm.

Nếu nghiệp vụ yêu cầu **mọi** sự kiện hợp lệ được công bố trong 2 giây, cần có cam kết của nguồn về **độ trễ truyền/sequence** hoặc định nghĩa rõ chính sách khi nguồn thiếu dữ liệu. Không thể đồng thời yêu cầu áp dụng chính xác mọi chuỗi thiếu phiên bản và cam kết độ trễ hữu hạn bất kể nguồn có gửi phiên bản bị mất hay không.

## 5. Event time, watermark và sự kiện đến muộn

Hai bài toán cần phân biệt:

1. **Thứ tự cập nhật trạng thái theo khóa**, thường dựa vào sequence/version hoặc quan hệ nhân quả.
2. **Phân sự kiện vào cửa sổ tổng hợp theo thời gian**, thường dựa vào event time, watermark và chính sách dữ liệu muộn.

Một **watermark** biểu diễn tiến độ thời gian sự kiện mà hệ thống ước tính đã đi qua, để quyết định khi nào có thể phát kết quả của cửa sổ. Watermark phụ thuộc chiến lược nguồn và hệ thống, **không chứng minh tuyệt đối mọi sự kiện cũ đã đến**.

Ví dụ cửa sổ tổng hợp doanh thu **[10:00, 10:05)** theo event time:

| Bản ghi | Event time | Ingestion time | Cửa sổ event time |
| --- | --- | --- | --- |
| A | 10:02 | 10:02:03 | [10:00, 10:05) |
| B | 10:04 | 10:08 | [10:00, 10:05) |
| C | 10:06 | 10:06:01 | [10:05, 10:10) |

B đến sau C nhưng vẫn thuộc cửa sổ trước. Nếu kết quả [10:00, 10:05) đã công bố, hợp đồng cần quy định **cập nhật lại/upsert**, **phát bản sửa đổi**, **đưa vào kênh trễ** hay **cố định kết quả theo deadline**.

Không nên dùng timestamp đơn thuần để thay thế sequence tồn kho, cũng không dùng sequence tồn kho để tự suy ra mọi sự kiện nằm trong cửa sổ event time nào: **đó là hai khía cạnh độc lập**.

### 5.1. Những quy tắc phải ghi rõ

| Quy tắc | Câu hỏi |
| --- | --- |
| **Kiểu cửa sổ** | Tumbling 5 phút, sliding 5 phút bước 1 phút hay session window? |
| **Cơ sở thời gian** | Event time hay processing time? Múi giờ và biên cửa sổ? |
| **Watermark** | Từ đâu sinh ra? Có dữ liệu im lặng hoặc partition bị chậm không? |
| **Allowed lateness** | Chấp nhận sự kiện sau thời điểm công bố ban đầu bao lâu? |
| **Đầu ra** | Ghi kết quả tạm thời, final, upsert hay bản sửa đổi? |
| **Sự kiện quá muộn** | Cách ly, lưu để tái tính, bỏ theo hợp đồng hay phát báo cáo ngoại lệ? |
| **Truy vết** | Kết quả gắn window, version, watermark và thời điểm công bố nào? |

**Quy ước biên cửa sổ:** trong ví dụ, [10:00, 10:05) bao gồm 10:00 nhưng không bao gồm 10:05. Ghi rõ điều này tránh các báo cáo đếm trùng ở biên.

## 6. Ví dụ Java 17: kiểm tra thứ tự trong một batch hữu hạn

Mã sau minh họa một lô sự kiện tồn kho đã được nhận sai thứ tự. Nó dùng **Java Collections và Stream API** để nhóm sự kiện theo sản phẩm, phát hiện sequence trùng/xung đột, sắp theo sequence và kiểm tra không thiếu số. Sau đó áp dụng `SET`/`ADD` theo đúng thứ tự.

**Hợp đồng của ví dụ:** nguồn bảo đảm sequence **liên tục từ 1 cho từng sản phẩm**, và dữ liệu của batch phải chứa đủ các bản ghi đến sequence cuối cùng được xét. Nếu thiếu một số, chương trình báo lỗi thay vì tự suy đoán. Đây là giả định giảng dạy, không phù hợp mặc định cho mọi nguồn.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class OrderingAndFreshnessDemo {
    enum Operation { SET, ADD }

    record StockEvent(
        String eventId,
        String productId,
        long sequence,
        Instant eventTime,
        Instant receivedAt,
        Operation operation,
        int amount
    ) {}

    // Kiểm tra cùng event logic, bỏ qua thời điểm bản ghi được nhận lại.
    static boolean sameEvent(StockEvent a, StockEvent b) {
        return a.eventId().equals(b.eventId())
            && a.productId().equals(b.productId())
            && a.sequence() == b.sequence()
            && a.eventTime().equals(b.eventTime())
            && a.operation() == b.operation()
            && a.amount() == b.amount();
    }

    public static void main(String[] args) {
        Instant observedAt = Instant.parse("2026-11-01T10:00:10Z");

        // Input xep theo thu tu nhan, khong phai thu tu sequence.
        List<StockEvent> input = List.of(
            new StockEvent("E-1", "PEN", 1,
                Instant.parse("2026-11-01T10:00:01Z"),
                Instant.parse("2026-11-01T10:00:02Z"), Operation.SET, 20),
            new StockEvent("E-3", "PEN", 3,
                Instant.parse("2026-11-01T10:00:03Z"),
                Instant.parse("2026-11-01T10:00:04Z"), Operation.ADD, 5),
            new StockEvent("E-4", "BOOK", 1,
                Instant.parse("2026-11-01T10:00:04Z"),
                Instant.parse("2026-11-01T10:00:05Z"), Operation.SET, 7),
            new StockEvent("E-2", "PEN", 2,
                Instant.parse("2026-11-01T10:00:02Z"),
                Instant.parse("2026-11-01T10:00:06Z"), Operation.ADD, -3),
            new StockEvent("E-2", "PEN", 2,
                Instant.parse("2026-11-01T10:00:02Z"),
                Instant.parse("2026-11-01T10:00:07Z"), Operation.ADD, -3)
        );

        Map<String, List<StockEvent>> byProduct = input.stream()
            .collect(Collectors.groupingBy(
                StockEvent::productId,
                TreeMap::new,
                Collectors.toList()
            ));

        int uniqueCount = 0;
        for (var entry : byProduct.entrySet()) {
            String productId = entry.getKey();
            NavigableMap<Long, StockEvent> ordered = new TreeMap<>();

            // Phat hien ban ghi trung va xung dot cung sequence.
            for (StockEvent e : entry.getValue()) {
                if (e.sequence() < 1) {
                    throw new IllegalArgumentException("Invalid sequence");
                }
                StockEvent previous = ordered.putIfAbsent(e.sequence(), e);
                if (previous != null && !sameEvent(previous, e)) {
                    throw new IllegalStateException(
                        "Conflicting sequence: " + productId + "/" + e.sequence());
                }
            }

            // Ap dung dung thu tu, khong am tham bo qua sequence bi thieu.
            long expectedSequence = 1;
            int stock = 0;
            Instant latestEventTime = Instant.MIN;
            for (StockEvent e : ordered.values()) {
                if (e.sequence() != expectedSequence) {
                    throw new IllegalStateException(
                        "Missing sequence " + productId + "/" + expectedSequence);
                }
                stock = e.operation() == Operation.SET
                    ? e.amount()
                    : Math.addExact(stock, e.amount());
                if (e.eventTime().isAfter(latestEventTime)) {
                    latestEventTime = e.eventTime();
                }
                expectedSequence++;
            }

            uniqueCount += ordered.size();
            long eventAgeSeconds =
                Duration.between(latestEventTime, observedAt).getSeconds();
            System.out.printf(Locale.ROOT,
                "%s stock=%d lastSeq=%d eventAge=%ds%n",
                productId, stock, expectedSequence - 1, eventAgeSeconds);
        }

        System.out.println("Duplicates: " + (input.size() - uniqueCount));
    }
}
~~~

Chạy (Java 17 trở lên):

~~~bash
javac OrderingAndFreshnessDemo.java
java OrderingAndFreshnessDemo
~~~

Kết quả theo bộ dữ liệu minh họa:

~~~text
BOOK stock=7 lastSeq=1 eventAge=6s
PEN stock=22 lastSeq=3 eventAge=7s
Duplicates: 1
~~~

### Giải thích kết quả và giới hạn

- `groupingBy` tạo tập sự kiện theo `productId`; `TreeMap` giữ sequence theo thứ tự tăng dần. BOOK không phải đợi PEN.
- `putIfAbsent` nhận diện lần gửi lại. Nếu cùng khóa/sequence nhưng nội dung khác, chương trình **ném lỗi xung đột** thay vì chọn tùy tiện.
- `expectedSequence` yêu cầu các số liên tục từ 1; nếu thiếu sequence 2, batch sẽ báo lỗi. Khi chạy trên dữ liệu lịch sử có checkpoint, giá trị ban đầu phải lấy từ `lastAppliedSequence + 1`, không mặc định 1.
- `SET` và `ADD` không giao hoán; nhờ áp dụng đúng thứ tự, PEN thành **20 - 3 + 5 = 22**, không bị ảnh hưởng bởi thứ tự nhận.
- `eventAge` được tính từ `observedAt` giả định đến **event time lớn nhất đã áp dụng**. Đây là **chỉ số tuổi sự kiện minh họa**, không đủ một mình để kết luận pipeline đang chậm: một sản phẩm không phát sinh thay đổi có thể có `eventAge` lớn dù pipeline cập nhật kịp thời.

**Giới hạn kỹ thuật:** Ví dụ giả định `eventId`, `productId`, `eventTime`, `receivedAt` và `operation` không null; ứng dụng thực cần kiểm tra null, timestamp tương lai, số lượng âm không hợp lệ theo nghiệp vụ, tính nhất quán của nguồn sequence và trường hợp sequence vượt phạm vi số nguyên. `TreeMap` trong bộ nhớ chỉ phục vụ một batch hữu hạn, không thay thế được cơ chế quản lý trạng thái, checkpoint, giới hạn buffer và điều tiết tải của streaming.

### 6.1. Streaming phải làm thêm những gì?

Với streaming, không thể đợi hết nguồn rồi sắp xếp như ví dụ. Có thể mô tả logic per-key như sau:

~~~text
onEvent(e):
  state = loadState(e.productId)
  if e.sequence < state.nextExpected:
      verifyDuplicateOrConflict(e)
  else if e.sequence > state.nextExpected:
      bufferWithLimit(e)
      markIncomplete(e.productId)
  else:
      applyAtomically(e)
      state.nextExpected += 1
      while buffer contains state.nextExpected:
          applyAtomically(buffer.remove(state.nextExpected))
          state.nextExpected += 1
      publishStateWithLastAppliedSequence()

onGapTimeout(productId):
  markIncompleteAndAlert(productId)
  requestReplayOrReconciliation(productId)
~~~

Đây là **pseudocode**, chưa thể hiện giao dịch bền vững. `applyAtomically` và công bố cần được thiết kế phù hợp với checkpoint, trạng thái và sink để xử lý lại sau lỗi không ghi lặp hay ghi đè phiên bản mới bằng phiên bản cũ. Nếu một nguồn cho phép **gap hợp lệ** hoặc chỉ cam kết tăng đơn điệu, phải thay đổi chính sách kiểm tra tương ứng.

## 7. Thứ tự và độ mới ảnh hưởng đến thông lượng, độ trễ, tài nguyên ra sao?

Trong module DATA_PROCESSING, một hợp đồng xử lý phải cân bằng **tính đúng đắn, độ trễ, thông lượng và tài nguyên**. Đòi hỏi chặt về thứ tự thường kéo theo chi phí:

| Quyết định | Lợi ích | Chi phí hoặc nguy cơ | Cách kiểm chứng |
| --- | --- | --- | --- |
| **Giữ thứ tự per-key** | Đúng trạng thái từng thực thể | Khóa nóng có thể thành nút thắt | Theo dõi tải và độ trễ theo khóa |
| **Giữ thứ tự toàn cục** | Có một chuỗi xử lý thống nhất | Giảm khả năng song song, tăng đồng bộ | Đo throughput, p95 và contention |
| **Đệm nhiều sự kiện đến sai thứ tự** | Tăng cơ hội nhận đủ chuỗi | Tốn RAM/đĩa, tăng thời gian chờ | Buffer size, gap age, OOM risk |
| **Đợi sự kiện trễ lâu hơn** | Tăng tính đầy đủ cửa sổ event time | Công bố kết quả cuối muộn hơn | Window completeness, publish lag |
| **Phát kết quả tạm sớm** | Dashboard được cập nhật nhanh | Cần bản sửa đổi, downstream phải chịu cập nhật lại | Revision count, eventual correctness |
| **Tăng số worker / phân vùng** | Tăng thông lượng khi độc lập theo khóa | Thay đổi phân vùng, key skew, state migration | Per-key order, lag, recovery tests |
| **Retry khi lỗi** | Tăng khả năng hoàn tất | Có thể đến trùng hoặc đến muộn | Idempotency, duplicate rate, sink version |

### Tình huống 1: ưu tiên đúng tuyệt đối cho trạng thái

Đối với `SET`/`ADD` tồn kho, không thể phát trạng thái “mới nhất” nếu sequence 3 đã đến nhưng sequence 2 còn thiếu, trừ khi nghiệp vụ định nghĩa **đầu ra tạm** và cách hiệu chỉnh. Có thể chọn hiển thị **tồn kho đã xác nhận tới seq 1** cùng cờ `INCOMPLETE`, thay vì phát sai giá trị seq 3.

### Tình huống 2: ưu tiên cập nhật dashboard sớm

Một dashboard theo dõi số sự kiện mỗi phút có thể hiển thị **ước tính/tạm thời** và sau đó cập nhật khi sự kiện đến muộn, nếu người dùng chấp nhận tính chất đó. Báo cáo kế toán đã chốt kỳ thường cần quy trình điều chỉnh hoặc tái tính chính thức, không thể âm thầm thay con số cũ.

### Tình huống 3: khóa nóng làm tăng lag

Nếu 80% sự kiện thuộc một `productId`, tăng số worker không giúp nhiều khi mọi cập nhật của khóa này phải áp dụng tuần tự. Cần đo tải theo khóa, tối ưu phép toán hoặc xem lại mô hình dữ liệu/trạng thái, chứ không chỉ tăng số máy. Thay đổi phân vùng vẫn phải duy trì cùng một chuỗi thứ tự nghiệp vụ.

## 8. Mẫu hợp đồng xử lý có thể sử dụng trong thiết kế

Một hợp đồng tốt ghi các điều khoản thành thông tin **có thể kiểm tra**, thay vì dùng từ mơ hồ như “đúng thứ tự” hoặc “gần thời gian thực”.

| Nhóm | Điều cần điền | Ví dụ cho luồng tồn kho |
| --- | --- | --- |
| **Nguồn và schema** | Chủ thể phát, trường bắt buộc, phiên bản schema | `eventId`, `productId`, `sequence`, `eventTime`, `operation`, `amount` |
| **Quy tắc thứ tự** | Khóa, phạm vi, nguồn cấp sequence, độ liên tục | Per-`productId`; sequence liên tục từ điểm checkpoint |
| **Sự kiện trùng** | Khóa idempotency và xung đột nội dung | Cùng `productId+sequence` và payload: replay; khác payload: conflict |
| **Sự kiện đến sai thứ tự** | Đệm bao lâu, giới hạn bao nhiêu, xử lý khi quá hạn | Giữ trong buffer có hạn mức, đánh dấu `INCOMPLETE`, yêu cầu replay |
| **Dữ liệu đến muộn** | Event time, cửa sổ, watermark, chính sách sửa đổi | Event time theo UTC; bản ghi trễ được tái tính theo chính sách |
| **Ngữ nghĩa công bố** | Sink ghi phiên bản nào, cập nhật tạm hay final | Kết quả mang `lastAppliedSequence`, ngăn bản cũ ghi đè |
| **Freshness SLO** | Mốc đo, phân vị, ngưỡng, cửa sổ báo cáo | p95 ingest-to-publish ≤ 2s cho chuỗi đủ điều kiện |
| **Ngoại lệ và sức khỏe** | Cách đo và báo khi gap, idle, lỗi, retry | `gapAge`, `sourceLag`, `retryCount`, `lastSuccessfulCommit` |
| **Phục hồi** | Checkpoint, replay, xử lý lỗi sink | Tái phát không cộng lại kết quả |
| **Kiểm chứng** | Tập tình huống và bất biến | Trùng, đảo thứ tự, thiếu số, conflict, late, restart |

Những con số ngưỡng nên được quyết định theo **nhu cầu nghiệp vụ, giới hạn nguồn và kết quả đo**; hợp đồng mẫu không tự đảm bảo chúng khả thi trong mọi môi trường.

### Checklist kiểm chứng khi triển khai

1. **Đảo thứ tự:** phát sequence 1, 3, 2; kết quả sau cùng phải giống khi phát 1, 2, 3.
2. **Phát lại:** gửi lại cùng sequence/payload; trạng thái và tổng hợp chỉ chịu tác động một lần.
3. **Xung đột:** cùng khóa/sequence nhưng payload khác; pipeline không âm thầm chọn bản ghi bất kỳ.
4. **Thiếu số:** phát 1, 3 mà không có 2; trạng thái phải được đánh dấu chưa hoàn tất, có cảnh báo và giới hạn bộ đệm.
5. **Nhiều khóa:** hai khóa được xử lý song song mà vẫn đúng thứ tự của từng khóa.
6. **Dữ liệu muộn:** sự kiện 10:04 đến lúc 10:08 được đặt đúng cửa sổ và áp dụng đúng chính sách update/final.
7. **Khởi động lại:** khi retry sau checkpoint/sink commit, kết quả không bị nhân đôi hoặc ghi đè lùi phiên bản.
8. **Độ mới:** đo p50/p95/p99 theo đúng ranh giới; khi nguồn yên lặng phải phân biệt idle với backlog.
9. **Tải lớn:** đo queue, gap age, consumer lag, RAM/state size và thông lượng trong tải duy trì.
10. **Đối soát:** kiểm tra số nhận = hợp lệ duy nhất + trùng + lỗi theo từng phạm vi và định nghĩa không chồng lấn.

## 9. Những hiểu nhầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Sự kiện có timestamp sớm luôn phải xử lý trước.” | Cần quy tắc nghiệp vụ; timestamp có thể trùng, lệch đồng hồ hoặc chỉ là thời gian nhận. |
| “Nguồn gửi đúng thứ tự nên consumer luôn nhận đúng thứ tự.” | Mạng, retry, phân vùng, nhiều consumer và tái xử lý có thể làm thay đổi thứ tự quan sát. |
| “Đã giữ thứ tự mỗi partition thì toàn bộ hệ thống có global order.” | Không có suy luận thứ tự giữa các partition nếu chưa có cơ chế bổ sung. |
| “Cộng tổng giao hoán nên có thể bỏ qua mọi thứ tự.” | Trùng, thiếu, join theo thời gian, kiểm tra trạng thái trung gian vẫn ảnh hưởng kết quả. |
| “Watermark đảm bảo không bao giờ còn sự kiện cũ.” | Watermark là tiến độ xử lý theo một chính sách; sự kiện cực muộn vẫn có thể tồn tại. |
| “Không có cập nhật trong 10 phút nghĩa là pipeline bị trễ.” | Nguồn có thể không phát sinh sự kiện; cần heartbeat hoặc nguồn high-water mark. |
| “Cứ tăng bộ đệm là có thể giữ đúng thứ tự.” | Bản ghi thiếu vĩnh viễn làm đệm tăng không giới hạn; phải có chính sách quá hạn. |
| “p95 dưới 2 giây nghĩa là mọi sự kiện dưới 2 giây.” | Khoảng 5% quan sát có thể vượt ngưỡng; cần đo thêm đuôi dài và ngoại lệ. |
| “Đã deduplicate trong RAM thì retry sau restart an toàn.” | Khôi phục phải bảo đảm trạng thái và sink nhất quán hoặc thực hiện ghi idempotent. |
| “Độ mới chỉ là `now - max(eventTime)`.” | Cần xét nguồn yên lặng, đồng hồ, dữ liệu thiếu và độ chậm so với tiến độ nguồn. |

## 10. Bài tập tự kiểm tra

### Câu hỏi

1. Nguồn phát `SET(50)` ở sequence 21 và `ADD(-5)` ở sequence 22 cho cùng sản phẩm, nhưng `ADD` đến trước. Trạng thái đúng sau khi xử lý cả hai là bao nhiêu? Vì sao?
2. Một đơn hàng A có sequence 4 đang chờ sequence 3, còn đơn hàng B vừa nhận sequence 8 đầy đủ. Có cần chặn B chờ A không nếu hợp đồng chỉ yêu cầu per-order ordering?
3. Pipeline đã công bố trạng thái `lastAppliedSequence=10`, nguồn báo `sourceLatestSequence=14`. Sequence lag là bao nhiêu? Có thể kết luận chính xác bao nhiêu bản ghi đang đợi chỉ từ số này không?
4. Sự kiện xảy ra 10:04, đến lúc 10:08; báo cáo dùng cửa sổ event time [10:00, 10:05). Sự kiện thuộc cửa sổ nào và cần làm rõ chính sách gì nếu cửa sổ đã công bố?
5. Dashboard không có cập nhật mới 15 phút. Những chỉ số nào giúp phân biệt nguồn yên lặng với pipeline đang kẹt?
6. Tại sao một hợp đồng vừa đòi áp dụng đủ sequence không bao giờ bỏ qua, vừa đòi mọi cập nhật được công bố trong 1 giây bất kể nguồn có gửi thiếu sequence, có thể không khả thi?
7. Nếu tăng parallelism khiến thông lượng tăng nhưng trạng thái đôi khi bị ghi đè bởi bản cũ, cần sửa gì ngoài việc đo lại CPU và throughput?

### Đáp án gợi ý

1. **45**: phải áp dụng `SET(50)` trước `ADD(-5)` theo sequence. Nếu xử lý theo thứ tự đến, trạng thái cuối có thể thành 50 và sai.
2. **Không.** Các khóa khác nhau có thể xử lý độc lập nếu hợp đồng không quy định phụ thuộc toàn cục.
3. **4 bước sequence**. Không nhất thiết bằng số bản ghi hàng đợi vì có thể có sequence thiếu, trùng hoặc bản ghi chưa được nguồn giao đến.
4. Thuộc **[10:00, 10:05)**. Cần quy định allowed lateness, bản sửa đổi/upsert, thời điểm chốt và xử lý sự kiện quá muộn.
5. Quan sát heartbeat/source activity, high-water mark hoặc offset, arrival/completed rate, queue/consumer lag, gap age, checkpoint và last successful commit.
6. Nếu một sequence thiếu không bao giờ đến, pipeline không có đủ dữ liệu để áp dụng đúng thứ tự nhưng cũng không thể bảo đảm deadline cho mọi sự kiện đến sau; cần giới hạn/ngoại lệ hoặc cam kết từ nguồn.
7. Bảo đảm xử lý per-key nhất quán, gắn phiên bản cho đầu ra và ngăn ghi đè phiên bản lùi; kiểm tra tương quan checkpoint, retry, phân vùng và quy tắc idempotency.

## Ghi nhớ

- **Thứ tự phải có phạm vi và tiêu chí rõ ràng:** theo khóa, theo phân vùng, toàn cục hay theo quan hệ phụ thuộc; event time không tự thay thế sequence nghiệp vụ.
- **Sự kiện đến sai thứ tự, trùng hoặc thiếu** đòi hỏi chính sách riêng; không được tự bỏ qua khoảng trống hoặc chọn bản ghi xung đột một cách tùy tiện.
- **Freshness là một hợp đồng đo lường:** phải nêu điểm bắt đầu/kết thúc, ngưỡng, phân vị, điều kiện tải, trạng thái nguồn và cách báo ngoại lệ.
- **Watermark/window** giải quyết tiến độ event time và cửa sổ; **sequence/version** thường phục vụ cập nhật trạng thái đúng thứ tự. Hai cơ chế giải quyết hai mục tiêu khác nhau.
- **Độ mới, tính đúng đắn, độ trễ, thông lượng và tài nguyên liên quan chặt chẽ:** chờ dữ liệu thiếu giúp giữ đúng đắn nhưng làm tăng lag; đệm/tái xử lý tốn tài nguyên; xử lý song song phải giữ được các ràng buộc theo khóa.

Trong **DATA_PROCESSING**, trước khi hiện thực pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng **Java Collections và Stream API** hoặc triển khai **batch, streaming, xử lý phân tán**, hãy viết rõ **“Dữ liệu phải đúng theo thứ tự nào?”**, **“Kết quả phải mới tới mức nào?”** và **“Khi không thể đồng thời thỏa cả hai, hệ thống phải báo và xử lý ra sao?”**.
