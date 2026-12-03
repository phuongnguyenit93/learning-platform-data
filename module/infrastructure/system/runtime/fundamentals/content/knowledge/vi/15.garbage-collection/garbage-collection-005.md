# Phân thế hệ và giả định về thời gian sống của dữ liệu

## Mục tiêu học tập

Trong chương **Thu gom rác** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích ý tưởng phân thế hệ (generational garbage collection) và giả định về thời gian sống của đối tượng.
2. Phân biệt vùng trẻ, vùng già, nursery, promotion và các chu kỳ thu gom ở những phạm vi khác nhau.
3. Hiểu vì sao thu gom vùng trẻ thường có thể nhanh hơn quét toàn bộ heap, và vì sao phải theo dõi tham chiếu từ vùng già sang vùng trẻ.
4. Mô tả vai trò của remembered set, card table và write barrier trong một bộ thu gom phân thế hệ.
5. Nhận diện workload phù hợp, trường hợp giả định phân thế hệ không còn đúng và các chi phí như promotion, fragmentation hoặc pause time.
6. Đọc các chỉ số GC và đề xuất cách cải thiện dựa trên phép đo thay vì chỉ tăng heap hoặc ép thu gom thường xuyên.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Generational GC là một chiến lược được nhiều runtime dùng, nhưng không phải mọi hệ thống đều có garbage collector, có phân thế hệ, hoặc dùng cùng tên gọi/thuật toán cho các vùng nhớ.

## 1. Vì sao bộ thu gom rác chia heap thành các thế hệ?

Trong một chương trình, nhiều đối tượng chỉ tồn tại trong thời gian ngắn:

- Buffer tạm dùng để phân tích một thông điệp.
- Đối tượng trung gian tạo ra khi xử lý một request.
- Kết quả tạm của phép tính hoặc bước chuyển đổi dữ liệu.
- Cấu trúc phụ trợ chỉ cần trong một lần duyệt.

Một số đối tượng khác có thể tồn tại lâu hơn:

- Cấu hình và bảng tra cứu dùng chung.
- Cache hoặc dữ liệu phiên.
- Registry, metadata và cấu trúc điều phối.
- Các đối tượng được nhiều thành phần giữ tham chiếu trong suốt thời gian chạy.

Nếu mọi chu kỳ thu gom đều quét toàn bộ heap, bộ thu gom có thể phải dành nhiều công sức kiểm tra các đối tượng đã sống lâu và ít thay đổi, trong khi phần lớn rác mới lại nằm trong vùng vừa cấp phát.

**Generational garbage collection** tận dụng sự khác biệt về tuổi của đối tượng: chia heap thành các vùng hoặc nhóm thế hệ, thường gồm vùng trẻ (young generation) và vùng già (old generation). Vùng trẻ được thu gom thường xuyên hơn; đối tượng sống sót qua một số chu kỳ có thể được chuyển sang vùng già.

Ý tưởng không phải là “đối tượng già chắc chắn không chết”. Ý tưởng là **tuổi của đối tượng cung cấp một tín hiệu hữu ích về xác suất còn được sử dụng**, từ đó bộ thu gom có thể tập trung công việc vào vùng có nhiều khả năng chứa rác hơn.

## 2. Giả định về thời gian sống của đối tượng

Chiến lược phân thế hệ thường dựa trên một quan sát thực nghiệm trong nhiều loại workload:

1. **Nhiều đối tượng chết trẻ:** phần lớn đối tượng được tạo ra không còn cần thiết sau một thời gian ngắn.
2. **Đối tượng sống sót thường có xu hướng sống lâu hơn:** đối tượng đã tồn tại qua một vài chu kỳ thu gom thường có xác suất tiếp tục tồn tại cao hơn một đối tượng mới tạo.

Quan sát thứ nhất thường được gọi là **generational hypothesis** hoặc giả thuyết thế hệ. Quan sát thứ hai là một xu hướng thống kê hữu ích trong một số workload, không phải định luật bảo đảm.

