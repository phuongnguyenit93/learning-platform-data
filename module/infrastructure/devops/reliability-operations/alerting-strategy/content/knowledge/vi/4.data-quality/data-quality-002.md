# Phân biệt giá trị bằng không, chuỗi thời gian vắng mặt và lỗi truy vấn

Một biểu đồ hiển thị số 0, một biểu đồ không có điểm dữ liệu và một truy vấn thất bại có thể trông giống nhau nếu giao diện chỉ để lại một khoảng trống. Trong vận hành, ba trạng thái này mang ý nghĩa rất khác nhau. Giá trị 0 có thể chứng minh rằng hệ thống đã đo và ghi nhận không có hoạt động. Chuỗi thời gian vắng mặt có thể có nghĩa là không có mẫu đo, không có đối tượng cần đo hoặc dữ liệu chưa tới. Lỗi truy vấn cho biết phép đọc dữ liệu không hoàn tất thành công.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, phân biệt đúng các trạng thái này là điều kiện để cảnh báo dựa trên tín hiệu sức khỏe dịch vụ và SLO đáng tin cậy. Nếu biến dữ liệu thiếu thành số 0, hệ thống có thể báo dịch vụ khỏe mạnh trong khi mất khả năng quan sát. Nếu coi mọi giá trị 0 là lỗi, đội trực sẽ nhận cảnh báo giả khi dịch vụ thực sự không có lưu lượng. Nếu truy vấn lỗi bị hiểu như không có vi phạm, một sự cố ở chính hệ thống giám sát có thể bị che khuất.

## 1. Ba trạng thái có ý nghĩa khác nhau

| Trạng thái | Điều hệ thống thực sự biết | Ví dụ |
|---|---|---|
| Giá trị bằng không | Có mẫu dữ liệu hợp lệ tại thời điểm hoặc cửa sổ đánh giá, và giá trị đo được là 0 | Bộ đếm số lỗi vẫn bằng 0; độ dài hàng đợi được đo là 0 |
| Chuỗi thời gian vắng mặt | Không có chuỗi phù hợp hoặc không có mẫu hợp lệ để đánh giá tại thời điểm đó | Exporter chưa tạo metric; target không được scrape; nhãn truy vấn không khớp |
| Lỗi truy vấn | Hệ thống không thể thực thi hoặc hoàn tất truy vấn | Cú pháp sai, timeout, backend dữ liệu không sẵn sàng hoặc lỗi quyền truy cập |

Một trường hợp cần nhận diện riêng là **truy vấn thành công nhưng trả về tập kết quả rỗng**. Đây không phải lỗi thực thi. Truy vấn đã chạy, nhưng không tìm thấy chuỗi nào khớp điều kiện. Tập kết quả rỗng có thể xuất hiện vì chuỗi thời gian không tồn tại, nhãn không khớp, cửa sổ thời gian không chứa mẫu hoặc nguồn dữ liệu chưa có dữ liệu. Vì vậy, cần phân biệt:

- **Zero:** có một mẫu và giá trị của mẫu bằng 0.
- **Empty result / No data:** truy vấn chạy thành công nhưng không trả về chuỗi nào.
- **Query error:** truy vấn không chạy thành công hoặc không trả được kết quả đáng tin cậy.

Giao diện có thể biểu diễn empty result và query error bằng cùng một thông báo chung như “No data”. Khi thiết kế cảnh báo, phải kiểm tra trạng thái thực tế mà nền tảng cung cấp thay vì suy luận chỉ từ hình ảnh biểu đồ.

## 2. Giá trị 0: một phép đo hợp lệ

Giá trị 0 có ý nghĩa khi nguồn dữ liệu đã đo được đại lượng và kết quả thực sự bằng 0. Ví dụ:

- Bộ đếm số yêu cầu thất bại là 0 trong một khoảng thời gian có dữ liệu.
- Hàng đợi được thu thập thành công và hiện không có phần tử nào.
- Số phiên đăng nhập đang hoạt động là 0 tại một thời điểm.
- Một cảm biến đo nhiệt độ hoặc mức sử dụng tài nguyên cho kết quả 0 theo định nghĩa của nó.

Không nên mặc định rằng mọi metric có giá trị 0 đều là khỏe mạnh. Hàng đợi bằng 0 thường là tín hiệu tốt, nhưng số yêu cầu thành công bằng 0 trong khi dịch vụ được kỳ vọng có lưu lượng có thể là dấu hiệu lỗi hoặc mất kết nối. Giá trị phải được diễn giải theo ý nghĩa của metric, điều kiện hoạt động và khoảng thời gian đo.

### Phân biệt bộ đếm bằng 0 với tốc độ bằng 0

Counter là metric tích lũy, thường chỉ tăng và có thể được khởi tạo lại khi tiến trình khởi động lại. Một counter lỗi đang bằng 0 có thể cho biết chưa ghi nhận lỗi kể từ lúc khởi tạo. Tuy nhiên, nếu không có mẫu mới thì ta không biết counter hiện tại còn bằng 0 hay không.

Với Prometheus, hàm rate cần đủ mẫu trong cửa sổ để tính tốc độ. Nếu counter được scrape liên tục và không tăng, rate có thể bằng 0. Nếu chuỗi chưa từng xuất hiện hoặc chỉ có một mẫu trong cửa sổ, truy vấn rate có thể trả về tập rỗng vì không đủ dữ liệu để tính. Kết quả rỗng trong trường hợp này không đồng nghĩa tốc độ bằng 0.

Ví dụ:

~~~promql
rate(http_requests_total{status="500"}[5m])
~~~

Nếu chuỗi counter tồn tại với đủ mẫu và không tăng trong 5 phút, kết quả có thể là 0. Nếu chuỗi không tồn tại hoặc không có đủ mẫu, biểu thức có thể không trả về chuỗi nào. Cần xem xét cách exporter tạo metric và cách hệ thống thu thập dữ liệu trước khi kết luận.

## 3. Chuỗi thời gian vắng mặt: không có mẫu để kết luận

Một chuỗi thời gian thường được xác định bởi tên metric cùng tập nhãn. Ví dụ, hai chuỗi có cùng tên metric nhưng nhãn service hoặc region khác nhau là hai chuỗi khác nhau. Khi không có chuỗi phù hợp, truy vấn không có giá trị để đánh giá.

Các nguyên nhân phổ biến:

- **Chưa có sự kiện đầu tiên:** một số exporter chỉ tạo chuỗi counter sau lần đầu tiên sự kiện xảy ra. Ví dụ, chuỗi lỗi HTTP 500 chưa xuất hiện vì chưa có phản hồi 500 nào kể từ khi tiến trình khởi động.
- **Target không được phát hiện:** service discovery không tìm thấy instance, cấu hình scrape bị thay đổi hoặc target bị loại khỏi danh sách.
- **Scrape thất bại:** endpoint metric không truy cập được, timeout hoặc trả nội dung không hợp lệ.
- **Metric bị đổi tên hoặc đổi nhãn:** phiên bản ứng dụng mới thay đổi schema, khiến truy vấn cũ không còn khớp.
- **Không đủ mẫu trong cửa sổ:** dữ liệu có thể quá thưa hoặc chỉ có một mẫu nên hàm tính toán không tạo kết quả.
- **Khoảng thời gian truy vấn không phù hợp:** dữ liệu nằm ngoài time range, bị trễ hoặc chưa được ingest.
- **Chuỗi đã trở nên stale:** hệ thống lưu trữ đánh dấu chuỗi không còn được cập nhật và không trả nó như một mẫu hiện hành.

Vắng mặt là trạng thái thiếu bằng chứng. Nó không tự chứng minh dịch vụ đang lỗi, cũng không chứng minh dịch vụ đang khỏe. Cần tìm nguyên nhân ở nguồn phát metric, đường thu thập, nhãn, thời gian và truy vấn.

