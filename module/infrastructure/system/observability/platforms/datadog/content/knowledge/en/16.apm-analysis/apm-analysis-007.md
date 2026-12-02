# Tổng hợp spans theo thuộc tính và tạo phân tích

Một trace giúp hiểu đường thực thi của một công việc. Khi cần biết các trường hợp đó tập trung ở phiên bản, region hoặc loại thao tác nào, cần tổng hợp nhiều spans thành các nhóm và thống kê.

Trong Datadog Trace Explorer và các khả năng phân tích APM tương ứng, người dùng có thể chọn tập spans, chia theo thuộc tính rồi tính các đại lượng được hỗ trợ. Kết quả có ý nghĩa khi đơn vị quan sát, tập đầu vào và phép tổng hợp được định nghĩa rõ.

Bài học dùng một tập spans checkout tổng hợp để thiết kế phân tích có thể kiểm chứng bằng tay. Tên field, dạng hiển thị, giới hạn nhóm và những phép tính sẵn có cần được xác nhận trong tài khoản thực tế.

## 1. Từ span đơn lẻ đến phân tích nhóm

Một mô hình:

```text
Query chọn spans
  → group by thuộc tính
  → tính count hoặc thống kê giá trị
  → trình bày theo thời gian/bảng/phân bố
  → mở spans/traces đại diện để kiểm chứng
```

| Thành phần | Câu hỏi |
| --- | --- |
| Tập đầu vào | Những spans nào đủ điều kiện vào phân tích? |
| Đơn vị quan sát | Mỗi span đại diện request, attempt, query hay bước nghiệp vụ? |
| Thuộc tính nhóm | Muốn so version, region, resource hay outcome? |
| Đại lượng | Count, duration, giá trị numeric hoặc công thức nào? |
| Thời gian | Cửa sổ và bucket đang dùng có nghĩa gì? |
| Tính đại diện | Tập đó có thể mô tả toàn traffic hay chỉ dữ liệu được giữ? |

Group by thay cách chia dữ liệu, không tự đổi một child span thành request hoặc bổ sung những spans chưa có trong tập.

## 2. Chọn đơn vị span trước khi đếm

Một request có thể tạo:

```text
HTTP request span
└─ Checkout business span
   ├─ Payment attempt 1
   ├─ Payment attempt 2
   └─ Database query
```

Đếm mọi spans của service trả lời số thao tác được ghi nhận trong tập chọn, không tự là số request.

Nếu muốn so kết quả checkout, có thể chọn đúng operation/span name của đơn vị nghiệp vụ. Nếu muốn so attempt, chọn các span attempt tương ứng và giữ tên kết quả theo đơn vị đó.

### 2.1. Root toàn trace không phải mọi inbound request

Một trace có thể bắt đầu ở frontend rồi đi qua checkout. Span vào checkout không phải global root nhưng vẫn là một request của checkout theo instrumentation.

Không chọn root theo trực giác rồi gọi count đó là traffic của mọi service trong trace.

### 2.2. Filter phải mô tả cùng đơn vị

Một query minh họa cho custom operation lab:

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

Nó chỉ phù hợp nếu operation thực sự được phát và mỗi span tương ứng một đơn vị checkout theo hợp đồng. Nếu nguồn dùng tên khác, đọc dữ liệu thực tế trước khi phân tích.

Không lấy error child spans làm tử số rồi lấy checkout spans làm mẫu số và gọi là tỷ lệ checkout lỗi.

## 3. Xác định tập dữ liệu khả dụng

Spans có thể qua nhiều lớp:

```mermaid
flowchart LR
    A[Instrumentation tạo spans] --> B[Lựa chọn/thu thập trước intake nếu có]
    B --> C[Spans tiếp nhận]
    C --> D[Chính sách khả dụng để query]
    D --> Q[Query chọn tập phân tích]
    Q --> G[Nhóm và thống kê]
```