Ví dụ một request:

~~~text
Nhận request
    -> tạo object phân tích header
    -> tạo buffer giải mã
    -> tạo object trung gian
    -> tạo kết quả response
    -> gửi response
    -> các object tạm không còn được tham chiếu
~~~

Phần lớn object ở ví dụ này có thể trở thành rác ngay sau khi request hoàn tất. Trong khi đó, cấu hình, connection pool hoặc cache có thể được giữ qua hàng nghìn request.

### Minh họa phân bố thời gian sống

~~~mermaid
flowchart LR
    A["Đối tượng mới tạo"] --> B{"Còn được tham chiếu<br/>sau chu kỳ GC?"}
    B -->|Không| C["Thu hồi sớm"]
    B -->|Có| D["Tiếp tục sống"]
    D --> E{"Sống qua nhiều<br/>chu kỳ tiếp theo?"}
    E -->|Không| F["Thu hồi ở chu kỳ sau"]
    E -->|Có| G["Có thể được promotion"]
~~~

Đây là mô hình xác suất. Một object sống lâu có thể chết ngay sau khi được promotion; một object mới có thể cần sống suốt vòng đời process.

## 3. Young generation và old generation

Một thiết kế phổ biến chia heap thành:

| Vùng | Vai trò | Đặc điểm thường gặp |
| --- | --- | --- |
| **Young generation** | Chứa object mới tạo và object còn trẻ | Cấp phát nhanh; được thu gom thường xuyên; tỷ lệ object chết có thể cao |
| **Old generation / tenured generation** | Chứa object sống sót đủ lâu hoặc được đặt thẳng vào vùng già | Ít thu gom hơn; thường có nhiều object sống; chu kỳ thu gom có thể tốn công hơn |

Một số collector chia vùng trẻ nhỏ hơn:

- **Eden / allocation region:** nơi object mới thường được cấp phát.
- **Survivor spaces:** vùng dành cho object sống sót qua một chu kỳ, có thể luân phiên vai trò from-space và to-space.

Không phải collector nào cũng dùng đúng tên Eden, Survivor, Young và Old. Một collector theo vùng (region-based) có thể tổ chức các vùng vật lý theo cách khác nhưng vẫn phân loại tuổi hoặc thu thập dữ liệu sống sót để áp dụng chiến lược tương tự.

### Sơ đồ một heap phân thế hệ

~~~mermaid
flowchart TB
    H["Heap của runtime"]
    H --> Y["Young generation"]
    H --> O["Old generation"]
    Y --> E["Eden / vùng cấp phát mới"]
    Y --> S["Survivor spaces"]
    E -->|sống sót| S
    S -->|đạt ngưỡng tuổi| O
    S -->|chưa đạt ngưỡng| S
~~~

Sơ đồ chỉ mô tả một thiết kế điển hình. Thực tế có thể dùng copying collector, mark-and-sweep, mark-compact, region collector hoặc kết hợp nhiều thuật toán.

## 4. Vòng đời object trong collector phân thế hệ

Một object thường trải qua các bước khái niệm:

1. Được cấp phát trong vùng trẻ.
2. Được sử dụng trong chương trình.
3. Đến chu kỳ thu gom vùng trẻ, collector kiểm tra object còn reachable hay không.
4. Nếu không còn reachable, vùng chứa object có thể được thu hồi.
5. Nếu còn reachable, object có thể được sao chép hoặc giữ trong survivor region.
6. Nếu sống sót đủ số chu kỳ hoặc đạt chính sách tuổi/kích thước, object có thể được promotion sang vùng già.
7. Khi không còn reachable ở vùng già, object được thu hồi trong chu kỳ thu gom vùng già/toàn heap.