### Mất một chuỗi và mất toàn bộ target

Cần phân biệt metric của ứng dụng vắng mặt với target không còn được scrape. Trong Prometheus, metric tổng hợp trạng thái scrape thường là up. Nếu target đã được phát hiện nhưng scrape thất bại, up có giá trị 0. Nếu target biến mất khỏi service discovery, chuỗi up của target cũng có thể biến mất. Do đó, cảnh báo up bằng 0 không phát hiện được mọi trường hợp target không còn tồn tại.

Ví dụ:

~~~promql
up{job="checkout"} == 0
~~~

Biểu thức trên tìm target checkout đã được biết nhưng scrape hiện thất bại. Để phát hiện trường hợp không còn chuỗi target nào, có thể dùng biểu thức absent:

~~~promql
absent(up{job="checkout"})
~~~

Trong Prometheus, absent trả về một chuỗi giá trị 1 khi biểu thức đầu vào không có chuỗi nào; nếu có ít nhất một chuỗi thì không trả kết quả. Cần cân nhắc phạm vi nhãn và cách phân nhóm target: một job có nhiều instance, vì vậy absent trên cả job chỉ phát hiện trường hợp không còn chuỗi phù hợp nào, không phát hiện một instance cụ thể bị mất khi các instance khác vẫn tồn tại.

## 4. Lỗi truy vấn: không thể tin vào kết quả đánh giá

Lỗi truy vấn xảy ra khi hệ thống không thể thực hiện hoặc hoàn tất phép đọc dữ liệu. Một số nguyên nhân:

- Cú pháp hoặc tên hàm không hợp lệ.
- Metric hoặc label selector được viết sai.
- Truy vấn quá nặng và vượt giới hạn thời gian.
- Backend lưu trữ hoặc dịch vụ truy vấn không sẵn sàng.
- Hết bộ nhớ, giới hạn tài nguyên hoặc giới hạn số chuỗi.
- Token, quyền truy cập hoặc kết nối tới nguồn dữ liệu bị lỗi.
- Lỗi tương thích sau khi thay đổi phiên bản hoặc plugin.

Khi truy vấn lỗi, không có cơ sở để kết luận điều kiện cảnh báo đúng hay sai. Nếu hệ thống biến lỗi truy vấn thành giá trị 0 hoặc trạng thái OK, nó có thể che giấu sự cố của chính đường quan sát.

Với cảnh báo cần bảo vệ dịch vụ quan trọng, hãy coi lỗi truy vấn là một trạng thái riêng cần theo dõi. Tùy nền tảng, trạng thái này có thể được gọi là Error, Execution error hoặc Evaluation error. Cần có cảnh báo sức khỏe cho pipeline giám sát, backend dữ liệu và bộ đánh giá quy tắc để đội trực biết khi nào hệ thống không thể đưa ra kết luận.

## 5. Đường đi của dữ liệu và nơi có thể phát sinh khoảng trống

Một phép đo chỉ có thể hỗ trợ cảnh báo khi đi qua toàn bộ đường dữ liệu. Sự khác nhau giữa zero, no data và query error rõ hơn khi xem xét từng bước:

~~~mermaid
flowchart LR
    A["Ứng dụng / Exporter"] --> B["Endpoint metric"]
    B --> C["Scrape / Agent"]
    C --> D["Ingestion / Remote write"]
    D --> E["Kho chuỗi thời gian"]
    E --> F["Truy vấn"]
    F --> G["Đánh giá điều kiện"]
    G --> H["Cảnh báo và thông báo"]
~~~

Ở mỗi chặng có một dạng vấn đề riêng:

| Chặng | Vấn đề có thể xảy ra | Dấu hiệu cần kiểm tra |
|---|---|---|
| Ứng dụng / exporter | Không khởi tạo metric, đổi tên hoặc đổi nhãn | Metric có xuất hiện tại endpoint không? |
| Endpoint / scrape | Target mất kết nối, timeout, lỗi định dạng | Target có được phát hiện và scrape thành công không? |
| Ingestion | Remote write lỗi, hàng đợi đầy, dữ liệu trễ | Mẫu có được nhận và ghi vào kho không? |
| Kho dữ liệu | Mất dữ liệu, retention, lỗi phân vùng | Có mẫu trong time range cần đánh giá không? |
| Truy vấn | Selector sai, không đủ mẫu, timeout | Truy vấn trả zero, empty result hay error? |
| Đánh giá cảnh báo | Quy tắc sai, trạng thái No data/Error cấu hình không phù hợp | Rule evaluation có thành công không? |
| Thông báo | Routing hoặc kênh nhận lỗi | Cảnh báo đã tới đúng đích chưa? |

Một biểu đồ rỗng có thể bắt nguồn từ bất kỳ chặng nào. Vì vậy, việc kiểm tra nên đi từ nguồn phát tới kết quả truy vấn và trạng thái đánh giá, thay vì chỉ sửa ngưỡng cảnh báo.

## 6. Cách xử lý No data trong quy tắc cảnh báo

Khi truy vấn trả về tập rỗng, nền tảng cảnh báo có thể áp dụng một trong nhiều chính sách: xem là No data, xem là OK, giữ trạng thái trước đó, hoặc chuyển sang trạng thái riêng. Tên và hành vi khác nhau giữa các nền tảng. Không có lựa chọn mặc định nào phù hợp cho mọi metric.

Hãy quyết định theo ý nghĩa dữ liệu:

- Nếu metric bắt buộc phải xuất hiện liên tục, vắng mặt có thể là một lỗi cần cảnh báo.
- Nếu metric chỉ xuất hiện khi có sự kiện, vắng mặt có thể là bình thường; cần dùng metric tổng hoặc heartbeat để xác minh pipeline vẫn hoạt động.
- Nếu metric phụ thuộc vào lưu lượng, cần phân biệt “không có lưu lượng” với “có lưu lượng nhưng không có lỗi”.
- Nếu truy vấn cần nhiều mẫu để tính rate hoặc percentile, không đủ mẫu là thiếu bằng chứng; có thể cần một quy tắc kiểm tra độ đầy đủ dữ liệu riêng.
- Nếu backend lỗi, hãy phát hiện lỗi đánh giá bằng một cảnh báo độc lập hoặc cơ chế giám sát nền tảng.

### Không tự động thay dữ liệu thiếu bằng 0

Trong PromQL, biểu thức như sau thường được dùng để tạo giá trị 0 khi toàn bộ truy vấn không có chuỗi:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m])) or vector(0)
~~~

Điều này có thể hữu ích khi “không có chuỗi” được định nghĩa rõ là “không có yêu cầu nào” và có bằng chứng độc lập rằng pipeline vẫn hoạt động. Tuy nhiên, biểu thức cũng có thể biến lỗi scrape, đổi nhãn hoặc mất dữ liệu thành số 0. Hơn nữa, vector(0) tạo một chuỗi không nhãn; nó không tự tạo giá trị 0 cho mọi tổ hợp nhãn đang vắng mặt. Không nên dùng mẫu này như một cách chữa chung cho mọi truy vấn rỗng.

Trước khi dùng giá trị mặc định, hãy trả lời:

1. Theo định nghĩa nghiệp vụ, khi nào việc không có mẫu thực sự có nghĩa là 0?
2. Có metric độc lập nào xác nhận target và pipeline vẫn hoạt động không?
3. Nếu chuỗi biến mất do lỗi thu thập, quy tắc nào sẽ phát hiện?
4. Việc thêm 0 có làm mất nhãn service, region hoặc instance cần cho routing không?
5. Khi dữ liệu quay lại, trạng thái cảnh báo có phục hồi đúng cách không?

