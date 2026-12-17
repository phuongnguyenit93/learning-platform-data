# Mô hình hóa DAG, task và phụ thuộc giữa các dataset

Một workflow dữ liệu không chỉ là danh sách câu lệnh được chạy vào ban đêm. Nó là bản mô tả công việc nào cần thực hiện, công việc nào có thể chạy đồng thời, đầu vào nào phải sẵn sàng và điều kiện nào cho phép công bố kết quả.

Ví dụ, báo cáo doanh thu có thể cần đơn hàng của ngày D, ảnh chụp khách hàng dùng cho D và bảng tỷ giá của D. Cho phép phép tổng hợp chạy sau khi “ba tác vụ đã kết thúc” chưa đủ: cả ba đầu vào phải đúng kỳ, đúng phiên bản và đạt các kiểm tra đã cam kết.

Bài học trình bày cách nối **DAG tác vụ** với **phụ thuộc dữ liệu** để điều phối luồng thu thập, biến đổi và xuất bản vào kho dữ liệu hoặc lakehouse. Ví dụ xuyên suốt là tình huống giả định được xây dựng trong bài; các đoạn khai báo chỉ minh họa mô hình, chưa chạy trên bộ điều phối.

## 1. Năm đối tượng cần phân biệt

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Workflow hoặc định nghĩa DAG | Mẫu đồ thị công việc và quan hệ phụ thuộc | daily_sales |
| Task | Đơn vị công việc có thể theo dõi, chạy lại và đánh giá kết quả | check_orders |
| Lần chạy workflow | Một lần hiện thực hóa định nghĩa với tham số cụ thể | daily_sales cho phân vùng D |
| Lần thực thi task | Task gắn với một lần chạy, phân vùng và lần thử | check_orders cho D, thử lần 2 |
| Dataset | Tập dữ liệu có danh tính, giao diện và vòng đời | raw.orders, analytics.sales_daily |

Dataset không nhất thiết là một file. Nó có thể là bảng, tập file, ảnh chụp hoặc một tập con được xác định bằng phân vùng. Cần thêm danh tính phiên bản khi dữ liệu có thể thay đổi sau khi task đã đọc nó.

Task định nghĩa “làm việc gì”, còn lần thực thi mang trạng thái “đang chờ, đang chạy, thành công hay lỗi”. Trong Airflow, một DAG run hiện thực hóa DAG và task instance hiện thực hóa task trong ngữ cảnh lần chạy; quan hệ này giúp phân biệt lỗi của một lần chạy với cấu trúc workflow. [Khái niệm task trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html).

Một task có thể gọi Spark, chạy truy vấn SQL, gọi dbt hoặc kiểm tra chất lượng dữ liệu. Bộ điều phối theo dõi và khởi động đơn vị công việc đó; nó không tự thay thế bộ máy thực thi phép biến đổi bên trong.

## 2. DAG mô tả quan hệ trước–sau, không phải một hàng lệnh duy nhất

DAG là đồ thị có hướng không có chu trình. Trong DAG task:

- Mỗi nút là một task.
- Cạnh A → B nghĩa là B có một điều kiện phụ thuộc vào A.
- Không có cạnh bắt buộc giữa hai task độc lập; chúng có thể chạy đồng thời nếu đủ tài nguyên.
- Không được có đường đi từ một task quay lại chính nó trong cùng đồ thị thực thi.

Trong Airflow, DAG gom các task và quan hệ cần thiết để quyết định trình tự thực thi, retry và các giới hạn chạy. Cú pháp A >> B là một cách khai báo cạnh phụ thuộc. [Mô hình DAG của Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dags.html).

Cạnh không đồng nghĩa với “truyền toàn bộ dữ liệu qua bộ điều phối”. A có thể ghi dữ liệu vào kho chung và trả một tham chiếu nhỏ; B dùng tham chiếu đó để đọc dữ liệu. Nếu A chỉ ghi một đường dẫn cục bộ trên máy worker của mình, B chưa chắc truy cập được nó khi chạy trên máy khác.

### Hai kiểu đồ thị có vai trò khác nhau

| Góc nhìn | Nút và cạnh | Câu hỏi chính |
|---|---|---|
| Đồ thị điều phối task | Task → task | Công việc nào được phép bắt đầu sau công việc nào? |
| Đồ thị dataset | Dataset nguồn → dataset dẫn xuất | Kết quả nào phụ thuộc vào dữ liệu nào? |
| Đồ thị lineage có cả hai loại nút | Dataset → task/job → dataset | Lần xử lý nào đã đọc và tạo những dữ liệu nào? |

Ví dụ task check_orders không nhất thiết tạo một bản sao bảng orders. Nó có thể tạo báo cáo kiểm tra hoặc chứng nhận đạt yêu cầu cho **một phiên bản cụ thể** của orders. Cạnh từ check_orders tới build_sales là điều kiện chất lượng, dù dữ liệu đơn hàng không đi xuyên qua task kiểm tra dưới dạng tệp mới.

Đồ thị lineage và DAG task có thể khác nhau. Một task dọn tệp tạm có phụ thuộc điều khiển nhưng không phải nguồn dữ liệu nghiệp vụ của báo cáo. Ngược lại, một bảng tham chiếu bị đọc ngầm trong SQL có thể chưa hiện trên DAG task, dù nó là phụ thuộc dữ liệu thật cần khai báo.

## 3. Ví dụ: xây báo cáo doanh thu cho ngày D

Quy ước của tình huống giả định:

- Phân vùng D là khoảng [D 00:00 UTC, ngày kế tiếp 00:00 UTC).
- raw.orders[D] chứa đơn hàng có thời điểm nghiệp vụ trong khoảng đó; nguồn phải cung cấp dấu hoàn tất lần trích xuất đã chọn.
- dim.customers[D] là ảnh chụp khách hàng đã được nghiệp vụ chọn cho báo cáo D.
- ref.fx_rates[D] là bộ tỷ giá của D theo chính sách báo cáo đã thống nhất.
- analytics.sales_daily[D] tổng hợp doanh thu theo phân khúc khách hàng, quy đổi về một đồng tiền báo cáo chung.
- Báo cáo chỉ được công bố sau khi cả ba đầu vào và kết quả tổng hợp đạt kiểm tra.
- Task công bố thay phiên bản hiện hành của phân vùng D; chạy lại không được cộng thêm cùng một tập đơn hàng.

Quy ước ảnh chụp khách hàng ở đây là lựa chọn phục vụ ví dụ. Nếu bài toán thật cần thuộc tính khách hàng đúng tại thời điểm từng đơn hàng, phải dùng điều kiện hiệu lực lịch sử thích hợp; chỉ chọn snapshot theo ngày chưa tự giải quyết yêu cầu đó.

Trước khi vẽ task, hãy liệt kê dữ liệu và người chịu trách nhiệm:

| Dataset logic | Phạm vi đầu vào cần cho D | Chủ thể tạo trong ví dụ | Điều kiện quan trọng |
|---|---|---|---|
| raw.orders | Phân vùng D, phiên bản nguồn đã chọn | extract_orders | Đúng khoảng thời gian; tập trích xuất hoàn tất |
| dim.customers | Snapshot áp dụng cho D | snapshot_customers | Khóa khách hàng duy nhất; chính sách gán phân khúc rõ |
| ref.fx_rates | Bộ tỷ giá áp dụng cho D | load_rates | Đủ mọi đồng tiền dùng trong đơn hàng |
| candidate.sales_daily | D, gắn với lần xây cụ thể | build_sales | Đầu ra chưa công bố; ghi rõ các phiên bản đầu vào |
| analytics.sales_daily | Phiên bản được công bố của D | publish_sales | Đã kiểm tra và xuất bản nhất quán |

Các tên trên là danh tính logic trong bài, không giả định một nhà cung cấp lưu trữ cụ thể.

## 4. Từ dataset tới các task cần có

Tách mỗi nhánh thu thập và kiểm tra đầu vào:

~~~mermaid
flowchart LR
    O["extract_orders"] --> OQ["check_orders"]
    C["snapshot_customers"] --> CQ["check_customers"]
    F["load_rates"] --> FQ["check_rates"]

    OQ --> B["build_sales"]
    CQ --> B
    FQ --> B

    B --> Q["check_sales"]
    Q --> P["publish_sales"]
~~~

Ba nhánh đầu độc lập trong tình huống này. build_sales chỉ được phép chạy khi cả ba nhánh kiểm tra đã đạt. check_sales kiểm tra bản ứng viên; publish_sales mới làm phiên bản đó trở thành dữ liệu được bên tiêu thụ sử dụng.

| Task | Đầu vào chính | Đầu ra hoặc bằng chứng | Điều kiện thành công |
|---|---|---|---|
| extract_orders | Khoảng D, snapshot/offset nguồn được chọn | Tham chiếu raw.orders[D,vO] | Ghi hoàn tất, có metadata tập trích xuất |
| check_orders | Tham chiếu đơn hàng vO | Báo cáo kiểm tra gắn vO | Qua quy tắc bắt buộc |
| snapshot_customers | Snapshot nguồn đã chọn cho D | dim.customers[D,vC] | Ghi hoàn tất, định danh phiên bản |
| check_customers | vC | Báo cáo kiểm tra gắn vC | Khóa và thuộc tính bắt buộc đạt |
| load_rates | Bộ tỷ giá nguồn cho D | ref.fx_rates[D,vF] | Tập tỷ giá hoàn tất |
| check_rates | vF | Báo cáo kiểm tra gắn vF | Khóa tỷ giá hợp lệ, không trùng |
| build_sales | Ba tham chiếu đã được kiểm tra | candidate.sales_daily[D,vS] | Xây xong đúng các phiên bản đã chọn |
| check_sales | vS và tham chiếu đối soát | Báo cáo kiểm tra gắn vS | Tính toàn vẹn và đối soát đạt |
| publish_sales | vS, báo cáo kiểm tra đạt | Manifest phiên bản đã công bố | Chuyển phiên bản thành công và có thể xác nhận lại |

Kiểm tra “đủ tỷ giá cho mọi đồng tiền trong đơn hàng” cần biết cả orders lẫn rates. Vì vậy, hoặc build_sales thực hiện kiểm tra kết hợp trước khi tính, hoặc thêm task kiểm tra kết hợp phụ thuộc cả hai nhánh. Không tuyên bố check_rates độc lập đã kiểm tra một tập đồng tiền mà nó chưa được cung cấp.

## 5. Phụ thuộc đúng phải chỉ đến dữ liệu nào?

Một cạnh check_orders → build_sales mới chỉ cho thấy thứ tự. Để chạy lại có thể giải thích được, cần thêm hợp đồng: build_sales đọc **chính phiên bản đã được check_orders kiểm tra**.

Có thể mô tả đầu vào bằng một tham chiếu:

~~~yaml
# Ví dụ thiết kế metadata, không phải schema cấu hình chuẩn của công cụ.
dataset: raw.orders
partition: D
version: vO
location: shared_storage_reference
data_interval:
  start: D_00_00_UTC
  end_exclusive: next_day_00_00_UTC