~~~mermaid
stateDiagram-v2
    [*] --> Young
    Young --> Reclaimed: không còn reachable tại young collection
    Young --> Survivor: còn reachable
    Survivor --> Reclaimed: mất reachable ở chu kỳ sau
    Survivor --> Survivor: tiếp tục sống, chưa promotion
    Survivor --> Old: đạt ngưỡng promotion
    Old --> Reclaimed: không còn reachable tại old/full collection
    Reclaimed --> [*]
~~~

**Promotion** không phải là một dấu hiệu cho thấy object chắc chắn sẽ sống đến khi process kết thúc. Nó chỉ là quyết định chuyển object sang vùng có chính sách thu gom khác, dựa trên tuổi, kích thước, áp lực bộ nhớ hoặc thuật toán của collector.

## 5. Minor, major và full collection

Tên gọi chu kỳ thu gom thay đổi giữa runtime. Một cách phân biệt khái niệm thường gặp:

| Tên thường dùng | Phạm vi thu gom | Mục tiêu |
| --- | --- | --- |
| **Minor GC / young collection** | Chủ yếu vùng trẻ | Thu hồi object chết trẻ với chi phí thấp và thường xuyên |
| **Major GC / old collection** | Vùng già, đôi khi kèm một số vùng khác | Thu hồi object già không còn reachable |
| **Full GC** | Có thể bao gồm toàn heap và các vùng liên quan | Thu gom rộng hơn, có thể xử lý các vùng mà chu kỳ nhỏ không bao phủ |

Không có định nghĩa thống nhất tuyệt đối cho “major” và “full” giữa mọi collector. Một số runtime dùng major để chỉ thu gom old generation; một số dùng thuật ngữ khác hoặc có chu kỳ concurrent/region-based không khớp hoàn toàn với cách phân loại này.

### Vì sao young collection có thể nhanh?

Giả sử heap có nhiều object cũ còn sống, nhưng vùng trẻ chứa rất nhiều object tạm đã chết. Nếu collector có thể tập trung vào vùng trẻ, nó không cần quét toàn bộ object già trong mỗi chu kỳ nhỏ.

Tuy nhiên, collector vẫn phải xem xét các nguồn tham chiếu có thể trỏ vào vùng trẻ, bao gồm:

- Root của chương trình như stack, register và biến toàn cục theo cách runtime nhận diện.
- Các object trẻ đang tham chiếu lẫn nhau.
- Object ở vùng già đang giữ tham chiếu tới object trẻ.
- Các vùng hoặc handle đặc biệt mà collector quy định phải quét.

Điểm thứ ba dẫn đến remembered set và write barrier.

## 6. Vấn đề tham chiếu từ old generation sang young generation

Giả sử object A ở vùng già giữ tham chiếu tới object B mới tạo ở vùng trẻ:

~~~text
Old generation:
    A ---------> B
                  |
                  v
Young generation
~~~

Khi thu gom chỉ vùng trẻ, nếu collector chỉ quét root và object trẻ mà bỏ qua A, nó có thể kết luận sai rằng B không còn reachable rồi thu hồi B. Nhưng A vẫn giữ tham chiếu hợp lệ tới B.

Quét toàn bộ old generation trong mọi minor collection có thể làm mất lợi ích hiệu năng. Do đó collector cần ghi nhớ những vùng già có thể chứa tham chiếu sang vùng trẻ.

### Remembered set

**Remembered set** là cấu trúc metadata giúp collector xác định các tham chiếu hoặc vùng nhớ cần xem xét khi thu gom một phần heap. Nó có thể lưu thông tin ở mức object, slot tham chiếu, page hoặc region tùy thiết kế.

Một dạng triển khai phổ biến dùng **card table**:

- Chia vùng nhớ thành các card nhỏ.
- Khi có thao tác ghi có khả năng tạo tham chiếu old-to-young, đánh dấu card liên quan là dirty.
- Trong young collection, collector quét các card dirty để tìm tham chiếu tới object trẻ.
- Sau khi xử lý, card được làm sạch hoặc cập nhật theo quy tắc collector.

