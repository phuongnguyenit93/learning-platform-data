# Thiết lập backfill, catchup và chạy lại một phần DAG

Một workflow thất bại ở bước tổng hợp không nhất thiết phải trích xuất lại toàn bộ nguồn. Ngược lại, một workflow đã thành công có thể vẫn cần tính lại lịch sử khi sửa công thức nghiệp vụ. Chọn đúng thao tác giúp giảm công việc thừa mà vẫn giữ dữ liệu đầu vào, kiểm tra chất lượng và bước xuất bản nhất quán.

Bài học phân biệt **catchup**, **backfill** và **chạy lại một phần DAG** bằng một workflow báo cáo ngày giả định. Trọng tâm là chọn đúng khoảng dữ liệu, đúng task và đúng tác động ghi vào kho dữ liệu hoặc lakehouse.

Ví dụ API và CLI dùng mốc **Airflow 2.10.5**. Cú pháp và ngữ nghĩa có thể khác ở phiên bản khác; đây không phải khuyến nghị phiên bản mới nhất. Các lệnh trong bài chỉ để minh họa, chưa được thực thi trên một hệ điều phối.

## 1. Bốn nhu cầu chạy lại có phạm vi khác nhau

| Nhu cầu | Ý nghĩa | Ví dụ |
|---|---|---|
| Retry | Thử lại task thất bại trong cùng công việc | build_sales mất kết nối tạm thời |
| Catchup | Scheduler tạo các lần chạy cho các khoảng lịch còn tồn theo lịch và lịch sử hiện có | Workflow được triển khai sau mốc bắt đầu lịch |
| Backfill | Chủ động xử lý một tập khoảng dữ liệu lịch sử | Tái tính ba ngày sau khi sửa công thức thuế |
| Chạy lại một phần DAG | Chọn một tập task cần thực hiện lại và giữ các kết quả trung gian hợp lệ | Dùng raw.orders đã kiểm tra, chỉ xây lại báo cáo và các bước sau |

Chạy lại một phần là cách chọn phạm vi task, không phải một kiểu khoảng thời gian riêng. Có thể chạy lại một phần cho một run lỗi hoặc dùng một kế hoạch xử lý lịch sử chỉ gồm những bước cần tính lại.