schema_version: orders_v3
source_snapshot: source_snapshot_reference
quality_report: quality_report_for_vO
completion: complete
~~~

Các trường D, vO và shared_storage_reference là ký hiệu. Khi triển khai, phải thay bằng giá trị cụ thể, có thể kiểm tra và truy cập được. Không chỉ ghi nhãn “complete” mà thiếu bằng chứng khâu sản xuất đã ghi hoàn tất.

Một manifest nhỏ có thể giữ vị trí dữ liệu, version, số dòng, thời điểm trích xuất, kiểm tra đã áp dụng và danh tính code. Đường dẫn hoặc ID manifest có thể được chuyển qua bộ điều phối; dữ liệu lớn vẫn ở kho chung.

Airflow khuyến nghị task đọc/ghi theo phân vùng cụ thể, tránh lấy “latest” khi retry; trao đổi tham chiếu nhỏ và lưu dữ liệu lớn ở kho dùng chung giúp task chạy trên các worker khác nhau. [Thực hành thiết kế task trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html).

### Điều kiện sẵn sàng không chỉ là có file

Có thể mô tả điều kiện đầu vào trong ví dụ:

~~~text
READY(dataset, D, version) =
    đúng danh tính dataset
    AND đúng phạm vi/phân vùng D
    AND phiên bản đã ghi hoàn tất
    AND schema nằm trong hợp đồng được chấp nhận
    AND chất lượng bắt buộc đã đạt cho chính phiên bản đó
    AND chính sách đầy đủ và độ mới được đáp ứng
~~~

Các thành phần cần được định nghĩa theo nghiệp vụ. “Mới” và “đầy đủ” không đồng nghĩa:

- Một file vừa được ghi có thể chỉ chứa nửa số đơn hàng cần có.
- Một phân vùng lịch sử đã hoàn tất có thể cũ về thời điểm xuất bản nhưng hoàn toàn đúng cho backfill.
- Một ngày không có đơn hàng vẫn có thể là đầu vào hợp lệ nếu nguồn xác nhận tập rỗng hoàn tất; số dòng bằng 0 không tự chứng minh thiếu dữ liệu.
- Một bảng tồn tại từ hôm trước không chứng minh phân vùng D hôm nay đã sẵn sàng.

Khi kiểm tra cho vO đã đạt, rồi một task khác ghi đè vị trí đó bằng vO mới, bằng chứng cũ mất giá trị. Có thể tránh bằng dữ liệu bất biến theo phiên bản, snapshot của hệ quản trị hoặc cơ chế khóa/commit đảm bảo phiên bản đọc đúng. Chọn cách nào cần phù hợp với kho đích.

### Chất lượng cũng là một sản phẩm có phiên bản

Nếu vO chưa đổi, retry check_orders có thể tạo thêm lần chạy kiểm tra, nhưng kết quả phải chỉ rõ nó áp dụng cho vO và bộ quy tắc nào. Không lưu duy nhất cờ “orders_ok=true” rồi dùng cờ đó cho mọi phân vùng.

Một hợp đồng tối thiểu cho kiểm tra có thể gồm:

~~~text
(dataset, partition, dataset_version, check_suite_version, status, report_reference)
~~~

Task build_sales nhận ba tham chiếu đã được xác minh; nó ghi chúng vào manifest đầu ra. Khi cần giải thích báo cáo, có thể lần ngược từ vS tới vO, vC và vF thay vì suy đoán từ thời điểm các task chạy.

## 6. Phân vùng, lịch chạy và phụ thuộc theo thời gian

Phân vùng dữ liệu là phần được xử lý; thời điểm thực thi là lúc máy thực sự làm việc. Một lần chạy cho D có thể bắt đầu trễ hoặc chạy lại sau nhiều ngày mà vẫn phải đọc D.