~~~mermaid
flowchart TD
    A["Object A trong old generation"] --> B["Ghi tham chiếu tới object B"]
    B --> C["Write barrier"]
    C --> D["Đánh dấu card / remembered set"]
    D --> E["Young collection"]
    E --> F["Quét vùng được ghi nhớ"]
    F --> G["Giữ B nếu còn reachable"]
~~~

Remembered set không nhất thiết lưu chính xác mọi con trỏ theo cùng một cách. Có collector ghi lại card có thể chứa pointer, collector khác duy trì tập object hoặc region liên quan.

## 7. Write barrier: ghi nhận thay đổi tham chiếu

**Write barrier** là đoạn công việc phụ được thực hiện khi chương trình ghi một tham chiếu hoặc khi collector cần theo dõi thay đổi của heap. Trong generational GC, một write barrier thường giúp phát hiện trường hợp object già được cập nhật để trỏ tới object trẻ.

Ví dụ khái niệm:

~~~text
gán_tham_chiếu(object_già, object_trẻ):
    object_già.field = object_trẻ
    đánh_dấu_vùng_chứa_field_là_dirty()
~~~

Thao tác đánh dấu phải được thực hiện theo hợp đồng của collector để không bỏ sót tham chiếu. Nếu chương trình ghi pointer mà không đi qua cơ chế barrier cần thiết, young collection có thể không nhận ra object trẻ còn reachable từ old generation.

### Write barrier có chi phí gì?

- Thêm công việc vào một số thao tác ghi tham chiếu.
- Tăng metadata và hoạt động cập nhật card/remembered set.
- Có thể làm tăng chi phí khi chương trình ghi rất nhiều pointer vào các object già.
- Trong một số thiết kế, barrier có thể dùng cơ chế kiểm tra nhanh và chỉ xử lý đầy đủ khi điều kiện cần thiết xảy ra.

Barrier không phải lúc nào cũng là một lời gọi hàm tốn kém; compiler/JIT/runtime có thể chèn mã nhỏ hoặc dùng cơ chế phần cứng phù hợp. Nhưng về mặt thuật toán, nó là chi phí cần tính đến.

## 8. Promotion: khi nào object chuyển sang vùng già?

Một object có thể được promotion khi:

- Sống sót qua một số chu kỳ young collection.
- Đạt ngưỡng tuổi (age threshold) do collector đặt.
- Kích thước object vượt một ngưỡng và collector muốn tránh sao chép nhiều lần.
- Vùng survivor thiếu chỗ hoặc chính sách thích ứng quyết định chuyển sớm.
- Collector dùng chính sách region/tenuring khác.

Không có ngưỡng promotion chung cho mọi runtime. Nó có thể được điều chỉnh động theo tỷ lệ sống sót, dung lượng survivor, áp lực bộ nhớ hoặc mục tiêu pause time.

### Chi phí promotion

- **Copying cost:** nếu collector di chuyển object, nó phải sao chép nội dung và cập nhật tham chiếu liên quan.
- **Tăng áp lực old generation:** object sống lâu chiếm vùng già, có thể làm chu kỳ old collection xảy ra sớm hơn.
- **Fragmentation hoặc compaction:** tùy collector, chuyển object có thể ảnh hưởng bố trí vùng nhớ.
- **Premature promotion:** object được chuyển sang old nhưng chết ngay sau đó; collector có thể phải chờ chu kỳ old collection mới thu hồi.

### Promotion không đồng nghĩa dữ liệu được lưu bền vững

“Old generation” chỉ nói về phân loại trong heap của runtime. Object ở old generation vẫn nằm trong bộ nhớ của process và thường mất khi process kết thúc. Nó không phải dữ liệu trên đĩa, không phải cache bền vững và không có nghĩa object tồn tại lâu hơn process.