Tập query có thể chịu thời gian lưu giữ, quyền, chế độ/dataset và các giới hạn của sản phẩm. Một số khả năng phân tích có thể dùng dữ liệu mới theo cơ chế khác với tìm lịch sử.

Cần biết:

- Organization/site và danh tính truy cập.
- Khoảng thời gian và timezone.
- Tập spans đang được truy vấn.
- Sampling hoặc lựa chọn dữ liệu ở trước/sau intake.
- Phần thống kê có thông tin xấp xỉ/giới hạn cần đọc không.

Metric/thống kê APM có thể được tạo theo đường riêng. Count từ phân tích spans không tự tương đương tổng traffic được metric đó mô tả.

## 4. Bộ dữ liệu minh họa có thể tính bằng tay

Giả sử sáu spans cùng operation `checkout.submit`, cùng môi trường lab, mỗi span là một lần checkout có kết quả theo hợp đồng:

| Span | Version | Region | Outcome | Duration |
| --- | --- | --- | --- | --- |
| S1 | `v1` | `region-1` | `success` | 100 ms |
| S2 | `v1` | `region-1` | `success` | 150 ms |
| S3 | `v1` | `region-1` | `technical_error` | 1.200 ms |
| S4 | `v2` | `region-1` | `success` | 200 ms |
| S5 | `v2` | `region-1` | `technical_error` | 1.500 ms |
| S6 | `v2` | `region-2` | `success` | 250 ms |

Trong ví dụ này, các technical_error cũng được instrumentation nhận diện lỗi theo cùng hợp đồng. Trên nguồn thật, phải kiểm tra outcome và error status thay vì mặc định chúng luôn trùng nghĩa.

Toàn tập:

```text
Count spans = 6
Tổng duration = 3400 ms
Average duration = 3400 / 6 ≈ 566,67 ms
Count technical_error = 2
Tỷ lệ trong tập minh họa = 2 / 6 ≈ 33,33%
```

Sáu trường hợp đủ để luyện phép tính, chưa đủ để đưa ra kết luận thống kê bền vững về một hệ thống production.

## 5. Nhóm theo thuộc tính phân loại

### 5.1. Theo version

| Version | Count spans | Error spans | Average duration |
| --- | --- | --- | --- |
| `v1` | 3 | 1 | Khoảng 483,33 ms |
| `v2` | 3 | 1 | 650 ms |

v2 có average cao hơn trong tập, nhưng chưa đủ để kết luận code v2 chậm hơn. Cần xem loại request, quy mô dữ liệu, vị trí, warm-up và số mẫu.

### 5.2. Theo region

| Region | Count spans | Error spans | Average duration |
| --- | --- | --- | --- |
| `region-1` | 5 | 2 | 630 ms |
| `region-2` | 1 | 0 | 250 ms |

Region-2 chỉ có một quan sát. Đặt số mẫu cạnh latency giúp tránh so hai nhóm như có cùng độ chắc chắn.

### 5.3. Theo tổ hợp version và region

Có ba tổ hợp thực sự xuất hiện:

```text
v1, region-1
v2, region-1
v2, region-2
```

Không có `v1, region-2` trong dữ liệu. Nhóm không xuất hiện không tự là một nguồn đã đo giá trị 0 hoặc bằng chứng không có traffic thực tế ngoài tập query.

### 5.4. Thuộc tính có thể thiếu

Một phần spans thiếu region có thể làm góc nhìn nhóm không bao phủ theo cách người dùng nghĩ. Hành vi hiển thị nhóm thiếu phụ thuộc khả năng truy vấn.

Kiểm tra field trên spans mẫu, so số lượng có/thiếu theo phép phân tích hỗ trợ và ghi giới hạn. Không tự điền region mặc định nếu không có cơ sở.

## 6. Chọn đại lượng tổng hợp