Nếu không trả lời được các câu hỏi này, nên giữ trạng thái thiếu dữ liệu riêng và điều tra nguyên nhân.

## 7. Thiết kế các kiểm tra chất lượng dữ liệu cho alerting

Chất lượng dữ liệu không chỉ là kiểm tra giá trị có hợp lệ hay không. Một hệ thống cảnh báo cần bảo đảm dữ liệu có mặt đúng lúc, đúng nhãn, đúng đơn vị và đủ mẫu để đưa ra kết luận.

### Kiểm tra tính hiện diện

Xác định những metric hoặc target bắt buộc phải tồn tại. Có thể duy trì danh sách dịch vụ và job kỳ vọng, rồi đối chiếu với dữ liệu thực tế. Với Prometheus, absent và absent_over_time có thể giúp phát hiện chuỗi không xuất hiện trong một thời gian.

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

Biểu thức này trả về một chuỗi nếu không có mẫu nào của biểu thức up phù hợp trong 10 phút. Nó hữu ích cho kiểm tra vắng mặt toàn bộ tập chuỗi đã chọn; không tự động phát hiện từng instance bị mất nếu những instance khác vẫn còn.

### Kiểm tra độ mới của dữ liệu

Một chuỗi có thể vẫn tồn tại trong kho nhưng đã cũ. Cần theo dõi thời điểm mẫu cuối cùng, độ trễ ingest và khoảng cách giữa hai lần scrape. Một cảnh báo freshness nên so sánh độ trễ với chu kỳ thu thập dự kiến và giới hạn chịu đựng của dịch vụ.

Độ mới không giống giá trị. Một mẫu có giá trị 0 nhưng được ghi từ rất lâu trước có thể không phản ánh tình trạng hiện tại. Nếu dữ liệu không được cập nhật, không được tiếp tục coi số 0 cũ là bằng chứng dịch vụ đang khỏe.

### Kiểm tra nhãn và phạm vi

Truy vấn có thể trả rỗng dù metric vẫn tồn tại nếu nhãn đổi hoặc selector quá chặt. Theo dõi các nhãn quan trọng như service, environment, region, job và instance. Khi triển khai phiên bản mới, hãy kiểm tra schema metric và cảnh báo nếu số chuỗi theo service hoặc region thay đổi bất thường.

### Kiểm tra tính hợp lệ và đơn vị

Giá trị cần nằm trong miền hợp lệ theo định nghĩa. Tỷ lệ thường nằm trong khoảng 0 đến 1 hoặc 0 đến 100 phần trăm, độ trễ phải có đơn vị nhất quán, counter không nên giảm trừ trường hợp reset. Giá trị ngoài miền có thể là lỗi instrument hoặc chuyển đổi đơn vị.

### Kiểm tra độ đầy đủ và khả năng truy vấn

Đảm bảo số lượng mẫu đủ cho phép tính, cửa sổ thời gian phù hợp và truy vấn hoàn tất trong giới hạn. Theo dõi lỗi thực thi, timeout và độ trễ đánh giá quy tắc như những tín hiệu sức khỏe riêng.

## 8. Quy trình điều tra khi biểu đồ trống hoặc cảnh báo chuyển sang No data

Khi một cảnh báo không có dữ liệu, hãy kiểm tra theo thứ tự để tìm đúng chặng gây lỗi:

1. **Xác nhận trạng thái truy vấn.** Truy vấn thành công nhưng rỗng, trả về số 0 hay bị lỗi? Xem thông báo lỗi và thời gian thực thi.
2. **Chạy truy vấn rộng hơn.** Bỏ bớt bộ lọc nhãn, mở rộng time range và kiểm tra tên metric. Nếu truy vấn rộng có dữ liệu nhưng truy vấn ban đầu rỗng, xem lại selector và nhãn.
3. **Kiểm tra endpoint và target.** Metric có xuất hiện ở endpoint không? Target còn được phát hiện không? Trạng thái scrape có thành công không?
4. **Kiểm tra thời gian và độ mới.** Mẫu cuối cùng xuất hiện khi nào? Có khoảng trễ scrape, ingest hoặc lệch đồng hồ không?
5. **Kiểm tra schema và số chuỗi.** Phiên bản mới có đổi tên metric, label hoặc cardinality không?
6. **Kiểm tra truy vấn và cửa sổ tính toán.** Có đủ mẫu cho rate, increase hoặc phép tổng hợp không? Bộ lọc có loại bỏ toàn bộ chuỗi không?
7. **Kiểm tra đánh giá và định tuyến.** Rule có chạy thành công không? No data và Error được cấu hình ra sao? Có cảnh báo sức khỏe pipeline riêng không?
8. **Khôi phục và xác minh.** Sau khi sửa, xác nhận dữ liệu mới tới kho, truy vấn trả kết quả đúng và cảnh báo chuyển trạng thái theo mong đợi.

Không nên xóa cảnh báo hoặc tắt rule trước khi ghi nhận bằng chứng. Hãy lưu truy vấn, thời điểm cuối có dữ liệu, trạng thái target, lỗi trả về và thay đổi gần nhất để hỗ trợ điều tra.

## 9. Ví dụ: phân biệt không có lỗi với mất metric lỗi

Giả sử dịch vụ checkout phát ra hai metric: tổng số yêu cầu và tổng số yêu cầu HTTP 5xx. Đội vận hành muốn cảnh báo khi tỷ lệ 5xx vượt 2%.

**Trường hợp A: dữ liệu hợp lệ, không có lỗi.** Tổng yêu cầu tăng đều; chuỗi counter 5xx tồn tại và không tăng. Tốc độ lỗi là 0. Đây là bằng chứng có đo đạc và chưa ghi nhận lỗi trong cửa sổ.

**Trường hợp B: metric 5xx chưa từng xuất hiện.** Exporter chỉ tạo chuỗi khi có lỗi đầu tiên. Truy vấn 5xx có thể rỗng dù checkout đang phục vụ bình thường. Cần xác minh tổng yêu cầu, trạng thái scrape và thiết kế metric; có thể khởi tạo trước chuỗi counter bằng 0 nếu instrumentation hỗ trợ và định nghĩa đó chính xác.

**Trường hợp C: mất toàn bộ scrape.** Metric tổng yêu cầu và 5xx đều không cập nhật; target có thể có up bằng 0 hoặc chuỗi up cũng biến mất nếu target không còn được phát hiện. Đây là vấn đề về dữ liệu hoặc hạ tầng giám sát. Không được suy ra tỷ lệ lỗi bằng 0.

**Trường hợp D: truy vấn lỗi.** Backend timeout khi tính rate. Không có kết quả để kết luận tỷ lệ lỗi. Cần phát hiện lỗi đánh giá hoặc lỗi backend, đồng thời bảo đảm quy tắc không chuyển sang OK chỉ vì truy vấn thất bại.

| Trường hợp | Tỷ lệ 5xx có thể kết luận? | Hành động phù hợp |
|---|---|---|
| A. Counter 5xx có mẫu và không tăng | Có thể kết luận tốc độ lỗi bằng 0 trong cửa sổ hợp lệ | Theo dõi bình thường |
| B. Chuỗi 5xx vắng mặt, tổng yêu cầu vẫn có dữ liệu | Chưa thể kết luận nếu chưa xác minh semantics của metric | Kiểm tra instrumentation và quy tắc No data |
| C. Mất scrape hoặc target | Không | Cảnh báo chất lượng dữ liệu / scrape |
| D. Truy vấn timeout | Không | Theo dõi lỗi truy vấn và sức khỏe backend |

Ví dụ này cho thấy một cảnh báo tỷ lệ lỗi cần có điều kiện về chất lượng dữ liệu. Tỷ lệ bằng 0 chỉ có ý nghĩa khi tử số, mẫu số và cửa sổ thời gian đều được đo hợp lệ.