## 9. Object lớn và các vùng đặc biệt

Một số collector không đưa object lớn vào nursery thông thường vì chi phí sao chép hoặc quản lý sẽ cao. Chúng có thể đặt object lớn vào:

- Large object space (LOS).
- Vùng riêng theo kích thước.
- Region được quản lý bằng chính sách khác.
- Vùng non-moving hoặc pinned.

Ví dụ buffer ảnh, mảng lớn, vùng dữ liệu giải nén hoặc bảng số liệu có thể vượt ngưỡng object lớn. Các vùng này có thể được thu gom cùng old generation hoặc theo chu kỳ riêng.

Không nên giả định mọi object lớn đều được promotion theo đúng số lần sống sót. Chính sách phụ thuộc collector và cấu trúc heap.

## 10. Giả định phân thế hệ có thể không đúng

Generational GC có lợi khi phân bố lifetime của workload phù hợp. Nhưng có những workload mà giả định object chết trẻ không còn đúng:

| Workload | Đặc điểm lifetime | Tác động có thể có |
| --- | --- | --- |
| Cache có giới hạn kém | Nhiều object mới được giữ lâu | Promotion nhiều, old generation tăng |
| Object pool tái sử dụng | Object được tạo một lần rồi giữ lâu để tái sử dụng | Nhiều object sống sót dù không hoạt động |
| Buffer cho streaming dài hạn | Một số buffer tồn tại qua nhiều chu kỳ | Tăng survivor/promotion |
| Workload tạo rất nhiều object nhỏ tạm thời | Tỷ lệ chết trẻ cao | Thường phù hợp với young collection |
| Phân tích dữ liệu giữ phần lớn graph | Nhiều object sống cùng thời gian | Tỷ lệ sống sót cao, young collection phải copy/scan nhiều |
| Hệ thống có deadline rất chặt | Pause dù ngắn cũng có thể gây vi phạm | Cần xem collector real-time/concurrent và giới hạn pause |

Một object pool có thể giảm allocation churn, nhưng nếu pool giữ hàng triệu object không cần thiết, nó làm heap sống tăng và khiến GC không thể thu hồi chúng. Pool không tự động tốt hơn cấp phát object mới.

### Khi survivor rate cao

Nếu phần lớn object ở young generation còn sống mỗi chu kỳ:

- Young collection phải xử lý nhiều object hơn.
- Survivor space có thể nhanh đầy.
- Promotion xảy ra nhiều hơn.
- Old generation tăng nhanh.
- Major/full collection có thể xuất hiện thường xuyên hơn.

Khi đó, cần tìm nguyên nhân giữ object: cache, listener, callback, queue, task chưa hoàn tất, static/global registry hoặc cấu trúc tham chiếu ngoài dự kiến.

## 11. Generational GC và các kiểu collector khác

Phân thế hệ là một **chiến lược phân loại theo tuổi**, không phải một thuật toán đánh dấu/di chuyển cụ thể. Một collector phân thế hệ có thể kết hợp nhiều kỹ thuật:

| Kỹ thuật | Mục đích |
| --- | --- |
| **Copying collection** | Di chuyển object sống sang vùng mới, bỏ lại vùng cũ để tái sử dụng |
| **Mark-and-sweep** | Đánh dấu object reachable rồi thu hồi vùng của object không được đánh dấu |
| **Mark-compact** | Đánh dấu rồi dồn object sống để giảm fragmentation |
| **Incremental collection** | Chia công việc thu gom thành nhiều bước nhỏ |
| **Concurrent collection** | Thực hiện một phần công việc GC song song với chương trình |
| **Region-based collection** | Chia heap thành vùng và chọn vùng để thu gom theo chính sách |

Một collector có thể dùng copying cho young generation và mark-compact cho old generation. Collector khác có thể thu gom theo region và theo dõi tuổi mà không có hai vùng young/old cố định theo cách đơn giản.