| Đại lượng | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Count spans | Có bao nhiêu span khớp trong tập phân tích? | Không tự là số request hoặc traces duy nhất |
| Average duration | Thời lượng trung bình của những quan sát được chọn? | Có thể che phần đuôi và bị ảnh hưởng bởi composition |
| Min/Max duration | Biên trong tập quan sát? | Một outlier không mô tả toàn nhóm |
| Percentile duration | Ngưỡng phân vị theo cơ chế hỗ trợ? | Cần số mẫu và tập đủ đại diện |
| Sum numeric attribute | Tổng một đại lượng cộng được trên những spans hợp lệ? | Phải cùng đơn vị và tránh đếm lặp |
| Distinct/unique nếu được hỗ trợ | Có bao nhiêu giá trị định danh khác nhau theo định nghĩa? | Có thể có semantics/xấp xỉ riêng, không suy từ count thường |

### 6.1. Sum duration không phải thời gian thực của hệ thống

Nhiều spans có thể chạy song song hoặc lồng nhau. Tổng duration có thể biểu diễn tổng thời lượng thao tác được ghi trong tập, nhưng không tự là wall-clock thời gian trôi qua hoặc CPU time.

Đặt tên rõ nếu dùng thống kê này. Muốn hiểu latency một request, mở timeline; muốn hiểu CPU, dùng nguồn tài nguyên/profile phù hợp.

### 6.2. Numeric attribute cần schema và đơn vị

Một attribute `cart.item_count` có thể là số item của thao tác. `customer_id` dù có dạng số vẫn là định danh, không phải đại lượng nên average.

Nếu duration custom lúc là string, lúc numeric hoặc trộn milliseconds/seconds, một phép measure chung có thể thiếu mẫu hoặc sai nghĩa.

Tạo metadata phân tích không thay bước sửa/parse kiểu dữ liệu nguồn.

## 7. Không trung bình các average nhóm tùy ý

Trong ví dụ, hai region có average 630 và 250 ms. Trung bình hai kết quả là:

```text
(630 + 250) / 2 = 440 ms
```

Average trên sáu spans là 566,67 ms vì region-1 có năm quan sát còn region-2 có một.

Nếu có count đúng cùng tập và cùng khoảng, có thể gộp average bằng trọng số:

```text
(630 × 5 + 250 × 1) / (5 + 1) ≈ 566,67 ms
```

Hai cách đầu trả lời câu hỏi khác nhau: trung bình hai nhóm có trọng số bằng nhau và trung bình các quan sát.

### Percentile không gộp bằng trung bình

Biết p95 từng region không đủ để lấy average ra p95 toàn tập. Cần dữ liệu phân bố hoặc khả năng tính trên tập gộp phù hợp.

Ngay cả average có trọng số của các p95 cũng không khôi phục phân bố gốc. Đừng dùng một formula hợp lệ về số học để đổi nghĩa percentile.

## 8. Tính tỷ lệ trên cùng đơn vị và phạm vi

Trong tập minh họa:

```text
technical_error_ratio =
    count checkout spans technical_error / count all selected checkout spans
```

Theo region-1 là 2/5 = 40%; region-2 là 0/1 = 0%. Trung bình hai tỷ lệ là 20%, khác 2/6 ≈ 33,33% của tập gộp.

Nếu cần tỷ lệ toàn tập, gộp tử số và mẫu số phù hợp trước khi chia. Không trung bình các tỷ lệ không trọng số của nhóm có số mẫu khác nhau.

### 8.1. Tử số phải là tập con có cùng nghĩa

Nếu error status chỉ có trên child spans, không ghép chúng với mẫu số parent spans rồi gọi là tỷ lệ parent lỗi. Kiểm tra outcome cuối, retry và ranh giới thao tác.

### 8.2. Filter lỗi trước có thể mất mẫu số

Một query chỉ chọn `status:error` có thể dùng để đọc nhóm lỗi. Nếu lấy count query đó làm cả quần thể, không thể suy tỷ lệ lỗi mọi checkout.