## 10. Nguyên tắc thiết kế cảnh báo an toàn với dữ liệu thiếu

- **Định nghĩa semantics của metric.** Ghi rõ metric đo gì, đơn vị, loại metric, nhãn và liệu chuỗi có được tạo trước khi có sự kiện đầu tiên hay không.
- **Tách cảnh báo dịch vụ khỏi cảnh báo pipeline.** Dịch vụ có thể khỏe nhưng hệ thống thu thập metric bị lỗi; cần tín hiệu độc lập để phân biệt.
- **Không coi empty result là zero theo mặc định.** Chỉ điền 0 khi nghiệp vụ xác nhận điều đó và có kiểm tra độ khỏe dữ liệu bổ trợ.
- **Xử lý Error riêng với No data.** Lỗi truy vấn có nghĩa là không thể đánh giá; cần theo dõi và chuyển cấp theo mức độ quan trọng.
- **Kiểm tra độ mới và độ đầy đủ.** Một mẫu cũ hoặc một cửa sổ thiếu mẫu không thể chứng minh trạng thái hiện tại.
- **Bảo toàn nhãn định tuyến.** Khi tổng hợp hoặc thêm giá trị mặc định, bảo đảm thông tin service, team, environment và region vẫn đủ để định tuyến.
- **Kiểm thử cả tình huống bình thường lẫn hỏng hóc.** Mô phỏng zero hợp lệ, chuỗi biến mất, target mất kết nối, truy vấn timeout và dữ liệu quay trở lại.

Với cảnh báo paging, hãy nêu rõ trong runbook cách phân biệt dịch vụ lỗi với mất tín hiệu giám sát. Nếu không có dữ liệu, bước đầu tiên thường là xác minh pipeline quan sát; không nên lập tức kết luận dịch vụ tốt hoặc xấu.

## 11. Bài tập tự kiểm tra

Một dashboard hiển thị ba biểu đồ:

- Biểu đồ A cho thấy hàng đợi bằng 0 và có mẫu mới mỗi 30 giây.
- Biểu đồ B trống; truy vấn chạy thành công nhưng không có chuỗi nào khớp nhãn service="catalog".
- Biểu đồ C hiện thông báo timeout từ backend truy vấn.

**Câu hỏi 1:** Biểu đồ nào chứng minh giá trị bằng 0?

**Đáp án:** A. Có mẫu mới và giá trị đo được là 0.

**Câu hỏi 2:** Có thể coi B là không có hoạt động không?

**Đáp án:** Chưa thể. Truy vấn rỗng chỉ cho biết không có chuỗi khớp selector. Cần kiểm tra metric, nhãn, target, khoảng thời gian và semantics của exporter.

**Câu hỏi 3:** Có thể coi C là No data hoặc OK không?

**Đáp án:** Không nên. Đây là lỗi truy vấn; phép đánh giá chưa có kết quả đáng tin cậy. Cần điều tra backend và theo dõi lỗi đánh giá riêng.

**Câu hỏi 4:** Nếu một metric lỗi chỉ xuất hiện sau lần lỗi đầu tiên, đội nên làm gì?

**Đáp án:** Xác nhận semantics của exporter, kiểm tra metric tổng và trạng thái scrape, rồi quyết định khởi tạo chuỗi bằng 0 hoặc xây dựng quy tắc kiểm tra sự hiện diện riêng. Không tự động biến mọi chuỗi vắng mặt thành 0.

## Ghi nhớ

Giá trị 0 là một phép đo; chuỗi thời gian vắng mặt là thiếu mẫu hoặc thiếu chuỗi; truy vấn thành công nhưng rỗng là No data; lỗi truy vấn là không thể đánh giá. Cảnh báo vận hành chỉ đáng tin khi phân biệt được các trạng thái này, kiểm tra độ mới và độ đầy đủ dữ liệu, đồng thời có cơ chế phát hiện lỗi của chính pipeline giám sát.