Trong Airflow, data interval chỉ khoảng dữ liệu của một lần chạy; logical date gắn với khoảng đó, không phải giờ máy bắt đầu chạy task. Lần chạy theo lịch ngày thường được lập sau khi khoảng dữ liệu kết thúc. [Data interval và DAG run trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#data-interval).

Vì vậy, không dùng “ngày hiện tại của máy” để ngầm chọn phân vùng cho mọi task. Đầu vào nên mang khoảng dữ liệu hoặc khóa phân vùng đã được xác định bởi lần chạy.

### Cạnh giữa dataset cần có quy tắc ánh xạ phân vùng

| Đầu ra | Đầu vào cần dùng | Quy tắc ánh xạ minh họa |
|---|---|---|
| sales_daily[D] | orders[D] | Cùng ngày nghiệp vụ |
| sales_daily[D] | customers[D] | Snapshot được chọn cho báo cáo D |
| sales_daily[D] | fx_rates[D] | Bộ tỷ giá áp dụng cho D |
| sales_weekly[W] | sales_daily[d] | Mọi ngày thuộc tuần W đã định nghĩa |
| balance[D] | balance[D−1] và movements[D] | Ngày trước cộng biến động ngày hiện tại |

Đây là các ví dụ khác nhau về ánh xạ, không phải mọi cạnh đều mang nghĩa cùng một ngày. Đối với tuần, phải định nghĩa lịch tuần và múi giờ; đối với cuối tuần/ngày nghỉ, phải xác định chính sách tỷ giá thay vì tự lấy bản mới nhất.

### Phụ thuộc ngày trước không tạo chu trình nếu được hiện thực hóa đúng

Mẫu lặp có thể viết:

~~~text
balance[D−1] -> build_balance[D] -> balance[D]
balance[D]   -> build_balance[D+1] -> balance[D+1]
~~~

Khi mỗi nút có ngày và phiên bản cụ thể, cạnh tiến về phía trước theo thời gian. Nó không phải chu trình tự phụ thuộc của cùng một lần tính.

Nếu bỏ nhãn D và D−1, đồ thị có thể trông như balance → build_balance → balance. Cần phân biệt mẫu định nghĩa với đồ thị các phiên bản cụ thể. Bài toán lặp cần hội tụ hoặc có vòng phản hồi thật phải được mô hình hóa thành các bước/phiên bản hữu hạn và điểm dừng rõ ràng; không thêm cạnh quay ngược vào DAG task rồi mong scheduler tự giải.

## 7. Lịch là tín hiệu bắt đầu, dữ liệu mới là điều kiện thực hiện

Có ba cách thường gặp để khởi động công việc:

| Cách khởi động | Tín hiệu | Điều vẫn cần kiểm tra |
|---|---|---|
| Theo lịch | Đã tới một thời điểm hoặc kết thúc khoảng lịch | Đầu vào đúng D đã sẵn sàng chưa? |
| Theo sự kiện dữ liệu | Có sự kiện dataset được cập nhật | Sự kiện thuộc D và phiên bản nào, đã đầy đủ chưa? |
| Thủ công hoặc API | Có yêu cầu chạy với tham số | Tham số và tập phiên bản đầu vào có hợp lệ không? |

“Bắt đầu DAG” không bắt buộc đồng nghĩa “bắt đầu build_sales”. Một lần chạy theo lịch có thể đợi manifest nguồn, rồi mới khởi động các task cần dữ liệu. Đợi cần có hạn và thông tin chẩn đoán; sleep cố định chỉ làm thời gian trôi đi, không chứng minh điều kiện đã đạt.

Đối với phụ thuộc giữa hai workflow, producer nên công bố dữ liệu sau khi đã hoàn tất hợp đồng; consumer đọc một tham chiếu phiên bản có thể xác minh. Không chỉ dựa vào tên run hoặc task màu xanh của hôm gần nhất.

### Ví dụ đối chiếu với Airflow Dataset

Ở Airflow 2.10.5, Dataset là danh tính logic bằng URI, và task có outlets có thể đánh dấu cập nhật khi task thành công. Consumer có thể được lên lịch từ cập nhật dataset. Danh sách nhiều dataset chờ các dataset đó được cập nhật từ lần chạy trước; cơ chế này không tự bảo đảm mọi cập nhật thuộc cùng phân vùng D. [Data-aware scheduling trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/datasets.html).

Giả sử consumer nhận tín hiệu orders[D] và customers[D−1]. Nếu chỉ biết “cả hai dataset vừa cập nhật”, nó vẫn có thể chọn nhầm cặp. Consumer của bài cần giải mã hoặc tra manifest, xác nhận ánh xạ phân vùng rồi mới chọn phiên bản đọc.

Thông báo dataset là tín hiệu cho bộ điều phối. Nó không tự kiểm tra nội dung nguồn và cũng không thay thế giao thức chất lượng, version hay commit của ứng dụng.

## 8. Khi nào một task thực sự được phép chạy?

Đối với đường xuất bản bắt buộc trong ví dụ, có thể mô tả:

~~~text
ELIGIBLE(task, run) =
    mọi phụ thuộc bắt buộc đã thỏa
    AND đầu vào đã được chọn, đúng phân vùng và phiên bản
    AND không có điều kiện chặn của lần chạy
    AND đã tới thời điểm được phép thực thi

RUNNING còn cần:
    có worker phù hợp
    AND có quyền truy cập đầu vào
    AND có tài nguyên hoặc slot thực thi
~~~

Đủ phụ thuộc không đồng nghĩa bắt đầu ngay. Task có thể đang xếp hàng do thiếu slot hoặc bị giới hạn tải lên nguồn dữ liệu. Ngược lại, một task đã tới giờ lịch nhưng còn thiếu input hợp lệ phải tiếp tục chờ hoặc lỗi rõ ràng theo chính sách.

Mặc định Airflow chờ tất cả task upstream thành công, nhưng trigger rule và branching có thể thay đổi điều kiện này. [Quan hệ task và điều kiện thực thi trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#relationships).

Đừng dùng cùng một điều kiện cho mọi nút. Task thu thập log hoặc giải phóng tài nguyên có thể cần chạy sau cả thành công lẫn thất bại. Task publish_sales phải yêu cầu bằng chứng chất lượng đạt. Việc task dọn dẹp chạy thành công không đủ để coi dữ liệu đã xuất bản.

### Tìm thứ tự topo

Một DAG hợp lệ có ít nhất một thứ tự topo: mọi task nguồn đều đứng trước task phụ thuộc nó. Có thể kiểm tra cấu trúc bằng ý tưởng sau:

~~~text
đếm số cạnh đi vào của mỗi task
đưa mọi task không có cạnh đi vào vào tập sẵn sàng

lặp khi tập sẵn sàng chưa rỗng:
    lấy một task và ghi vào thứ tự
    bỏ các cạnh đi ra của task đó
    thêm các task vừa không còn cạnh đi vào

nếu chưa đưa đủ số task vào thứ tự:
    đồ thị chứa chu trình hoặc định nghĩa không hợp lệ
~~~

Đây là thuật toán kiểm tra đồ thị, chưa phải scheduler đầy đủ. Scheduler thật còn theo dõi trạng thái, retry, timeout và tài nguyên. Hai task cùng sẵn sàng không cần có thứ tự cố định giữa chúng.

Không bổ sung cạnh để ép thứ tự chỉ vì giao diện hiển thị chúng cạnh nhau. Mỗi cạnh nên giải thích được bằng nhu cầu dữ liệu, điều kiện kiểm soát hoặc yêu cầu vận hành cụ thể.

### Tính đường găng của ví dụ

Giả sử thời gian sau là số liệu giả định để tính tay, tính từ lúc nguồn cần thiết đã sẵn sàng. Bỏ qua xếp hàng, chi phí scheduler, truyền metadata và retry.

| Task | Thời gian giả định |
|---|---:|
| extract_orders | 6 phút |
| check_orders | 2 phút |
| snapshot_customers | 4 phút |
| check_customers | 1 phút |
| load_rates | 2 phút |
| check_rates | 1 phút |
| build_sales | 8 phút |
| check_sales | 2 phút |
| publish_sales | 1 phút |

Ba nhánh vào có độ dài lần lượt 8, 5 và 3 phút. Chúng có thể chạy đồng thời, nên build_sales bắt đầu sớm nhất sau 8 phút. Đoạn chung mất 8+2+1=11 phút:

~~~text
Thời gian hoàn thành lý tưởng = max(8, 5, 3) + 8 + 2 + 1 = 19 phút
~~~

Nếu nối chín task thành một chuỗi dù các nhánh độc lập, tổng là 27 phút. Đường găng của mô hình hiện tại là:

~~~text
extract_orders -> check_orders -> build_sales -> check_sales -> publish_sales
~~~

Giảm load_rates từ 2 phút xuống 1 phút chưa làm cận 19 phút giảm, vì nhánh đó chưa phải nhánh dài nhất. Tuy nhiên, nếu nhánh tỷ giá chờ nguồn bên ngoài hoặc tài nguyên lâu hơn, đường găng quan sát có thể thay đổi.

Thời gian 19 phút là cận theo các giả định trên, không phải cam kết triển khai. Khi vận hành, cần tách thời gian chờ nguồn, chờ scheduler, chờ tài nguyên và thời gian thực thi để biết nên tối ưu chỗ nào.

## 9. Chọn độ hạt task và giới hạn chạy song song

Một task nên có đầu vào, đầu ra và điều kiện thành công đủ rõ để có thể chạy lại riêng. Không có kích thước task phù hợp cho mọi hệ thống.

| Cách chia | Lợi ích | Chi phí hoặc giới hạn |
|---|---|---|
| Một task chứa cả workflow | Ít overhead điều phối | Khó biết bước lỗi; chạy lại nhiều công việc đã xong |
| Một task cho một bước có sản phẩm rõ | Retry, theo dõi và tái sử dụng tốt | Cần quản lý hợp đồng giữa các bước |
| Một task cho từng dòng dữ liệu | Quan sát chi tiết | Số task có thể quá lớn; overhead vượt giá trị xử lý |
| Một task theo phân vùng hoặc nhóm đối tượng | Có thể song song và chạy bù từng phần | Cần định nghĩa danh sách phần việc và điểm gom |

Nếu một lệnh dbt build đã tự quản lý nhiều model, cần quyết định DAG orchestration chỉ coi đó là một task hay tách model thành các task. Tránh duy trì hai tập dependency thủ công không nhất quán mà không xác định đâu là nguồn sự thật.

Tương tự, một task nộp Spark job phải phân biệt “đã nộp thành công” với “job đã hoàn thành và đầu ra được commit”. Nếu đánh dấu task thành công ngay sau khi nhận job ID, cạnh tới check_sales có thể mở quá sớm. Có thể dùng bước chờ trạng thái job hoặc operator có vòng đời theo dõi phù hợp.

### Dynamic mapping vẫn cần hợp đồng

Giả sử orders được chia theo nhiều vùng, danh sách vùng chỉ biết khi nguồn chốt dữ liệu:

~~~text
discover_expected_regions
          |
          v
extract_and_check_orders[region]
          |
          v
verify_all_expected_regions
          |
          v
build_sales
~~~

Task gom phải đối chiếu với danh sách **vùng được kỳ vọng** của lần chạy, không chỉ thấy “mọi task đã tạo đều thành công”. Nếu bước khám phá vô tình thiếu một vùng, toàn bộ task hiện hữu vẫn có thể xanh trong khi báo cáo thiếu dữ liệu.

Danh sách rỗng cũng cần chính sách: đó là ngày không có dữ liệu được xác nhận, hay lỗi không lấy được danh sách? Không để hành vi bỏ qua task của framework tự quyết định ý nghĩa nghiệp vụ.

Airflow Dynamic Task Mapping có thể tạo các task instance lúc chạy dựa trên đầu ra của task trước; đây là một cơ chế hiện thực hóa mẫu phân chia công việc như trên. [Dynamic Task Mapping trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/dynamic-task-mapping.html).

### Thiếu tài nguyên không phải một phụ thuộc dữ liệu mới

Hai nhánh có thể độc lập nhưng cùng sử dụng nguồn chỉ cho phép ít kết nối. Nên mô tả giới hạn bằng cơ chế tài nguyên/concurrency phù hợp, thay vì thêm cạnh giả snapshot_customers → extract_orders chỉ để tránh tải đồng thời.

Giới hạn chạy cần cân nhắc số kết nối nguồn, tài nguyên Spark hoặc warehouse, số lần chạy D song song và số phân vùng đang backfill. Song song nhiều hơn có thể làm chậm toàn bộ nếu cùng gây nghẽn một dịch vụ.

## 10. Retry phải bảo toàn ý nghĩa đầu vào và đầu ra

Giả sử build_sales thất bại sau khi đã ghi một phần dữ liệu. Retry không nên đọc một phiên bản khách hàng mới rồi ghi nối thêm vào cùng phân vùng mà không kiểm soát. Như vậy cùng một task instance có thể tạo kết quả khác hoặc bản ghi trùng.

Thiết kế của ví dụ cần các thuộc tính:

- Chốt danh sách tham chiếu đầu vào cho lần xây và lưu lại cùng manifest.
- Ghi ứng viên vào phạm vi có danh tính riêng; không lộ bản ghi chưa hoàn tất như dữ liệu chính thức.
- Xác nhận hoàn tất trước khi mở cổng kiểm tra hoặc công bố.
- Retry cùng yêu cầu không tạo thêm doanh thu trong phân vùng đã công bố.
- Phân biệt retry của cùng một lần xây với yêu cầu tái tính chủ động dùng input/code mới.

Một giao thức minh họa:

~~~text
BUILD:
    nhận D và danh sách phiên bản đầu vào đã chọn
    xây candidate[D, build_id]
    hoàn tất dữ liệu và ghi manifest candidate
    trả tham chiếu candidate

CHECK:
    đọc đúng candidate và manifest đó
    ghi báo cáo kiểm tra áp dụng cho candidate_version
    thất bại nếu vi phạm quy tắc bắt buộc

PUBLISH:
    xác minh candidate, báo cáo kiểm tra và phạm vi D
    commit hoặc chuyển tham chiếu hiện hành bằng cơ chế nhất quán
    trả manifest của phiên bản được công bố
~~~

Giao thức trên là yêu cầu thiết kế, không khẳng định mọi hệ lưu trữ có cùng một lệnh “commit”. Với bảng kho dữ liệu có thể cần transaction; với tập file có thể cần manifest bất biến và con trỏ xuất bản. Nếu task dừng sau commit nhưng trước khi trả kết quả, lần thử sau phải xác minh và trả lại kết quả đã commit thay vì áp dụng lặp.

## 11. Tách workflow theo ranh giới sản phẩm dữ liệu

Không nhất thiết đặt mọi bước trong một DAG khổng lồ. Nếu orders, customers và rates được các nhóm khác nhau quản lý, có thể chia thành ba producer workflow và một consumer workflow:

~~~mermaid
flowchart LR
    O["Workflow orders"] --> OM["Manifest orders D, vO"]
    C["Workflow customers"] --> CM["Manifest customers D, vC"]
    F["Workflow rates"] --> FM["Manifest rates D, vF"]

    OM --> R["Resolve inputs cho D"]
    CM --> R
    FM --> R

    R --> B["Build và kiểm tra sales"]
    B --> P["Công bố sales_daily D"]
~~~

Resolve inputs không chỉ gom ba tín hiệu thành công. Nó chọn một bộ phiên bản thỏa hợp đồng cho D, ghi bộ lựa chọn đó và kiểm tra khả năng truy cập. Nếu input bị sửa chủ động, consumer phải biết đang dùng phiên bản cũ hay cần một lần tái tính mới.

Ranh giới workflow nên gắn với ownership, thời điểm sẵn sàng, khả năng tái sử dụng và vòng đời xuất bản. Tách mỗi task thành một DAG riêng có thể làm phụ thuộc khó theo dõi; gom mọi sản phẩm vào cùng DAG có thể buộc những nhóm độc lập chờ nhau không cần thiết.

### Phụ thuộc dataset giúp phân tích tác động

Đồ thị dữ liệu rút gọn của ví dụ là:

~~~text
raw.orders[D,vO] --------\
dim.customers[D,vC] ------> candidate.sales_daily[D,vS]
ref.fx_rates[D,vF] -------/                 |
                                           v
                              analytics.sales_daily[D,vPublished]
~~~

Nếu tỷ giá vF sai, các đầu ra có lineage sử dụng vF là ứng viên cần đánh giá lại. Không mặc định chạy lại mọi ngày hoặc mọi sản phẩm. Với báo cáo tuần, tác động có thể lan từ ngày D tới tuần chứa D theo ánh xạ đã khai báo.

Nếu thay ảnh chụp khách hàng mà phiên bản đã công bố vẫn cần tái lập chính xác lịch sử, phải giữ manifest của bộ input cũ. “Dữ liệu nguồn hiện nay đã đúng” không cho biết một bản báo cáo cũ từng đọc phiên bản nào.

OpenLineage phân biệt Job, Run và Dataset, đồng thời ghi nhận input/output của lần thực thi để nối quan hệ qua nhiều nền tảng. Cách tách định nghĩa công việc khỏi lần chạy và dữ liệu quan sát phù hợp với nhu cầu truy nguồn này. [Mô hình đối tượng OpenLineage](https://openlineage.io/docs/spec/object-model/).

Lineage được khai báo cho biết hệ thống **dự định** đọc gì. Metadata chạy thực tế cho biết nó **đã** đọc gì. Cần đối chiếu hai phía để phát hiện bảng đọc ngầm, phiên bản bị trôi hoặc đầu ra được ghi khác dự kiến.

## 12. Minh họa khai báo cạnh trong Airflow

Đoạn sau đối chiếu cú pháp Airflow 2.10.5. Giả sử các biến đã là task object được định nghĩa trong cùng DAG; đoạn mã chỉ khai báo cạnh, chưa định nghĩa operator, kết nối, lịch hoặc hàm xử lý.

~~~python
extract_orders >> check_orders
snapshot_customers >> check_customers
load_rates >> check_rates

[check_orders, check_customers, check_rates] >> build_sales
build_sales >> check_sales >> publish_sales
~~~

Cấu trúc cạnh này cần đi kèm ba điều kiện ứng dụng:

1. Các task kiểm tra bắt buộc trả trạng thái lỗi khi kiểm tra không đạt; không chỉ log “invalid” rồi thành công.
2. build_sales nhận đúng tham chiếu vO, vC và vF đã được kiểm tra. Cạnh task không tự truyền nội dung hay chọn phiên bản.
3. publish_sales kiểm tra manifest vS và báo cáo chất lượng của chính vS trước khi xuất bản.

Trong một DAG thật, metadata nhỏ có thể được truyền bằng cơ chế phù hợp như XCom hoặc tham chiếu được lưu trong kho metadata. Nếu dùng API TaskFlow, truyền giá trị đầu ra có thể tạo quan hệ dữ liệu giữa các task; vẫn cần hiểu các cạnh điều khiển bổ sung như quality gate.

Đừng gọi truy vấn nguồn để lấy dữ liệu lớn ngay trong lúc khai báo đồ thị. Khai báo mô tả công việc; thực thi thu thập và biến đổi nằm trong task khi nó được chạy. Giữ hai giai đoạn này rõ ràng giúp mô hình không phụ thuộc ngầm vào thời điểm scheduler đọc định nghĩa.

Bài dùng Airflow 2.10.5 làm mốc tham chiếu khái niệm, không phải khuyến nghị phiên bản mới nhất. Khi hiện thực hóa trên bộ điều phối khác hoặc phiên bản khác, cần kiểm tra API, tên đối tượng và ngữ nghĩa điều kiện chạy của môi trường đó.

## 13. Các lỗi mô hình thường gặp

| Biểu hiện | Nguyên nhân có thể có | Cách sửa mô hình |
|---|---|---|
| Báo cáo đọc dữ liệu hôm trước dù mọi task xanh | Chỉ kiểm tra task gần nhất, không gắn phân vùng | Chọn đúng D và phiên bản qua manifest |
| Chạy lại làm tăng số tiền | Ghi nối thêm không có khóa/phạm vi thay thế | Thiết kế retry theo phân vùng và commit có thể xác nhận lại |
| Kiểm tra đạt nhưng dữ liệu sau đó thay đổi | Kiểm tra một phiên bản, consumer đọc “latest” | Chốt và giữ tham chiếu cùng phiên bản |
| build_sales chạy khi Spark job mới được nộp | Task nộp job được coi là đã hoàn tất dữ liệu | Theo dõi job tới khi đầu ra hoàn tất |
| Một nhánh lỗi nhưng báo cáo vẫn công bố | Điều kiện publish quá rộng hoặc task kiểm tra nuốt lỗi | Tách quality gate và yêu cầu bằng chứng đạt |
| Quá nhiều task chạy đồng thời làm nguồn chậm | Thiếu giới hạn tài nguyên | Dùng cơ chế giới hạn phù hợp, không thêm cạnh giả |
| Báo cáo thiếu một vùng dù mọi mapped task đạt | Tập vùng được khám phá chưa đầy đủ | So với manifest vùng kỳ vọng |
| DAG bị chu trình | Phụ thuộc phiên bản chưa rõ hoặc vòng phản hồi thật | Tách D−1/D, phiên bản hoặc các vòng lặp hữu hạn |
| File tồn tại nhưng đọc được một phần | Công bố trước khi ghi hoàn tất | Tách candidate khỏi phiên bản đã commit |
| Backfill đọc dữ liệu ngày hiện tại | Dùng đồng hồ máy hoặc input mặc định latest | Truyền khoảng dữ liệu và ánh xạ phân vùng cụ thể |

### Không dùng cạnh thừa để che hợp đồng còn thiếu

Nếu build_sales cần orders và customers, vẽ extract_orders → snapshot_customers không tự bảo đảm chúng dùng cùng D. Nó chỉ làm nhánh khách hàng chạy muộn hơn. Phải khai báo phạm vi của dữ liệu ở cả hai nhánh.

Ngược lại, bỏ cạnh check_sales → publish_sales để “chạy nhanh hơn” làm mất điều kiện công bố. Tối ưu thời gian không được thay bằng cách bỏ qua phụ thuộc bắt buộc.

## 14. Quan sát workflow theo cả công việc và dữ liệu

Một màn hình task xanh hữu ích, nhưng để trả lời “báo cáo D đã có chưa” còn cần quan sát dữ liệu. Bộ thông tin vận hành tối thiểu của ví dụ gồm:

| Nhóm | Metadata cần theo dõi | Câu hỏi được trả lời |
|---|---|---|
| Danh tính chạy | Workflow, run, task, phân vùng, lần thử, code/config version | Công việc nào đang chạy với cấu hình nào? |
| Đầu vào | Dataset, phân vùng, phiên bản, manifest | Báo cáo đang dựa vào dữ liệu nào? |
| Chờ đợi | Phụ thuộc còn thiếu, thời gian chờ nguồn/tài nguyên | Vì sao chưa chạy được? |
| Thực thi | Bắt đầu, kết thúc, trạng thái, retry, tham chiếu job bên ngoài | Lỗi xảy ra ở đâu và đã thử lại chưa? |
| Chất lượng | Bộ quy tắc, kết quả, phiên bản dữ liệu được kiểm tra | Có đủ điều kiện sử dụng không? |
| Xuất bản | Phiên bản hiện hành, thời điểm commit, manifest | Người dùng đang đọc kết quả nào? |

Đặt mục tiêu hoàn thành theo sản phẩm dữ liệu, ví dụ phân vùng D phải được công bố trước thời hạn đã thống nhất. Đo riêng thời gian chờ nguồn và thời gian xử lý để tránh quy toàn bộ chậm trễ cho scheduler.

Cảnh báo cũng nên nêu đối tượng có hành động rõ: thiếu orders[D], chất lượng vS không đạt, hoặc publish đã commit nhưng chưa xác nhận lại được. Thông báo “DAG thất bại” thường chưa đủ để người vận hành biết cần kiểm tra dữ liệu hay hạ tầng.

## 15. Bài tập tự thực hành

Dùng lại tình huống ở phần 3 và thời gian giả định ở phần 8. Mỗi câu dưới đây là một thay đổi độc lập, trừ khi có ghi khác. Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Phụ thuộc tối thiểu

Một bản thiết kế nối mọi task thành chuỗi:

~~~text
extract_orders -> check_orders
-> snapshot_customers -> check_customers
-> load_rates -> check_rates
-> build_sales -> check_sales -> publish_sales
~~~

Hãy vẽ lại DAG để giữ phụ thuộc thật, chỉ ra ba nhánh độc lập và tính thời gian hoàn thành lý tưởng.

### Bài 2 — Đúng task nhưng sai phân vùng

check_orders đã đạt cho orders[D,vO]. check_customers đạt cho customers[D−1,vC_old]. check_rates đạt cho rates[D,vF]. Mọi task đều thành công.

Theo hợp đồng của ví dụ, build_sales có đủ đầu vào chưa? Cần lưu metadata nào để phát hiện lỗi này trước khi xây?

### Bài 3 — Chất lượng thất bại

build_sales tạo candidate vS, nhưng check_sales phát hiện khóa tổng hợp bị trùng và thất bại. Task thu thập log vẫn chạy thành công.

Hãy mô tả trạng thái được phép của publish_sales và phiên bản mà người dùng tiếp tục đọc.

### Bài 4 — Đầu vào thay đổi giữa hai lần thử

build_sales thất bại. Trước retry, producer tạo customers[D,vC2], trong khi lần đầu đã chọn customers[D,vC1].

Nêu hai lựa chọn hợp lệ: retry cùng phép tính hoặc chủ động tái tính với bộ đầu vào mới. Cần khác nhau ở metadata và quy trình nào?

### Bài 5 — Công bố xong nhưng task chưa báo thành công

publish_sales đã commit vS thành phiên bản hiện hành nhưng mất kết nối trước khi trả trạng thái. Task được retry.

Điều gì giúp xác nhận kết quả đã được xuất bản mà không tạo tác động nghiệp vụ lần nữa?

### Bài 6 — Tỷ giá trở thành đường găng

Chỉ đổi thời gian load_rates từ 2 lên 10 phút; các thời gian khác giữ nguyên. Bỏ qua thời gian chờ và giới hạn tài nguyên như trước. Tính thời gian hoàn thành mới và chỉ ra đường găng.

### Bài 7 — Tập phân vùng động thiếu một phần

discover_expected_regions trả về ba vùng và cả ba nhánh đã thành công. Sau đó phát hiện nguồn đáng lẽ phải cung cấp bốn vùng.

Tại sao “mọi mapped task thành công” chưa chứng minh dữ liệu đầy đủ? Cần thay đổi hợp đồng bước khám phá hoặc bước gom như thế nào?

## 16. Tự đối chiếu bài tập

1. Dùng đồ thị ở phần 4. Ba nhánh mất 8, 5 và 3 phút; đoạn chung mất 11 phút. Thời gian lý tưởng là max(8,5,3)+11=19 phút thay vì 27 phút của chuỗi không cần thiết.
2. Chưa đủ. Hợp đồng chọn snapshot khách hàng áp dụng cho D, còn dữ liệu hiện có là D−1. Cần danh tính dataset, phân vùng, phiên bản và quy tắc ánh xạ được ghi trong bộ tham chiếu đầu vào; chỉ lưu task_id hoặc giờ thành công không đủ.
3. Không được công bố vS. Task log là đường vận hành độc lập, không thay thế quality gate. Người dùng tiếp tục đọc phiên bản đã công bố trước đó nếu có; nếu chưa có thì báo cáo D chưa sẵn sàng, không được trỏ sang candidate lỗi.
4. Retry cùng phép tính giữ vC1 và các input/version đã chốt, với khả năng truy cập phiên bản đó. Chủ động dùng vC2 tạo một lần xây hoặc phiên bản tính toán mới được ghi nhận, kiểm tra lại rồi xuất bản theo chính sách. Không ngầm đổi input mà vẫn tuyên bố đang tái lập nguyên phép tính cũ.
5. Task phải có danh tính candidate và commit có thể tra lại; phép xuất bản cần lặp an toàn hoặc có điều kiện để nhận ra vS đã được công bố. Ghi thêm một dòng doanh thu mỗi lần task chạy sẽ không đáp ứng yêu cầu.
6. Nhánh tỷ giá mất 10+1=11 phút; các nhánh khác vẫn 8 và 5. Tổng mới là max(8,5,11)+11=22 phút. Đường găng đi qua load_rates → check_rates → build_sales → check_sales → publish_sales.
7. Scheduler chỉ biết các task đã được tạo; nó không biết phần việc bị bỏ sót. Cần tập vùng kỳ vọng hoặc bằng chứng nguồn chốt phạm vi, sau đó so sánh các phần hoàn thành với tập đó. Nếu dùng danh sách khám phá làm nguồn sự thật, bước khám phá phải có cách xác nhận tính đầy đủ và xử lý rõ danh sách rỗng.

Một mô hình DAG dùng được cần nói rõ công việc nào phụ thuộc nhau, dữ liệu của kỳ nào được đọc và bằng chứng nào cho phép xuất bản. Khi các thông tin này gắn với phiên bản và lần chạy cụ thể, workflow mới có thể chạy lại, truy nguồn và vận hành mà không phải suy đoán từ thứ tự các lệnh.