### Stop-the-world và concurrent GC

Một số pha GC cần tạm dừng các thread ứng dụng để có snapshot nhất quán hoặc cập nhật tham chiếu an toàn. Đây là **stop-the-world pause**. Collector concurrent cố gắng thực hiện một phần công việc trong khi ứng dụng vẫn chạy, nhưng thường cần barrier và cơ chế đồng bộ bổ sung.

Generational GC không đồng nghĩa mọi minor collection đều rất ngắn hoặc không dừng ứng dụng. Pause phụ thuộc số object sống, root scanning, remembered set, kích thước vùng, tốc độ cấp phát và trạng thái hệ thống.

## 12. Các chỉ số cần theo dõi

Để đánh giá hiệu quả của phân thế hệ, không chỉ nhìn tổng heap:

| Chỉ số | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Allocation rate** | Tốc độ tạo object/byte mới | Ứng dụng tạo dữ liệu tạm nhanh đến mức nào? |
| **Young collection frequency** | Tần suất thu gom vùng trẻ | Nursery có quá nhỏ hoặc allocation rate quá cao không? |
| **Young collection pause** | Thời gian dừng ở mỗi chu kỳ trẻ | Pause có ảnh hưởng latency không? |
| **Survivor rate** | Tỷ lệ dữ liệu sống sót sau young collection | Giả định chết trẻ có đúng với workload không? |
| **Promotion rate** | Tốc độ object/byte chuyển sang old | Old generation có tăng quá nhanh không? |
| **Old generation occupancy** | Dung lượng vùng già đang sử dụng | Có nhiều dữ liệu sống lâu hoặc retention không? |
| **Major/full GC frequency** | Tần suất chu kỳ thu gom rộng | Có áp lực old generation hoặc heap không? |
| **Remembered set/card scan cost** | Chi phí xử lý tham chiếu old-to-young | Barrier/card scanning có đáng kể không? |
| **Throughput** | Tỷ lệ thời gian dành cho ứng dụng so với GC | GC có chiếm quá nhiều CPU không? |
| **Latency p95/p99** | Độ trễ đuôi của công việc | Pause hoặc cạnh tranh CPU có gây chậm request không? |

Tên metric và cách tính khác nhau giữa runtime. Hãy đọc định nghĩa từ công cụ đang dùng; không nên so sánh số “minor GC” của hai collector như thể chúng có cùng phạm vi.

## 13. Cách đọc một tình huống GC

Giả sử dịch vụ có:

- Allocation rate cao do mỗi request tạo nhiều object tạm.
- Young collection xảy ra thường xuyên nhưng pause ngắn.
- Promotion rate thấp.
- Old generation ổn định.

Đây có thể là hành vi bình thường của workload có nhiều object chết trẻ. Không nhất thiết phải loại bỏ mọi allocation.

Ngược lại, nếu:

- Survivor rate tăng.
- Promotion rate cao.
- Old generation tăng liên tục.
- Major/full GC ngày càng thường xuyên.

Thì cần điều tra object nào đang được giữ lâu hơn dự kiến, ví dụ cache không giới hạn, listener không tháo, queue bị backlog hoặc task chưa kết thúc.

### Ví dụ luồng object

~~~mermaid
flowchart LR
    R["Request mới"] --> T["Object tạm trong young"]
    T -->|hết request| D["Không còn reachable"]
    D --> G["Young GC thu hồi"]
    R --> C["Object được cache"]
    C --> S["Sống qua nhiều chu kỳ"]
    S --> P["Promotion sang old"]
    P -->|eviction / hết nhu cầu| O["Không còn reachable"]
    O --> M["Old/full collection thu hồi"]
~~~

Sơ đồ nhấn mạnh object được cache sống lâu vì còn reachable. Khi cache loại bỏ tham chiếu, object mới đủ điều kiện để GC thu hồi ở chu kỳ thích hợp; việc xóa khỏi cache không nhất thiết làm bộ nhớ được trả ngay.