Dùng hai tập cùng scope, cùng đơn vị, cùng group/time và chỉ khác điều kiện lỗi khi khả năng công thức hỗ trợ. Kiểm tra từng query riêng trước khi chia.

### 8.3. Mẫu số bằng 0 hoặc thiếu

Không có spans trong tập khả dụng khác với nguồn đã ghi 100 request và 0 lỗi. Cần thiết kế trạng thái không đủ dữ liệu, quyền/retention và sức khỏe nguồn.

Một phép điền 0 không tự xác nhận source còn hoạt động hoặc sampling đã giữ đủ.

## 9. Lọc trước tổng hợp thay đổi câu hỏi

Nếu chọn spans có duration lớn hơn 500 ms trong bộ dữ liệu, chỉ còn S3 và S5. Cả hai là technical_error trong ví dụ.

Kết quả error share của tập chậm là 100%, không phải tỷ lệ lỗi của mọi checkout. Average duration cũng chỉ mô tả các quan sát vượt ngưỡng.

```mermaid
flowchart LR
    A[Tập spans khả dụng] --> F[Filter service/operation/thời gian và điều kiện]
    F --> G[Group by thuộc tính]
    G --> M[Tính thống kê]
    M --> R[Kết quả chỉ cho tập đã chọn]
```

Khi chuyển từ tìm chi tiết về xem tổng quan, kiểm tra những filter còn giữ trong giao diện. Một ngưỡng duration dùng để debug có thể vô tình làm dashboard phân tích chỉ còn outliers.

## 10. Tổng hợp theo thời gian

Một bảng cho cả cửa sổ và một timeseries chia bucket có thể trả lời các câu khác nhau.

| Dạng | Câu hỏi |
| --- | --- |
| Một count cho cửa sổ | Có bao nhiêu spans khớp trong khoảng? |
| Count theo bucket | Số quan sát thay đổi ra sao theo nhịp thời gian? |
| Average duration theo bucket | Mức duration của tập từng khoảng thay đổi thế nào? |
| Percentile theo bucket | Phần đuôi của từng tập thời gian biến động ra sao? |

Cần hiểu mốc timestamp mà hệ thống dùng cho span/query và cách xử lý dữ liệu đến muộn. Đừng mặc định mọi bucket đều là sự kiện hoàn tất theo cùng định nghĩa với một metric nghiệp vụ khác.

### 10.1. Count không tự là rate

Nếu có 60 spans trong một phút, con số 60 của bucket không tự là 60 spans/giây. Chọn phép biểu diễn và đơn vị theo khả năng query, giữ rõ độ dài bucket.

### 10.2. Trung bình các bucket có thể lệch

Một phút có 1 span và phút khác có 1000 spans. Trung bình hai average không trọng số không phải average của 1001 quan sát.

Tương tự, average các điểm p95 theo thời gian không tạo p95 của toàn cửa sổ.

### 10.3. Đổi cửa sổ làm đổi kết quả

Cửa sổ dài có thể trộn deployments hoặc loại traffic khác; bucket rộng có thể làm mờ đỉnh ngắn. Ghi cấu hình thời gian khi lưu/chia sẻ phân tích.

## 11. Chọn hình thức phân tích theo câu hỏi

### Bảng hoặc Top list

Hữu ích khi so version/region/resource. Đặt count cạnh latency và chọn tiêu chí sắp xếp rõ.

Top theo error count khác Top theo error ratio hay p95. Không cộng những nhóm đang hiển thị có giới hạn rồi gọi là toàn tập.

### Timeseries

Hữu ích để tìm thời điểm bắt đầu thay đổi và liên hệ deploy/tải. Giữ cùng phạm vi khi chuyển sang traces đại diện.

### Phân bố

Nếu khả năng phân tích hỗ trợ, giúp nhìn nhóm nhanh/chậm thay vì chỉ một average. Phải hiểu số mẫu và tập dữ liệu.