Trong Airflow, catchup gắn với lịch các data interval; backfill là yêu cầu xử lý một dải lịch sử. Clear task đưa task instance vào khả năng được thực hiện lại, khác với tạo ra dữ liệu bằng tay. [DAG run và các cách chạy lại trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#re-run-dag).

Ba điều không được đồng nhất:

~~~text
task có trạng thái success
          ≠
đầu ra còn tồn tại và hợp lệ
          ≠
báo cáo lịch sử đã được sửa và xuất bản
~~~

Một task thành công từ tuần trước có thể trỏ tới tệp đã hết hạn. Một task bị clear không tự xóa các dòng nó đã ghi. Và một lần tính lại thành công chưa chắc đã cập nhật mọi sản phẩm bên ngoài DAG.

## 2. Workflow giả định dùng xuyên suốt

Mỗi phân vùng D là một ngày UTC, khoảng [D 00:00, ngày kế tiếp 00:00). Task dùng khoảng được giao để chọn dữ liệu; không dùng ngày hiện tại của máy khi chạy lại lịch sử.

~~~mermaid
flowchart LR
    E["extract_orders"] --> O["validate_orders"]
    O --> B["build_sales"]
    R["rates_ready"] --> B
    B --> V["validate_sales"]
    V --> P["publish_sales"]
    P --> F["refresh_dashboard"]
~~~

| Task | Sản phẩm hoặc bằng chứng |
|---|---|
| extract_orders | raw.orders[D,vO] và manifest hoàn tất |
| validate_orders | Báo cáo kiểm tra áp dụng cho đúng vO |
| rates_ready | Tham chiếu bộ tỷ giá ref.rates[D,vR] đã được xác minh |
| build_sales | candidate.sales_daily[D,vS] dựa trên vO và vR |
| validate_sales | Kiểm tra bắt buộc cho đúng vS |
| publish_sales | Phiên bản sales_daily[D] được công bố |
| refresh_dashboard | Làm mới bản đọc/cache theo phiên bản đã công bố |

rates_ready trong tình huống này trả một tham chiếu phiên bản đã được kiểm tra, không chỉ kiểm tra “có một file tỷ giá bất kỳ”. publish_sales thay phiên bản hiện hành của D; refresh_dashboard không tự cộng lại doanh thu.

### Lịch sử đang quan sát

Giả sử đang ở 2030-04-15 08:00 UTC:

| Kỳ dữ liệu | Trạng thái điều phối | Trạng thái dữ liệu biết được |
|---|---|---|
| 2030-04-10 | Run đã thành công | Đã có bản công bố theo logic cũ |
| 2030-04-11 | build_sales thất bại | Raw và tỷ giá đã kiểm tra; candidate có thể ghi dở |
| 2030-04-12 | Chưa có run | Dữ liệu nguồn có thể truy xuất; cần phân giải phiên bản |
| 2030-04-13 | Chưa có run | Chưa có đầu ra báo cáo |
| 2030-04-14 | Run sản xuất đang hoạt động | Không được để thao tác lịch sử ghi chồng không kiểm soát |

Ngày và trạng thái này là dữ kiện học tập giả định. “Chưa có run” không chứng minh raw chưa tồn tại, và “run thành công” không chứng minh dữ liệu còn đáp ứng một hợp đồng mới.

Xét hai yêu cầu **độc lập**:

- **Yêu cầu A:** phục hồi kỳ ngày 11 sau lỗi kỹ thuật, giữ nguyên công thức và phiên bản đầu vào.
- **Yêu cầu B:** tính lại các ngày 10, 11, 12 bằng công thức mới; bộ đầu vào cho mỗi ngày phải được chọn, kiểm tra và lưu trong kế hoạch.

Không cộng tác động của A và B vào cùng một phép chạy. Chúng có mục đích, danh tính tính toán và chính sách xuất bản khác nhau.

## 3. Chốt khoảng dữ liệu trước khi chọn lệnh

Yêu cầu B có ba khoảng:

| Nhãn kỳ | interval_start | interval_end_exclusive |
|---|---|---|
| Ngày 10 | 2030-04-10T00:00:00Z | 2030-04-11T00:00:00Z |
| Ngày 11 | 2030-04-11T00:00:00Z | 2030-04-12T00:00:00Z |
| Ngày 12 | 2030-04-12T00:00:00Z | 2030-04-13T00:00:00Z |

Toàn miền dữ liệu là [2030-04-10 00:00Z, 2030-04-13 00:00Z). Điều này khác danh sách ba logical date 10, 11, 12 dùng để chọn các run trong ví dụ lịch ngày.

Tham số start/end của một lệnh có thể chọn **nhãn lần chạy**, không phải trực tiếp thay hai biên của một truy vấn dữ liệu. Phải kiểm tra timetable, múi giờ và các run cụ thể được chọn. Không điền ngày 13 vào mọi end-date chỉ vì miền dữ liệu kết thúc ở đầu ngày 13.

Một kế hoạch rõ nên liệt kê từng cặp S,E và task cần chạy, thay vì chỉ ghi “chạy bù ba ngày”. Với lịch giờ, tuần, ngày nghiệp vụ hoặc lịch không theo ngày UTC, phải sinh các khoảng theo đúng lịch đó.

## 4. Thiết lập catchup có chủ đích

catchup phù hợp khi muốn scheduler hiện thực hóa chuỗi khoảng lịch theo chính sách đã chọn. Nó không phải nút sửa mọi kết quả sai trong lịch sử.

Một mảnh cấu hình minh họa:

~~~python
import pendulum

from airflow import DAG
from airflow.timetables.interval import CronDataIntervalTimetable

with DAG(
    dag_id="daily_sales",
    start_date=pendulum.datetime(2030, 4, 10, tz="UTC"),
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    catchup=True,
    max_active_runs=2,
    max_active_tasks=6,
) as dag:
    # Khai báo các task và cạnh của workflow ở đây.
    # Đây chưa phải DAG xử lý dữ liệu hoàn chỉnh.
    pass
~~~

catchup và các giới hạn max_active_runs/max_active_tasks là các thuộc tính riêng của DAG. Giới hạn song song không đổi các khoảng dữ liệu cần xử lý. [API DAG Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/_api/airflow/models/dag/index.html).

Nếu cấu hình catchup=False, scheduler không có nghĩa vụ tạo mọi khoảng lịch sử bị bỏ qua chỉ vì DAG đang bật. Tuy nhiên, vẫn có thể chủ động backfill theo phạm vi và cơ chế phiên bản đang dùng hỗ trợ. Nên đặt lựa chọn catchup tường minh để người đọc không phải suy đoán mặc định môi trường.

### Một phép thử catchup riêng

Giả sử một DAG ngày UTC chưa có lịch sử run, start_date là đầu ngày 10 và nó được bật lúc 2030-04-13 06:00 UTC. Các khoảng ngày 10, 11, 12 đã kết thúc; ngày 13 chưa kết thúc.

Theo lịch khoảng ngày và chính sách catchup đầy đủ, tập công việc cần xem xét gồm ba kỳ đã kết thúc. Chúng có thể chưa bắt đầu ngay cùng lúc do giới hạn run, task hoặc nguồn. Không tạo một kết quả “ngày 13 hoàn chỉnh” chỉ vì đang ở ngày 13.

Đây là ca riêng dùng để hiểu cơ chế, không phải tự suy ra cách scheduler sửa bảng lịch sử hỗn hợp ở phần 2.

### Không coi catchup là công cụ quét mọi lỗ hổng lịch sử

Lịch sử có thể đã có run gần hơn, có run lỗi, có khoảng chưa được tạo, hoặc có run được kích hoạt theo cách khác. Bật catchup không tự mô tả chính xác tập tác vụ sửa chữa mong muốn cho mọi tình huống đó.

Đối với bảng ở phần 2, nên kiểm kê từng ngày và quyết định rõ: run lỗi cần phục hồi, run thiếu cần tạo, dữ liệu cũ cần tái tính hay chỉ cần xuất bản lại. Đặc biệt, không dựa vào việc một run mới hơn đã thành công để kết luận mọi kỳ trước nó đều có đủ dữ liệu.

Không thay start_date mỗi ngày theo đồng hồ máy để “giúp catchup chạy đúng”. Một mốc bắt đầu thay đổi làm phạm vi lịch khó giải thích và không thay thế được danh sách khoảng dữ liệu cần xử lý.

## 5. Backfill cần một hợp đồng tính lại

Yêu cầu B sửa công thức cho ba ngày. Trước khi khởi động, kế hoạch cần trả lời:

| Thuộc tính | Cần xác định trong ví dụ |
|---|---|
| Mục đích | Tính lại theo công thức mới, không phải tái lập nguyên bản cũ |
| Khoảng mục tiêu | Ba cặp S,E ở phần 3 |
| Code và cấu hình | Revision chứa công thức mới, tham số nghiệp vụ tương ứng |
| Input | vO và vR cụ thể cho mỗi ngày; cách kiểm tra khả năng truy cập |
| Task | Tập bước phải tính lại và các bước được tái sử dụng |
| Đầu ra | Phiên bản candidate mới, bảng/vùng staging và cách công bố |
| Khi lỗi | Điểm tiếp tục, cách giữ hoặc loại candidate chưa hoàn tất |
| Xung đột writer | Cách phối hợp với lịch sản xuất và các lần sửa khác |
| Nghiệm thu | Kiểm tra chất lượng, đối soát và trạng thái công bố cho từng kỳ |

Cùng một khoảng ngày nhưng dùng snapshot mới có thể cho kết quả khác, ngay cả khi code không đổi. Nếu mục tiêu là tái lập kết quả cũ, cần giữ input cũ phù hợp; nếu mục tiêu là sửa lịch sử bằng dữ liệu mới, phải ghi nhận thay đổi đó.

Không tự gắn nhãn “retry” cho một lần chạy đã đổi cả code lẫn input. Danh tính lần xây và metadata phải cho phép giải thích nó là một phiên bản tính toán mới.

### Kế hoạch phải theo trạng thái dữ liệu, không chỉ màu task

Với yêu cầu B:

- Ngày 10 đã thành công theo logic cũ, nên trạng thái success không loại bỏ nhu cầu tính lại.
- Ngày 11 có candidate dở; không sử dụng nó như đầu ra hoàn tất.
- Ngày 12 chưa có run; phải kiểm tra các đầu vào trước khi quyết định có thể bỏ qua khâu trích xuất.
- Ngày 14 đang hoạt động ngoài phạm vi yêu cầu; công việc lịch sử vẫn có thể cạnh tranh nguồn hoặc đầu ghi với nó.

Nếu tái sử dụng raw cho ngày 12, phải có manifest và kiểm tra thật của raw đó. Không đánh dấu extract_orders thành công chỉ để vượt dependency khi chưa có dữ liệu tương ứng.

## 6. Chọn tập task tối thiểu nhưng đủ đúng

Đối với yêu cầu A, giả sử raw.orders ngày 11 và bộ tỷ giá vẫn tồn tại, đã được kiểm tra và đúng phiên bản cần dùng. Lỗi chỉ xảy ra ở build_sales.

Tập task cần thực hiện lại là:

~~~text
build_sales
    -> validate_sales
    -> publish_sales
    -> refresh_dashboard
~~~

Không cần trích xuất lại chỉ vì build_sales lỗi. Tuy nhiên, cũng không dừng ở build_sales: đầu ra mới phải được kiểm tra, công bố và làm mới bản đọc.

Đối với yêu cầu B, nếu thay đổi công thức chỉ nằm ở build_sales và hợp đồng đầu vào raw/tỷ giá không đổi, có thể tái sử dụng các đầu vào đã được chứng minh hợp lệ. Tập task tính lại cũng gồm bốn bước trên cho mỗi ngày.

Nếu thay đổi là sửa cách khử trùng trong extract_orders, ranh giới tính lại phải lùi về extract_orders, rồi kiểm tra và xây lại các sản phẩm phụ thuộc. Giữ một raw sai chỉ vì task extract từng xanh sẽ bảo toàn lỗi vào bản mới.

### Quy tắc xác định phạm vi

1. Xác định thay đổi hoặc lỗi bắt đầu ảnh hưởng từ bước nào.
2. Kiểm tra các đầu vào đi qua ranh giới tái sử dụng: tồn tại, hoàn tất, đúng phiên bản và đúng hợp đồng.
3. Đưa mọi bước có đầu ra cần thay đổi vào tập tính lại.
4. Đưa các bước kiểm tra, commit và làm mới sản phẩm bị ảnh hưởng vào kế hoạch.
5. Kiểm tra cả consumer ngoài DAG và phụ thuộc giữa các ngày.

“Task bị lỗi và mọi descendant” là một gợi ý cấu trúc, chưa phải đáp án đầy đủ. Có descendant chỉ dùng để dọn tạm; có sản phẩm liên quan ở DAG khác không xuất hiện trong tập descendant của DAG hiện tại.

Chạy lại một phần hiệu quả khi các ranh giới dữ liệu rõ ràng. Một task khổng lồ vừa trích xuất vừa biến đổi vừa công bố sẽ khó tái sử dụng phần đã đúng bên trong.

## 7. Chạy lại task không tự thu hồi tác động đã ghi

Task build_sales ngày 11 có thể thất bại sau khi đã ghi một phần candidate. Đưa trạng thái task về chưa chạy không làm những tệp hoặc dòng đó tự biến mất.

Cần phân biệt hai lớp:

| Lớp trạng thái | Ví dụ | Thao tác chạy lại phải xử lý |
|---|---|---|
| Metadata điều phối | Task failed, run failed, số lần thử | Chọn đúng task instance/run cần thực thi lại |
| Trạng thái dữ liệu | Candidate dở, bảng đã commit, dashboard chưa refresh | Xác minh, thay thế hoặc tiếp tục theo giao thức dữ liệu |

Thiết kế phù hợp cho bài là ghi candidate có phiên bản riêng, chỉ đánh dấu hoàn tất khi việc ghi xong, kiểm tra đúng candidate đó rồi mới công bố.

~~~text
Yêu cầu tính toán cho D
    -> chọn input versions
    -> xây candidate[D, build_id]
    -> ghi manifest hoàn tất
    -> kiểm tra candidate_version
    -> công bố bằng commit có thể xác nhận lại
    -> làm mới consumer theo output_version
~~~

Một lần retry phải biết đang tiếp tục cùng build_id theo giao thức nào hoặc tạo candidate thay thế nào. Nếu tạo ID mới mỗi lần thử, cần phân biệt candidate bỏ dở với bản được chọn, tránh để đầu đọc tự lấy “thư mục mới nhất”.

Airflow khuyến nghị task có hành vi giống một giao dịch, không để lộ kết quả chưa hoàn chỉnh và dùng cách ghi có thể chạy lại thay vì chèn trùng. [Thực hành thiết kế task Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#creating-a-task).

### Ba điểm dừng có cách phục hồi khác nhau

| Điểm lỗi | Việc cần xác minh trước khi tiếp tục |
|---|---|
| build_sales ghi dở | Không dùng candidate chưa hoàn tất; lần thử sau phải tránh ghi nối gây trùng |
| publish_sales đã commit nhưng mất xác nhận | Tra lại commit/output version; không áp dụng cùng tác động lần nữa |
| refresh_dashboard lỗi sau khi publish đã xong | Có thể chỉ làm mới lại từ đúng output version, nếu bản công bố còn hợp lệ |

Vì vậy, khi publish_sales báo failed, không vội kết luận “chưa có dữ liệu nào được công bố”. Kết quả commit có thể đã tồn tại ở kho đích. Tương tự, không cần tính lại doanh thu chỉ vì thao tác làm mới cache thất bại.

Việc gán task success bằng tay chỉ có ý nghĩa khi đã có bằng chứng đầu ra tương ứng và quy trình vận hành cho phép. Nó không phải cách tạo dữ liệu còn thiếu.

## 8. Minh họa clear một phần DAG trong Airflow

Đối với yêu cầu A, cần chọn **run của kỳ ngày 11** và bốn task đã nêu ở phần 6. Trong UI, đối chiếu run_id, khoảng dữ liệu và tập task sẽ bị ảnh hưởng trước khi clear.

Ví dụ CLI cho DAG ngày UTC giả định:

~~~text
airflow tasks clear daily_sales --start-date 2030-04-11 --end-date 2030-04-11 --task-regex "^build_sales$" --downstream
~~~

Ở Airflow 2.10.5, tasks clear hỗ trợ lọc task bằng regex và mở rộng xuống downstream. Nó thay đổi trạng thái task instance, không xóa dữ liệu nghiệp vụ. [CLI clear Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#clear).

Đây là lệnh minh họa chưa chạy. Bộ lọc ngày chọn các instance theo metadata của hệ điều phối; nếu có nhiều loại run hoặc lịch khác, phải xem danh sách thực tế, không coi một ngày luôn xác định duy nhất một run. Muốn tác động một run cụ thể, chọn đúng run đó bằng giao diện/cơ chế phiên bản hỗ trợ.

Các điều kiện để dùng ví dụ này đúng mục đích:

- Task ID đúng chính xác build_sales; task trong TaskGroup có thể có tiền tố ID khác.
- Tập downstream đúng như DAG đã mô tả. Nếu đồ thị thật có thêm nhánh, tập chọn sẽ rộng hơn.
- Raw, tỷ giá và báo cáo kiểm tra đầu vào vẫn hợp lệ; không clear các upstream này chỉ vì muốn “chạy sạch”.
- Không có writer đang xử lý cùng phân vùng và không còn task cũ tiếp tục ghi sau khi thao tác trạng thái.
- Bộ code đang được worker sử dụng đúng với mục đích phục hồi đã chốt.

Không chỉ lọc các task đang failed nếu mục tiêu còn bao gồm làm mới các descendant đã success nhưng nay trở nên cũ. Ngược lại, đừng clear cả upstream lẫn downstream cho nhiều ngày nếu chỉ một bước refresh cần thử lại.

Clear tạo điều kiện để task được lên lịch lại khi các yêu cầu khác thỏa; nó không bảo đảm worker chạy ngay. Nếu task tiếp tục chờ, kiểm tra dependency, input, giới hạn run/task và tài nguyên thay vì liên tục clear cùng một tập task.

### Không bỏ dependency để tạo cảm giác tiến độ

Bỏ qua upstream có thể làm task được gọi khi manifest chưa tồn tại hoặc kiểm tra chưa đạt. Tái sử dụng đầu vào hợp lệ cần dựa vào tham chiếu và bằng chứng, không dựa vào việc cưỡng ép scheduler.

Nếu cần một workflow chuyên backfill chỉ tiêu thụ raw đã công bố, nên mô hình hóa input readiness của workflow đó rõ ràng. Đừng dùng thao tác bỏ dependency như thiết kế lâu dài của pipeline.

## 9. Minh họa backfill có phạm vi lịch sử

Đối với yêu cầu B, có thể dùng cơ chế backfill của phiên bản đang vận hành hoặc một workflow lịch sử dùng chung logic biến đổi. Trước hết phải đối chiếu ba khoảng ở phần 3 với kế hoạch run.

Ví dụ chỉ render template fields:

~~~text
airflow dags backfill daily_sales --start-date 2030-04-10 --end-date 2030-04-12 --dry-run
~~~

Trong Airflow 2.10.5, dry-run của lệnh này chỉ render template fields. Nó không chứng minh logic dữ liệu, quyền truy cập, chất lượng hay hành vi commit đúng. [CLI backfill Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#backfill).

Đối với lịch ngày UTC đang xét, kế hoạch nhắm các logical date 10, 11, 12; miền dữ liệu kết thúc ở đầu ngày 13. API sinh khoảng của Airflow 2.10.5 xét giới hạn trên của logical date theo cách bao gồm mốc đó; vẫn cần xác minh tập run theo timetable thực tế. [Triển khai sinh khoảng theo lịch của Airflow 2.10.5](https://github.com/apache/airflow/blob/2.10.5/airflow/models/dag.py).

Sau khi đã xác định chính sách đối với các run hiện có, một lệnh thực thi theo cùng dải có hình thức:

~~~text
airflow dags backfill daily_sales --start-date 2030-04-10 --end-date 2030-04-12 --pool history_compute
~~~

history_compute là tên pool giả định phải được cấu hình trước. Đây là lệnh backfill theo DAG hiện tại, không tự biến thành kế hoạch chỉ chạy bốn task của yêu cầu B.

Đặc biệt, ngày 10 đã thành công và ngày 11 đã có run lỗi. Một lệnh trơn không đủ mô tả yêu cầu “tính lại cả ba ngày bằng công thức mới”. Cần quyết định riêng cách xử lý lịch sử đã có: chọn và chạy lại task phù hợp, hoặc tạo các lần tính toán lịch sử có danh tính rõ trong workflow được thiết kế cho mục đích đó.

Không thêm tùy chọn reset rộng chỉ để lệnh tiếp tục mà chưa xem tập metadata bị tác động. Tương tự, không gắn tùy chọn mark-success để thay thế việc thực thi và kiểm tra dữ liệu. Hãy chọn các instance, input versions và output versions theo kế hoạch trước, rồi mới dùng cơ chế điều phối tương ứng.

Một workflow backfill riêng có thể hữu ích khi nó tiêu thụ manifest input đã xác minh và dùng chung mã biến đổi với workflow thường ngày. Nếu sao chép nguyên logic sang một DAG khác rồi duy trì thủ công, hai nhánh có thể lệch nhau và làm kết quả khó đối chiếu.

## 10. Giới hạn tải và phối hợp với lịch sản xuất

Backfill ba ngày có thể nhỏ; backfill vài trăm ngày có thể chiếm hết kết nối nguồn hoặc tài nguyên warehouse. Cần giới hạn cả số run và số task, đồng thời xem mỗi task thực sự tạo tải ở đâu.

Airflow pool có thể giới hạn số slot cho một tập task; task có thể tiêu thụ nhiều slot nếu được cấu hình như vậy. Pool là cơ chế điều phối tải, không phải bằng chứng dữ liệu giữa các ngày độc lập. [Pools trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/pools.html).

| Giới hạn | Cần cân nhắc |
|---|---|
| Run hoạt động đồng thời | Có bao nhiêu kỳ lịch sử cùng được xử lý? |
| Task đồng thời | Mỗi run có bao nhiêu nhánh mở rộng? |
| Pool nguồn | Có bao nhiêu truy vấn trích xuất cùng đánh vào nguồn? |
| Pool tính toán | Spark job hoặc truy vấn warehouse tiêu thụ bao nhiêu tài nguyên? |
| Writer cùng phân vùng | Có hai lần chạy cùng sửa D hay không? |
| Tốc độ xuất bản | Consumer có chịu được lượng cập nhật lịch sử không? |

Pool lịch sử riêng chỉ bảo vệ được nguồn dùng chung nếu tổng mức tải và phần dành cho sản xuất cũng được quản lý. Hai pool độc lập đều cho phép tải lớn vẫn có thể cùng làm quá tải một database.

Dùng một kỳ đại diện để quan sát lượng dữ liệu, thời gian, lỗi và chi phí trước khi mở rộng lô. Nếu phân vùng chênh lệch lớn, cần có cả kỳ lớn hoặc kỳ có đặc tính đặc biệt; không suy ra mọi ngày giống ngày mẫu.

### Phép tính khối lượng của ví dụ

Giả sử cho mục đích tính tay, mỗi ngày có bảy task ở phần 2, không có dynamic mapping và chưa tính retry:

~~~text
Chạy toàn bộ ba ngày:       3 × 7 = 21 task instance logic
Chạy bốn task cuối ba ngày: 3 × 4 = 12 task instance logic
Chênh lệch:                         9 task instance logic
~~~

Đây là số công việc theo kế hoạch, không phải số lần thực thi thực tế. Retry hoặc mapped task có thể làm số lần chạy tăng.

Nếu bốn bước cuối lần lượt mất 8, 2, 1, 1 phút, mỗi chuỗi ngày mất 12 phút theo giả định không chờ tài nguyên. Với ba ngày độc lập và tối đa hai run cùng lúc, một lịch lý tưởng theo hai đợt mất 24 phút. Nó chưa tính chờ nguồn, overhead, retry, tranh tài nguyên hay thời gian xuất bản chung.

Số task giảm không tự chứng minh tiết kiệm tương ứng phần trăm chi phí. Một task trích xuất nhỏ và một Spark job lớn có trọng số khác nhau. Khi so sánh, đo chi phí tính toán, lượt đọc/ghi và độ trễ sản phẩm.

### Không để hai writer công bố mù cùng phân vùng

Ngay cả khi kỳ ngày 14 nằm ngoài backfill 10–12, một yêu cầu sửa khác vẫn có thể chạm cùng phân vùng với backfill. Đầu ghi cần xác định writer nào được phép xuất bản phiên bản nào.

Một giao thức minh họa:

~~~text
Trước khi xây:
    ghi phiên bản hiện hành mà kế hoạch đã quan sát

Khi xuất bản:
    xác minh candidate và kiểm tra chất lượng
    xác minh phiên bản hiện hành chưa đổi ngoài kế hoạch
    commit phiên bản mới theo điều kiện nguyên tử

Nếu phiên bản hiện hành đã đổi:
    không ghi đè mù
    ghi xung đột và phân giải lại kế hoạch
~~~

Có thể dùng transaction, kiểm tra phiên bản hoặc điều phối quyền ghi phù hợp với kho đích. Chỉ đổi tên thư mục theo giờ hiện tại chưa tạo được quy tắc giải quyết xung đột.

Tạm dừng việc tạo lịch mới cũng không mặc nhiên dừng mọi job đã được nộp và đang chạy. Trước khi sửa một phân vùng, cần biết còn công việc nào có thể tiếp tục ghi vào đó.

## 11. Phụ thuộc giữa các ngày và ngoài DAG

Giả sử sales_daily[D] độc lập giữa các ngày khi đã có input tương ứng. Có thể xử lý các ngày theo thứ tự hoặc đồng thời trong giới hạn.

Nhưng nếu đầu ra là số dư:

~~~text
balance[D] = balance[D−1] + movements[D]
~~~

sửa ngày 10 có thể làm ngày 11, 12 và các ngày sau đổi theo. Phạm vi backfill không được dừng ở ngày 10 chỉ vì task lỗi ban đầu mang nhãn ngày 10.

Cần xác định điểm dừng hợp lệ, chẳng hạn một checkpoint đã được tái xác nhận hoặc cuối dải bị ảnh hưởng theo nghiệp vụ. Không tùy tiện chạy ngược ngày mới về ngày cũ khi phép tính cần trạng thái ngày trước.

depends_on_past hoặc cơ chế tương tự có thể hỗ trợ thứ tự thực thi, nhưng không tự chọn đúng phiên bản balance[D−1] ở tầng dữ liệu. Cần cả quan hệ thời gian lẫn tham chiếu input.

### Cập nhật downstream ngoài DAG

Sau khi công bố lại sales_daily ngày 10, các sản phẩm có thể cần cập nhật gồm:

- Tổng tuần hoặc tháng có chứa ngày 10.
- Bảng phục vụ truy vấn đã vật chất hóa.
- Cache hoặc dashboard đọc phiên bản cũ.
- Dataset dùng để huấn luyện hoặc tính đặc trưng, nếu hợp đồng yêu cầu cập nhật theo bản sửa.

Chọn downstream trong DAG daily_sales không tự mở rộng sang mọi workflow bên ngoài. Cần lineage và ánh xạ phân vùng để lập danh sách consumer bị ảnh hưởng.

Ngược lại, không chạy lại mọi consumer nếu hợp đồng của họ giữ snapshot lịch sử cố định. Phải phân biệt “luôn theo bản mới nhất” và “gắn với phiên bản đã chọn”.

Backfill cũng có thể phát thông báo dataset nhiều lần. Consumer cần nhận diện partition/output_version và giao thức cập nhật lặp an toàn; thời điểm nhận thông báo không thay ngày nghiệp vụ mà dữ liệu thuộc về.

## 12. Nghiệm thu theo từng kỳ và tiếp tục sau lỗi

Kế hoạch chạy bù nên có một sổ tiến độ riêng về mặt logic:

~~~text
partition
target_interval
selected_input_versions
code_and_config_version
selected_tasks
candidate_version
quality_report
published_version
consumer_refresh_status
decision_or_error
~~~

Sổ này có thể được lưu trong hệ metadata của nền tảng; bài không bắt buộc tạo một file hoặc công nghệ cụ thể.

Đối với mỗi kỳ, nghiệm thu ít nhất:

1. Candidate đã hoàn tất và dùng đúng input/code đã chọn.
2. Kiểm tra bắt buộc áp dụng cho chính candidate đó đã đạt.
3. Phân vùng được công bố đúng phiên bản, không lộ dữ liệu dở.
4. Các khóa nghiệp vụ, số dòng và tổng đối soát đáp ứng hợp đồng.
5. Consumer cần làm mới đã nhận đúng phiên bản.
6. Không có kỳ ngoài kế hoạch bị thay đổi.

Không chỉ kiểm tra tổng ba ngày. Một ngày bị ghi vào nhầm phân vùng có thể vẫn giữ tổng chung nhưng làm từng ngày sai.

Nếu ngày 10 và 11 đã hoàn tất, ngày 12 lỗi trước commit, lần tiếp tục có thể nhắm phần còn thiếu của ngày 12. Không cần ghi lại hai ngày đã hoàn tất chỉ để toàn lô có cùng thời điểm chạy.

Nếu lỗi sau commit nhưng trước xác nhận, trước hết xác minh commit. Tập “chưa success trong scheduler” và tập “chưa có dữ liệu được công bố” có thể khác nhau.

## 13. Các lỗi thiết lập thường gặp

| Cách làm | Vì sao có thể sai | Điều cần thay |
|---|---|---|
| Bật catchup để sửa mọi báo cáo lịch sử sai | Catchup không mô tả công thức, input mới hay phạm vi sửa chữa | Lập kế hoạch backfill theo kỳ và phiên bản |
| Chỉ clear task failed | Descendant đã thành công có thể đang giữ dữ liệu cũ | Chọn cả sản phẩm cần tái tính, kiểm tra và công bố |
| Clear cả DAG cho cả tháng | Tăng đọc nguồn và tác động ghi không cần thiết | Chọn ranh giới tái sử dụng đã xác minh |
| Dùng raw cũ vì task từng success | Raw có thể đã hết hạn hoặc không đúng schema | Kiểm tra manifest và hợp đồng hiện tại |
| Retry dùng input latest | Kết quả trôi theo cập nhật nguồn | Chốt input hoặc ghi nhận đây là lần tái tính mới |
| Ghi INSERT nối thêm vào phân vùng | Chạy lại tạo bản ghi trùng | Merge, thay phiên bản hoặc cơ chế ghi lặp an toàn |
| Bỏ qua kiểm tra để xuất bản nhanh | Không có bằng chứng candidate mới hợp lệ | Giữ quality gate cho phiên bản mới |
| Gọi task success bằng tay khi thiếu artifact | Scheduler xanh nhưng consumer không có dữ liệu | Sản xuất hoặc khôi phục artifact thật |
| Backfill dùng code cũ trên một worker | Cùng yêu cầu nhưng logic thực thi khác nhau | Chốt và xác minh môi trường/code thực tế |
| Chỉ nhìn run success | Trạng thái điều phối có thể không phản ánh đủ sản phẩm ngoài DAG | Đối chiếu manifest, commit và consumer |

Một lỗi schema mới có thể làm ranh giới tái sử dụng thay đổi. Nếu build_sales mới cần cột không tồn tại trong raw lịch sử, “chỉ chạy bốn task cuối” không còn đủ. Phải có cách bổ sung input, chuyển đổi tương thích hoặc điều chỉnh phạm vi xử lý.

Tương tự, báo cáo kiểm tra cũ chỉ có giá trị cho phiên bản dữ liệu và bộ quy tắc đã áp dụng. Nếu hợp đồng chất lượng thay đổi, cần đánh giá lại khả năng tái sử dụng bằng chứng cũ.

### Hai câu hỏi trước khi mở rộng tập chạy

- **Có thật cần tính lại bước này không?** Nếu input và output đã xác minh còn đúng, chạy lại có thể chỉ tăng chi phí và rủi ro.
- **Có sản phẩm nào sẽ trở nên cũ nếu bỏ bước này không?** Nếu có, giữ trạng thái success của nó không giúp dữ liệu mới xuất hiện.

Hai câu hỏi kéo phạm vi về đúng ranh giới dữ liệu, thay vì chọn “toàn bộ” hoặc “chỉ failed” theo thói quen.

## 14. Các phép thử cho cơ chế chạy lại

Bài không thực thi các phép thử dưới đây. Khi triển khai, chúng giúp kiểm chứng khả năng phục hồi và tính toàn vẹn của thiết kế:

| Ca | Cách gây điều kiện trong môi trường thử | Kỳ vọng |
|---|---|---|
| R1 — Lỗi trước ghi candidate | Dừng build trước khi tạo đầu ra | Chạy lại tạo được đúng candidate, không công bố dữ liệu thiếu |
| R2 — Lỗi giữa lúc ghi | Dừng sau khi có một phần candidate | Phần dở không bị đọc như hoàn tất; retry không nhân đôi |
| R3 — Mất xác nhận commit | Publish đã commit rồi ngắt phản hồi | Retry nhận ra bản đã công bố, không áp dụng lặp |
| R4 — Chỉ refresh lỗi | Giữ published_version hợp lệ, làm refresh thất bại | Chỉ cần làm mới lại bản đọc nếu hợp đồng cho phép |
| R5 — Input hết hạn | Manifest còn nhưng dữ liệu không đọc được | Không tiếp tục phần DAG bằng bằng chứng success cũ |
| R6 — Input mới xuất hiện | Nguồn có snapshot khác giữa hai lần thử | Giữ input đã chốt hoặc tạo lần tái tính mới có metadata |
| R7 — Hai writer cùng D | Tạo hai candidate rồi thử công bố xung đột | Không ghi đè mù; quyết định phiên bản được giải thích |
| R8 — Ngày đã thành công nhưng logic đổi | Yêu cầu backfill ngày cũ với code mới | Ngày đó vẫn nằm trong tập tính lại được chọn |
| R9 — Sai ngày trong lệnh | Đối chiếu tập run với ba cặp S,E | Phát hiện thừa/thiếu kỳ trước khi ghi dữ liệu |
| R10 — Consumer ngoài DAG | Công bố lại một ngày ảnh hưởng tổng tuần | Tổng tuần được cập nhật hoặc được ghi rõ giữ snapshot theo hợp đồng |

Các phép thử phải kiểm tra dữ liệu và metadata đầu ra, không chỉ trạng thái task. Với bảng có khóa nghiệp vụ, kiểm tra tính duy nhất và giá trị theo phân vùng; với tập file, kiểm tra manifest hoàn tất cùng danh sách phần dữ liệu.

Đặc biệt, “dry-run đã chạy không lỗi” chỉ là bằng chứng trong phạm vi dry-run. Nó không thay R2, R3 hoặc phép đối soát doanh thu.

## 15. Bài tập chọn phạm vi

Dùng đúng workflow ở phần 2. Mỗi câu là một ca độc lập:

1. Với yêu cầu A, raw và tỷ giá của ngày 11 còn hợp lệ. Chọn tập task phải chạy lại và nêu vì sao không chỉ chọn build_sales.
2. publish_sales đã commit nhưng refresh_dashboard thất bại. Manifest công bố và dữ liệu còn đúng. Có cần trích xuất và tính lại doanh thu không?
3. Công thức mới chỉ thay build_sales, nhưng cần ba ngày 10–12. Mọi input được tái sử dụng đều có manifest hợp lệ và đúng schema. Có bao nhiêu task instance logic nếu chạy toàn DAG, và bao nhiêu nếu chạy bốn bước cuối?
4. Công thức mới cần một cột mà raw ngày 10 không có. Có thể dùng cùng phạm vi bốn bước cuối cho mọi ngày không?
5. Chỉ ngày 10 có dữ liệu đầu vào sửa đổi, nhưng đầu ra là balance[D]=balance[D−1]+movements[D]. Vì sao phạm vi tác động có thể rộng hơn một ngày?
6. Scheduler có run mới hơn đã thành công nhưng còn hai ngày lịch sử chưa có báo cáo. Bật catchup có đủ làm kế hoạch sửa chữa cụ thể không?
7. CLI chọn logical date 10, 11, 12 cho lịch ngày UTC. Miền dữ liệu hợp nhất kết thúc ở thời điểm nào?
8. Lô lịch sử đã hoàn tất ngày 10 và 11; ngày 12 lỗi trước commit. Nên bắt đầu lần tiếp tục từ đâu?
9. Nếu chỉ dùng tùy chọn lọc failed, điều gì xảy ra với một descendant đã success nhưng phải đổi theo candidate mới?
10. Backfill tạo các bản công bố đúng nhưng tổng tháng vẫn dùng dữ liệu cũ. Kiểm tra kế hoạch ở lớp nào?

### Tự đối chiếu

1. build_sales → validate_sales → publish_sales → refresh_dashboard. Candidate mới cần kiểm tra và trở thành bản hiện hành; dashboard cũng phải theo bản mới. Giữ upstream chỉ khi artifact và bằng chứng kiểm tra của chúng thật sự tái sử dụng được.
2. Không nhất thiết. Có thể chỉ chạy lại refresh từ đúng published_version, sau khi xác minh bản công bố. Tính lại doanh thu sẽ tăng phạm vi không cần thiết.
3. Toàn DAG là 3×7=21 task instance logic. Bốn bước cuối là 3×4=12. Retry và mapping có thể làm số lần thực thi khác số logic này.
4. Không. Cần cung cấp hoặc tái tạo input đáp ứng schema cho ngày 10, hoặc có giải pháp tương thích được định nghĩa. Trạng thái success của extract cũ không bổ sung cột còn thiếu.
5. Balance ngày 11 dùng balance ngày 10, rồi tác động có thể lan tiếp. Cần xác định tập kỳ phụ thuộc và điểm dừng hợp lệ bằng hợp đồng dữ liệu.
6. Không. Phải kiểm kê run/dữ liệu từng ngày và chọn thao tác tương ứng. Catchup không thay thế danh sách kỳ, input/code và chính sách xuất bản cần sửa.
7. 2030-04-13T00:00:00Z, bị loại khỏi miền dữ liệu hợp nhất [ngày 10 00:00Z, ngày 13 00:00Z).
8. Từ phần còn thiếu của ngày 12 sau khi kiểm tra candidate dở và đầu vào. Không cần ghi lại ngày 10,11 nếu chúng đã được nghiệm thu và còn đúng.
9. Nó có thể bị bỏ qua và giữ sản phẩm cũ. Tập chọn cần dựa trên ảnh hưởng dữ liệu, không chỉ trạng thái failed.
10. Lớp phụ thuộc dataset/consumer ngoài DAG. Cần ánh xạ ngày tới tháng và quy trình cập nhật tổng tháng, hoặc ghi rõ nó gắn với snapshot cố định.

Thiết lập chạy bù tốt bắt đầu từ danh sách kỳ dữ liệu và sản phẩm cần sửa. Khi đầu vào, tập task, phiên bản đầu ra và cách công bố đã rõ, catchup, backfill hay clear một phần mới trở thành công cụ thực hiện đúng kế hoạch đó.