## 14. Những cách tối ưu thường hữu ích

1. **Giảm retention không cần thiết:** đặt giới hạn cache, TTL, eviction và tháo listener/callback khi kết thúc.
2. **Hoàn tất task đúng hạn:** queue backlog hoặc task bị treo có thể giữ graph object lớn.
3. **Giảm allocation churn nếu đã đo thấy vấn đề:** tái sử dụng buffer có kiểm soát hoặc xử lý theo batch; không tạo pool vô hạn.
4. **Giữ dữ liệu cùng lifetime ở cùng phạm vi:** region/arena hoặc batch allocation có thể phù hợp khi một nhóm object cùng hết hạn.
5. **Chú ý tham chiếu old-to-young:** cấu trúc già bị cập nhật liên tục có thể làm tăng barrier/card scanning.
6. **Tránh promotion sớm không cần thiết:** không giữ object tạm qua nhiều chu kỳ chỉ vì cache hoặc queue vô tình tham chiếu chúng.
7. **Xem xét object lớn:** tránh tạo nhiều mảng lớn liên tục nếu collector phải xử lý vùng riêng hoặc fragmentation.
8. **Đo trước khi đổi cấu hình:** điều chỉnh kích thước young/old, ngưỡng promotion hoặc heap chỉ khi metric cho thấy nguyên nhân phù hợp.

Không nên tối ưu bằng cách giữ mọi object sống lâu để tránh allocation. Việc giữ object làm giảm lượng rác nhưng có thể tăng live set và chi phí old collection. Mục tiêu là quản lý lifetime đúng với nhu cầu, không phải ép mọi object sống lâu hoặc chết sớm.

## 15. Ví dụ thực tế

### Ví dụ A — API xử lý nhiều request ngắn

Mỗi request tạo parser state, buffer và object kết quả. Sau khi response gửi xong, các object tạm không còn reachable. Nếu phần lớn request kết thúc nhanh, young generation có thể thu hồi nhiều object với chi phí thấp.

Điều cần kiểm tra: buffer có bị lưu trong cache toàn cục ngoài ý muốn không; callback có giữ request context không; task nền có tiếp tục giữ dữ liệu sau response không.

### Ví dụ B — Cache cấu hình

Một service tạo object cấu hình khi startup rồi giữ trong registry. Object sống qua nhiều chu kỳ young GC và có thể được promotion. Đây là hành vi dự kiến. Khi reload cấu hình, phiên bản cũ chỉ có thể thu hồi sau khi mọi reader/task không còn tham chiếu.

### Ví dụ C — Queue bị backlog

Một queue chứa hàng triệu job. Mỗi job giữ payload và metadata. Dù job đã cũ, nó vẫn reachable từ queue nên GC không thể thu hồi. Young collection có thể promotion các job sống lâu, khiến old generation tăng. Giải pháp là xử lý backlog, giới hạn queue và chính sách drop/retry phù hợp.

### Ví dụ D — Object pool

Pool giữ sẵn object để tái sử dụng. Các object trong pool còn reachable và thường sống lâu. Pool có thể giảm allocation rate, nhưng cần giới hạn số lượng và xóa object không cần. Nếu pool giữ quá nhiều buffer lớn, old generation hoặc vùng đặc biệt có thể chiếm phần lớn heap.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| Object vào old generation là object không thể chết | Nó vẫn có thể mất reachable và được thu hồi ở chu kỳ phù hợp |
| Minor GC chỉ quét young mà không cần nhìn nơi khác | Collector cần xét roots và tham chiếu từ old sang young qua remembered set hoặc cơ chế tương đương |
| Promotion có nghĩa dữ liệu bền vững | Old generation vẫn là bộ nhớ runtime trong process |
| GC luôn chạy khi object vừa hết dùng | GC chạy theo chính sách và áp lực bộ nhớ; không nhất thiết ngay lập tức |
| Tăng young generation luôn làm GC nhanh hơn | Vùng lớn hơn có thể giảm tần suất nhưng tăng lượng dữ liệu cần xử lý mỗi chu kỳ |
| Object pool luôn giảm chi phí GC | Pool có thể giữ object sống lâu, tăng live set và retention |
| GC phân thế hệ bảo đảm pause ngắn | Pause còn phụ thuộc số object sống, root scan, barrier, old collection và cấu hình |
| Mọi runtime đều có young/old generation | Nhiều runtime dùng GC không phân thế hệ hoặc quản lý bộ nhớ thủ công/reference counting |