### Drill-down

Sau khi nhóm nổi bật, mở spans/traces trong nhóm để xem cơ chế. Một thống kê nhóm không tự chứng minh nguyên nhân.

Không cần dùng mọi dạng hiển thị. Chọn hình thức làm quyết định dễ kiểm tra nhất.

## 12. Quy trình tạo một phân tích trong Datadog

1. Viết câu hỏi và đơn vị quan sát.
2. Chọn thời gian/dataset/phạm vi quyền.
3. Tạo query cơ bản theo service/env rồi chọn operation/resource.
4. Mở vài spans để xác nhận fields cùng kiểu.
5. Chọn count hoặc measure/thống kê được hỗ trợ.
6. Thêm một chiều nhóm có ý nghĩa trước khi mở rộng nhiều chiều.
7. Kiểm tra số mẫu, nhóm thiếu và giới hạn hiển thị.
8. Đối chiếu một phần nhỏ bằng tính tay hoặc fixture.
9. Mở traces đại diện để kiểm tra giả thuyết.
10. Lưu/chia sẻ query, thời gian và định nghĩa kết quả nếu cần theo khả năng sản phẩm.

### Ví dụ câu hỏi

“Trong tập checkout spans khả dụng của lab, duration và tỷ lệ technical_error khác nhau giữa các version như thế nào?”

Câu này cố ý ghi giới hạn tập đầu vào. Nếu mục tiêu là toàn traffic production, cần nguồn và phương pháp đo quy mô tương ứng.

## 13. Điều kiện so sánh nhóm

### Version

Kiểm tra loại request, warm-up, cache, traffic và tài nguyên. Một nhóm mới ít dữ liệu không có cùng độ chắc chắn với nhóm đã chạy lâu.

### Region hoặc cluster

Có thể khác công suất, phụ thuộc hoặc khoảng cách giao tiếp. Giữ scope và metadata đúng, không gán region của collector làm region service.

### Resource

Tác vụ báo cáo và endpoint trả lời nhanh có mục tiêu khác. Raw duration cao nhất không tự quyết định ưu tiên.

### Outcome

Nhóm lỗi có thể kéo dài do timeout hoặc ngắn do fail-fast. So duration cần đọc cùng kết quả; latency giảm nhưng lỗi tăng không tự là cải thiện.

### Phạm vi lựa chọn dữ liệu

Nếu lỗi/chậm được ưu tiên giữ, tỷ lệ và phân bố tập được query có thể khác traffic thực. Không bù bằng một hệ số chung chưa có cơ sở.

## 14. Cardinality và giới hạn nhóm

Thêm nhiều chiều group by làm nhiều tổ hợp, ngay cả khi chỉ hiển thị một số nhóm. Request ID, URL đầy đủ có mã riêng hoặc message tự do thường không phù hợp cho bảng tổng quan.

Chọn danh mục ổn định như outcome, normalized route hoặc một lớp workflow hữu hạn. Giữ định danh chi tiết để tìm một tình huống khi có mục đích và được phép.

Giới hạn query/Top N có thể ảnh hưởng những nhóm nhìn thấy. Đọc thông tin khả dụng và dùng truy vấn tổng phù hợp khi cần toàn phạm vi.

Bỏ group by không tự giảm số spans đã thu hoặc cardinality metadata nguồn. Tối ưu phân tích và tối ưu thu thập là hai việc ở các chặng khác nhau.

## 15. Phân tích ad hoc khác tạo metric từ spans

Một bảng phân tích trong Explorer trả lời query trên tập đang khả dụng. Tạo custom metric từ spans là một cấu hình sinh dữ liệu mới theo khả năng sản phẩm, với tập đầu vào, tags và vòng đời riêng.