## 17. Bài tập tự kiểm tra

**Câu 1.** Vì sao nhiều runtime phân vùng heap thành young và old generation?

**Gợi ý trả lời:** Nhiều object chết trẻ; tập trung thu gom vùng trẻ có thể giảm lượng dữ liệu phải xem xét trong mỗi chu kỳ nhỏ.

**Câu 2.** Object sống sót qua ba lần young collection có chắc chắn sẽ sống đến khi process kết thúc không?

**Gợi ý trả lời:** Không. Promotion chỉ là phân loại theo chính sách/tuổi. Object vẫn có thể mất reachable và bị thu hồi trong chu kỳ sau.

**Câu 3.** Vì sao minor GC cần remembered set hoặc cơ chế tương đương?

**Gợi ý trả lời:** Vì object ở old generation có thể giữ tham chiếu tới object trẻ. Nếu bỏ qua các tham chiếu đó, collector có thể thu hồi nhầm object vẫn còn reachable.

**Câu 4.** Write barrier giúp giải quyết vấn đề gì?

**Gợi ý trả lời:** Nó ghi nhận các thay đổi tham chiếu cần thiết, chẳng hạn old-to-young, để remembered set/card table phản ánh đúng quan hệ giữa các thế hệ.

**Câu 5.** Promotion rate tăng liên tục có thể gợi ý vấn đề nào?

**Gợi ý trả lời:** Nhiều object sống lâu hơn dự kiến hoặc bị giữ bởi cache, queue, listener, task hay registry. Cần xem survivor rate và đường tham chiếu.

**Câu 6.** Object pool có thể làm GC tốn kém hơn trong trường hợp nào?

**Gợi ý trả lời:** Khi pool giữ quá nhiều object không còn cần thiết, làm live set và old generation tăng; collector không thể thu hồi object còn reachable.

**Câu 7.** Generational GC có đồng nghĩa không có stop-the-world pause không?

**Gợi ý trả lời:** Không. Một số pha vẫn có thể dừng thread ứng dụng; pause phụ thuộc collector và workload.

**Câu 8.** Nếu old generation tăng nhanh nhưng allocation rate ổn định, nên điều tra điều gì?

**Gợi ý trả lời:** Retention, promotion, cache, queue backlog, listener, task chưa kết thúc và các tham chiếu giữ object sống lâu.

## 18. Ghi nhớ

**Generational GC** chia đối tượng theo tuổi để tận dụng quan sát rằng nhiều object chết trẻ và object sống sót thường có xu hướng sống lâu hơn. Young generation được thu gom thường xuyên; object còn reachable có thể tiếp tục ở survivor region hoặc được promotion sang old generation. Object ở old vẫn có thể chết và được thu hồi.

Để thu gom vùng trẻ an toàn, collector phải tính đến tham chiếu từ root và từ object già sang object trẻ; remembered set, card table và write barrier giúp theo dõi các mối liên hệ này. Hiệu quả của phân thế hệ phụ thuộc workload, survivor rate, promotion rate, live set và chi phí pause. **Tuổi chỉ là tín hiệu thống kê về lifetime, không phải cam kết rằng object sẽ còn được dùng.**