Không mặc định lưu một view sẽ tự phát metric dài hạn. Ngược lại, metric đã tạo có thể không dùng đúng tập chi tiết Explorer còn tìm ở một thời điểm sau đó.

Nếu chuyển một phân tích thành metric hoặc monitor, ghi rõ:

- Đơn vị span và điều kiện chọn.
- Điểm sampling/lựa chọn dữ liệu ảnh hưởng.
- Kiểu metric/phép tổng hợp và đơn vị.
- Những fields trở thành tags.
- Dữ liệu thiếu cùng các giới hạn query.
- Chủ sở hữu và mức sử dụng cần theo dõi.

Một attribute có nhiều giá trị không nên được đưa vào mọi metric chỉ vì đã dùng được để drill-down.

## 16. Ghi kết quả theo mức chắc chắn

Một kết luận có thể là:

```text
Trong tập checkout spans khả dụng của khoảng thử, v2 có average
cao hơn v1. v2 cũng có một nhóm region khác chỉ có một quan sát,
nên chưa đủ bằng chứng quy khác biệt cho code. Các spans lỗi có
duration cao trong fixture. Cần so loại request, tăng số quan sát
đại diện và mở traces để kiểm tra phần chờ trước khi kết luận.
```

Không cần làm mọi kết luận dài, nhưng phải tách số liệu, phạm vi và giả thuyết. Một bảng có nhiều chữ số thập phân không tăng tính đại diện của sáu quan sát.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Count mọi span được gọi là request | Sai đơn vị quan sát | Chọn operation/ràng buộc nguồn phù hợp |
| Chỉ query lỗi rồi tính tỷ lệ trên chính tập đó | Mất mẫu số | Tập tổng và lỗi cùng scope/unit |
| Trung bình average/ratio các nhóm tùy ý | Sai trọng số | Giữ count hoặc tử số/mẫu số đúng |
| Trung bình p95 để gộp | Không còn percentile đúng | Tính từ tập/phân bố phù hợp |
| Numeric ID được coi là measure | Phép toán không có nghĩa | Chọn theo nghĩa dữ liệu |
| Sum duration được gọi là CPU/wall time | Đếm chồng/lồng nhau | Dùng nguồn đo và tên thống kê đúng |
| Nhóm thiếu được coi là 0 | Bỏ sót metadata hoặc source | Kiểm tra dữ liệu thiếu |
| Top N được coi là toàn bộ | Kết luận tổng thiếu nhóm | Xác nhận giới hạn và tập đầy đủ |
| Lưu view được coi là tạo metric | Không có dữ liệu dài hạn như mong muốn | Phân biệt phân tích và cấu hình metric |

## 18. Bài thực hành tổng hợp theo thuộc tính

Trong tập lab hoặc dữ liệu được phép:

1. Định nghĩa một đơn vị span và chọn query phù hợp.
2. Ghi phạm vi thời gian/dataset cùng giới hạn sampling/lưu giữ.
3. Chọn một thuộc tính phân loại và một đại lượng numeric có nghĩa.
4. Tạo count cùng average/max hoặc percentile theo khả năng hỗ trợ.
5. Group theo version/region, giữ số mẫu cạnh kết quả.
6. Đối chiếu một nhóm nhỏ bằng tay.
7. Chứng minh average hai nhóm khác average toàn tập khi trọng số khác.
8. Tính tỷ lệ từ tử số/mẫu số cùng đơn vị.
9. Thử thêm filter duration, giải thích câu hỏi đã đổi ra sao.
10. Mở spans đại diện và viết kết luận có phạm vi cùng bước kiểm chứng tiếp.

Bài học hoàn tất khi người học giải thích được mỗi con số đến từ những spans nào và cách chia nhóm/tính toán đã tác động kết quả ra sao. Tổng hợp spans trong Datadog APM giúp phát hiện phạm vi đáng điều tra khi được dùng cùng hợp đồng đơn vị, tính đại diện và việc đọc lại các traces cụ thể.