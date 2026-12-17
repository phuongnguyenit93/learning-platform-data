# Phân tách mã pipeline với logic điều phối

Một task điều phối có thể chứa toàn bộ SQL, quy tắc lọc đơn hàng, cách đọc nguồn, chọn ngày xử lý và gọi ghi kết quả. Cách viết này dễ bắt đầu nhưng nhanh chóng gây khó khi cần kiểm thử công thức, chạy backfill hoặc đổi môi trường thực thi.

Phân tách tốt giúp trả lời riêng hai câu hỏi: **pipeline làm gì với dữ liệu** và **khi nào, ở đâu, theo quan hệ nào nó được thực hiện**. Bộ điều phối vẫn có vai trò quan trọng trong lịch chạy, phụ thuộc, retry và quan sát. Logic dữ liệu cần có giao diện đủ rõ để được gọi mà không phải tạo một DAG run chỉ để kiểm tra một phép tính.

Bài dùng một tình huống giả định về tổng hợp đơn hàng theo ngày. Những tên module, cấu trúc thư mục và đoạn mã là thiết kế minh họa; bài chỉ ghi nội dung tài liệu, không tạo các module đó và không thực thi mã. Ví dụ Airflow đối chiếu phiên bản 2.10.5; phần Spark đối chiếu 3.5.6, không phải khuyến nghị phiên bản mới nhất.

## 1. Phân biệt các trách nhiệm trước khi tách file

| Trách nhiệm | Câu hỏi | Ví dụ |
|---|---|---|
| Quy tắc dữ liệu | Dữ liệu nào hợp lệ và kết quả được tính thế nào? | Chỉ cộng đơn đã thanh toán, loại bản sao giống hệt |
| Quy trình xử lý một yêu cầu | Đọc phiên bản nào, tính, kiểm tra và tạo sản phẩm gì? | Đọc manifest nguồn, tạo candidate cho một khoảng |
| Tích hợp hạ tầng | Đọc/ghi hoặc nộp công việc vào hệ thống nào? | Object storage, warehouse, Spark |
| Điều phối | Công việc nào chạy trước, khi nào thử lại và chờ điều kiện gì? | Build sau khi nguồn sẵn sàng, validate trước publish |
| Vận hành và truy nguồn | Lần chạy nào tạo phiên bản nào? | Liên kết run_id, request_id, manifest và commit |

Tách file chưa đồng nghĩa tách trách nhiệm. Chuyển một hàm dài từ dag.py sang utils.py nhưng vẫn để nó gọi Airflow context, đọc Variable, tự lấy “hôm qua” và ghi vào bảng cố định thì ràng buộc với scheduler vẫn còn.

Một dấu hiệu hữu ích: phần tính toán có thể được gọi bằng dữ liệu và tham số tường minh; adapter điều phối chuyển ngữ cảnh của công cụ thành những tham số đó. Khi đổi lịch chạy, không cần sửa công thức doanh thu.

### Hướng phụ thuộc nên dễ giải thích

~~~mermaid
flowchart LR
    A["Adapter Airflow"] --> U["Xử lý một yêu cầu pipeline"]
    C["CLI hoặc tác vụ cục bộ"] --> U
    U --> R["Quy tắc biến đổi"]
    U --> I["Giao diện đọc ghi"]
    S["Adapter storage / warehouse"] --> I
~~~

Sơ đồ thể hiện ranh giới khái niệm. Khi chạy, ứng dụng được nối với một adapter đọc/ghi cụ thể. Không nhất thiết tạo framework, class hierarchy hoặc cơ chế dependency injection phức tạp; vài hàm và một đối tượng cấu hình rõ ràng có thể đủ.

Điểm cần giữ là lõi quy tắc không import DAG, task instance hoặc một hook của scheduler chỉ để biết cần tính dữ liệu nào.

## 2. Ví dụ giả định và hợp đồng biến đổi

Pipeline tạo tổng đơn đã thanh toán theo từng đồng tiền cho một ngày UTC:

~~~text
S = 2030-04-10T00:00:00Z
E = 2030-04-11T00:00:00Z
Khoảng mục tiêu = [S,E)
~~~

Dữ liệu dùng đơn vị nhỏ nhất của tiền trong ví dụ: 3000 biểu diễn 30.00. Tập minh họa chỉ có USD và EUR, đều dùng hai chữ số thập phân cho cách hiển thị ở đây. Không cộng hai đồng tiền thành một con số chung nếu chưa có quy tắc quy đổi.

| Dòng | order_id | event_at UTC | status | currency | amount_minor |
|---:|---|---|---|---|---:|
| 1 | O1 | 2030-04-10 09:00 | paid | USD | 3000 |
| 2 | O2 | 2030-04-10 10:00 | paid | EUR | 4000 |
| 3 | O3 | 2030-04-10 11:00 | paid | USD | 2000 |
| 4 | O3 | 2030-04-10 11:00 | paid | USD | 2000 |
| 5 | O4 | 2030-04-10 12:00 | cancelled | USD | 5000 |
| 6 | O5 | 2030-04-11 00:00 | paid | USD | 700 |

Hợp đồng cho bài:

- Timestamp đã được chuẩn hóa và có múi giờ.
- Chọn event_at theo S ≤ event_at < E.
- Chỉ status=paid được đưa vào tổng.
- Bản O3 giống hệt được loại trước khi tính.
- Cùng order_id nhưng khác nội dung trong snapshot đầu vào là xung đột, không tự chọn bản mới hơn.
- amount_minor là số nguyên không âm; ví dụ không xử lý hoàn tiền hoặc sửa giao dịch.
- Kết quả gồm số đơn duy nhất và tổng amount_minor theo currency.
- Đầu ra là snapshot của khoảng được giao, không phải khoản tiền để cộng thêm mỗi khi task được retry.

Kết quả tính tay:

~~~text
EUR: order_count=1, total_minor=4000
USD: order_count=2, total_minor=5000
~~~

O4 bị loại do trạng thái; O5 nằm đúng E nên thuộc kỳ tiếp theo; bản O3 lặp không làm tăng count hoặc total.

Đây là quy tắc nghiệp vụ giả định của bài. Nếu nguồn có nhiều phiên bản của một đơn hàng hợp lệ, cần hợp đồng cập nhật khác; không dùng quy tắc “cùng ID khác nội dung là lỗi” cho mọi nguồn mà không xem ngữ nghĩa.

## 3. Dấu hiệu mã điều phối đang chứa quá nhiều logic

Đoạn dưới là giả mã mô tả kiểu thiết kế khó bảo trì, không phải ví dụ để chạy:

~~~text
TASK daily_sales:
    đọc ngày hiện tại của máy rồi trừ một ngày
    đọc cấu hình toàn cục và lấy input latest
    tải toàn bộ dữ liệu vào worker scheduler
    lọc status và khử trùng bằng các biểu thức nằm ngay trong task
    tổng hợp
    INSERT nối thêm vào bảng báo cáo
    nếu có lỗi: log thông báo rồi trả success
~~~

Các vấn đề xuất hiện ở nhiều ranh giới:

| Vấn đề | Hệ quả |
|---|---|
| Ngày xử lý lấy từ đồng hồ máy | Backfill hoặc retry khác ngày chọn sai khoảng |
| Input latest không được chốt | Cùng yêu cầu có thể dùng dữ liệu khác sau retry |
| Công thức nằm trong task | Kiểm tra biến đổi bị kéo theo môi trường scheduler |
| Đầu ra ghi nối thiếu định danh | Task gọi lại có thể nhân đôi kết quả |
| Nuốt lỗi | Downstream được mở dù đầu ra chưa hợp lệ |
| Worker điều phối xử lý cả tập dữ liệu lớn | Khó tách tài nguyên và giới hạn tính toán |

Phân tách cần xử lý các hợp đồng này, không chỉ làm DAG ngắn hơn.

## 4. Viết lõi biến đổi không phụ thuộc scheduler

Đoạn Python sau minh họa lõi cho đúng tập quy tắc ở phần 2, dùng kiểu dữ liệu đã chuẩn hóa. Nó không đọc file, không gọi database và không lấy ngày hiện tại. Mã chưa được thực thi trong bài.

~~~python
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime


class InvalidSalesInput(ValueError):
    pass


@dataclass(frozen=True)
class Order:
    order_id: str
    event_at: datetime
    status: str
    currency: str
    amount_minor: int


def summarize_paid_orders(
    orders: Iterable[Order],
    *,
    interval_start: datetime,
    interval_end: datetime,
) -> list[dict]:
    if (
        interval_start.utcoffset() is None
        or interval_end.utcoffset() is None
        or interval_start >= interval_end
    ):
        raise InvalidSalesInput("Invalid aware time interval")

    seen: dict[str, Order] = {}
    totals: dict[str, tuple[int, int]] = {}

    for order in orders:
        if not order.order_id:
            raise InvalidSalesInput("Missing order_id")
        if order.event_at.utcoffset() is None:
            raise InvalidSalesInput("event_at must have a timezone")
        if order.status not in {"paid", "cancelled"}:
            raise InvalidSalesInput("Unsupported status")
        if order.currency not in {"USD", "EUR"}:
            raise InvalidSalesInput("Unsupported currency")
        if (
            isinstance(order.amount_minor, bool)
            or not isinstance(order.amount_minor, int)
            or order.amount_minor < 0
        ):
            raise InvalidSalesInput("Invalid amount_minor")

        previous = seen.get(order.order_id)
        if previous is not None:
            if previous != order:
                raise InvalidSalesInput("Conflicting order_id")
            continue

        seen[order.order_id] = order

        if not interval_start <= order.event_at < interval_end:
            continue
        if order.status != "paid":
            continue

        count, total = totals.get(order.currency, (0, 0))
        totals[order.currency] = (
            count + 1,
            total + order.amount_minor,
        )

    return [
        {
            "currency": currency,
            "order_count": count,
            "total_minor": total,
        }
        for currency, (count, total) in sorted(totals.items())
    ]
~~~

Lõi nhận một Iterable các Order; adapter đọc nguồn chịu trách nhiệm chuyển schema vật lý sang kiểu đã định. Dataclass và type hint không tự kiểm tra mọi kiểu dữ liệu lúc chạy, nên adapter vẫn cần bước parse/validation cho dữ liệu thô.

Hàm chủ động kiểm tra mọi dòng trong snapshot được cung cấp trước khi chọn dòng đóng góp vào tổng. Một xung đột ID trong snapshot không được bỏ qua chỉ vì một dòng nằm ngoài khoảng. Đây là lựa chọn của hợp đồng minh họa; nếu ứng dụng chỉ kiểm tra tập con sau lọc thì phải định nghĩa phạm vi đó khác đi.

Các thuộc tính giúp kiểm tra hàm riêng:

- S,E là tham số tường minh, nên gọi cho kỳ lịch sử không cần sửa code.
- Kết quả không phụ thuộc run_id hoặc task instance.
- Thứ tự currency được sắp xếp để đầu ra nhỏ có biểu diễn ổn định.
- Lỗi dữ liệu có loại riêng, có thể được lớp ngoài phân loại.
- Hàm trả snapshot nhỏ, không thực hiện tác động ghi.

Với đầu vào rỗng hợp lệ, hàm trả danh sách rỗng. Lớp ứng dụng phải phân biệt “snapshot hoàn tất không có đơn” với “chưa đọc được dữ liệu”; không được biến lỗi đọc nguồn thành một báo cáo doanh thu rỗng.

### Giới hạn bộ nhớ là một phần của thiết kế

seen giữ mọi ID trong tập input và totals giữ kết quả nhóm. Mã này phù hợp minh họa với tập nhỏ, không phải thuật toán khử trùng có trạng thái hữu hạn cho một luồng vô hạn.

Khi chuyển lên Spark hoặc warehouse, có thể hiện thực hóa cùng hợp đồng bằng phép toán phân tán. Không nhất thiết chạy vòng lặp Python này trên driver hoặc mang toàn bộ dữ liệu về bộ nhớ worker. Cần đối chiếu bộ ca nghiệp vụ để xác nhận hai cách hiện thực hóa có cùng ngữ nghĩa.

Tính tách biệt khỏi scheduler không đồng nghĩa không được phụ thuộc vào bộ máy dữ liệu. Một module biến đổi Spark có thể nhận DataFrame và trả DataFrame; điều cần tránh là để nó phải đọc task context để biết công thức hoặc kỳ dữ liệu.

## 5. Tạo lớp xử lý một yêu cầu có đầu vào và kết quả rõ ràng

Lõi không cần biết URI dữ liệu, nhưng pipeline thật phải đọc và ghi. Lớp ứng dụng nối các bước đó bằng một yêu cầu có cấu trúc.

~~~yaml
# Schema thiết kế của ví dụ, không phải cấu hình chuẩn của Airflow.
request_id: sales_request_001
interval:
  start: "2030-04-10T00:00:00Z"
  end_exclusive: "2030-04-11T00:00:00Z"
source_manifest: raw_orders_snapshot_v1
logic_version: sales_logic_v1
output_namespace: sales_daily_candidate
~~~

Các nhãn trên là giá trị minh họa. source_manifest phải phân giải được thành phiên bản nguồn cụ thể. logic_version phải khớp artifact code được triển khai; chỉ truyền chuỗi này không khiến máy tự tải đúng code.

Lớp xử lý có thể được mô tả bằng giả mã:

~~~text
BUILD(request, reader, writer):
    kiểm tra hợp đồng request
    phân giải source_manifest thành input bất biến hoặc snapshot xác định
    xác minh schema và khoảng dữ liệu của input
    đọc và chuẩn hóa các Order
    gọi summarize_paid_orders với S,E từ request
    kiểm tra kết quả theo hợp đồng
    ghi candidate bằng giao thức có thể xác nhận lại
    ghi manifest hoàn tất, liên kết input và logic_version
    trả tham chiếu candidate cùng metadata nhỏ
~~~

reader và writer có thể là hàm, object hoặc adapter của kho lưu trữ. Bài không yêu cầu một framework cụ thể.

| Giao diện | Điều nên nhận/trả | Điều cần được đảm bảo |
|---|---|---|
| Đọc manifest | ID hoặc tham chiếu phiên bản | Không tự đổi sang input latest giữa retry |
| Đọc dữ liệu | Manifest đã xác minh | Phân biệt dữ liệu rỗng với lỗi đọc |
| Ghi candidate | Snapshot kết quả, request và phiên bản | Không để lộ đầu ra dở như hoàn tất |
| Trả kết quả | Manifest URI/ID, phiên bản, số dòng, kiểm tra | Có thể dùng từ một máy khác |
| Công bố | Candidate cùng bằng chứng chất lượng | Commit có thể xác nhận lại, không cộng lặp |

Không biến lớp ứng dụng thành một scheduler thứ hai. Nó có thể xử lý một yêu cầu xây candidate; việc chờ nhiều workflow độc lập, xếp lịch nhiều ngày và quyết định retry giữa các task thuộc lớp điều phối.

## 6. Đặt mã theo hướng phụ thuộc, không theo tên công cụ đơn thuần

Một cấu trúc dự án minh họa:

~~~text
sales_pipeline/
    domain.py                 # Kiểu dữ liệu và quy tắc tổng hợp
    contracts.py              # Request, artifact reference và result
    application.py            # Xử lý một yêu cầu build/validate/publish
    adapters/
        object_store.py       # Đọc manifest và dữ liệu dùng chung
        warehouse.py          # Ghi/commit theo công nghệ đích
    entrypoints/
        build_cli.py          # Nhận yêu cầu từ dòng lệnh

dags/
    sales_daily.py            # Lịch, phụ thuộc, retry và adapter Airflow

tests/
    test_domain.py
    test_application.py
    test_airflow_adapter.py
~~~

Đây là sơ đồ tên file dự kiến, không phải các file đã được tạo trong bài.

application.py có thể chia nhỏ khi cần; cũng có thể giữ gọn trong một module nếu pipeline còn nhỏ. Không cần tách thành nhiều package chỉ để có một cây thư mục dài.

Các quy tắc import nên kiểm tra được:

~~~text
domain không import airflow hoặc dags
application không import task_instance hoặc DAG
adapter điều phối có thể import application
CLI có thể import cùng application
adapter storage không import DAG để lấy cấu hình nghiệp vụ
~~~

Cấu hình môi trường đi vào ở điểm lắp ghép adapter. Ví dụ tên connection hoặc danh tính dịch vụ được adapter vận hành phân giải; hàm tổng hợp không tự tìm token từ một biến toàn cục.

Một hàm có quá nhiều tham số rời cũng khó dùng. Có thể gom những tham số có cùng ý nghĩa thành request/config có schema, miễn là không giấu ngữ nghĩa trong một dictionary tùy ý không được kiểm tra.

## 7. Adapter Airflow nên chuyển ngữ cảnh thành yêu cầu

DAG cần biết S,E của lần chạy và quan hệ giữa các task. Các task wrapper gọi logic đã đóng gói, chuyển kết quả thành tham chiếu nhỏ và để lỗi được phản ánh đúng.

Mảnh minh họa sau chưa có phần triển khai storage và các hàm ứng dụng. Nó không phải một DAG có thể chạy nguyên vẹn trong môi trường chưa cài package sales_pipeline.

~~~python
from datetime import timedelta
import pendulum

from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context
from airflow.timetables.interval import CronDataIntervalTimetable


@dag(
    dag_id="sales_daily_separated",
    start_date=pendulum.datetime(2030, 4, 10, tz="UTC"),
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    catchup=False,
)
def sales_daily_separated():

    @task
    def resolve():
        from sales_pipeline.application import resolve_request

        context = get_current_context()
        return resolve_request(
            interval_start=context["data_interval_start"].isoformat(),
            interval_end=context["data_interval_end"].isoformat(),
            orchestration_run_id=context["run_id"],
        )

    @task(retries=2, retry_delay=timedelta(minutes=5))
    def build(request):
        from sales_pipeline.domain import InvalidSalesInput
        from sales_pipeline.application import build_candidate

        try:
            return build_candidate(request)
        except InvalidSalesInput as exc:
            raise AirflowFailException(str(exc)) from exc

    @task
    def validate(candidate):
        from sales_pipeline.application import validate_candidate

        return validate_candidate(candidate)

    @task
    def publish(candidate, quality_report):
        from sales_pipeline.application import publish_candidate

        return publish_candidate(candidate, quality_report)

    request = resolve()
    candidate = build(request)
    quality_report = validate(candidate)
    publish(candidate, quality_report)


sales_daily_separated()
~~~

TaskFlow cho phép định nghĩa task bằng hàm và nối chúng qua giá trị đầu ra/tham số. Ngữ cảnh thực thi có thể được lấy bên trong task bằng get_current_context. [TaskFlow Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/tutorial/taskflow.html).

AirflowFailException cho phép báo lỗi task mà không tiếp tục retry theo số lần còn lại. Trong ví dụ, adapter dùng nó cho lỗi input xác định; các lỗi khác vẫn đi ra để cơ chế task xử lý. [Lỗi đặc biệt trong task Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#special-exceptions).

### Hợp đồng của các hàm chưa triển khai trong đoạn mã

| Hàm ứng dụng | Trách nhiệm phải có |
|---|---|
| resolve_request | Chọn và lưu input manifest, tạo hoặc tìm lại yêu cầu ổn định, gắn đúng khoảng và code version |
| build_candidate | Đọc request đã xác minh, dùng logic biến đổi và trả candidate reference |
| validate_candidate | Kiểm tra đúng candidate, trả báo cáo; ném lỗi nếu quy tắc bắt buộc không đạt |
| publish_candidate | Xác minh báo cáo khớp candidate và commit đầu ra theo giao thức lặp an toàn |

Không triển khai resolve_request bằng “mỗi lần chạy lấy input latest rồi tạo ID ngẫu nhiên mới”. Khi resolve được gọi lại, yêu cầu đã chốt cần được khôi phục hoặc lần tái tính mới phải được phân biệt rõ.

validate_candidate không chỉ trả status=failed rồi kết thúc task thành công. Nếu quy tắc bắt buộc không đạt, nó phải phản ánh lỗi hoặc adapter phải chuyển kết quả đó thành trạng thái chặn publish.

publish nhận cả candidate lẫn quality_report. Cạnh task bảo đảm trình tự, còn hàm publish vẫn kiểm tra báo cáo thuộc đúng phiên bản candidate. Chỉ đặt một task kiểm tra trước task ghi không tự tạo tính toàn vẹn ở kho dữ liệu.

### Không truy cập nguồn lúc scheduler đọc DAG

Mã ở mức khai báo nên tạo task, cấu hình và cạnh. Truy vấn dữ liệu, đọc manifest và khởi tạo công việc nặng nằm trong thời điểm task thực thi.

Airflow đọc lại code định nghĩa DAG; các thao tác mạng hoặc tính toán nặng ở mức top-level làm việc parse chậm và có thể tạo tác động ngoài ý muốn. [Top-level code trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#top-level-python-code).

Import bên trong task giúp tránh kéo một số dependency nặng vào parse path, nhưng không tự sửa mọi vấn đề. Nếu module được import lại tự mở kết nối ngay khi tải, side effect đó vẫn tồn tại; nên khởi tạo client theo vòng đời thực thi rõ ràng.

## 8. Hợp đồng retry nằm ở cả hai phía

Bộ điều phối quyết định khi nào thử lại task, nhưng pipeline phải chịu được việc được gọi lại. Nếu task thử ba lần và thư viện bên trong cũng thử ba lần cho cùng một thao tác, tổng số lần gọi có thể lên tới chín khi các lần đều đi tới bước đó.

Có thể phân công:

| Lỗi hoặc tình huống | Pipeline/adapter hạ tầng | Lớp điều phối |
|---|---|---|
| Mất kết nối ngắn trong một lần đọc | Retry có giới hạn theo thư viện và timeout | Có thể thử lại task nếu vẫn thất bại |
| Input sai schema hoặc cùng ID khác nội dung | Trả lỗi có loại, giữ bằng chứng | Không retry vô ích cùng input bất biến |
| Chưa có manifest đúng kỳ | Phân biệt chưa sẵn sàng với lỗi đọc | Chờ/sensor hoặc chính sách kích hoạt phù hợp |
| Mất phản hồi sau khi ghi | Tra lại danh tính kết quả đã commit | Gọi lại cùng yêu cầu đã chốt |
| Job từ xa chưa kết thúc | Theo dõi job ID và trạng thái | Giữ task chờ hoặc điều phối bước theo dõi |

Không bắt mọi exception rồi trả None hoặc danh sách rỗng. Làm vậy có thể biến lỗi hạ tầng thành báo cáo “không có doanh thu”.

### Danh tính yêu cầu và danh tính lần thử

request_id đại diện cho yêu cầu tính toán đã được chốt; attempt_id mô tả một lần thử thực thi. Cùng yêu cầu được retry nên giữ khoảng, input và logic đã cam kết. Một yêu cầu tái tính chủ động bằng input/code mới cần danh tính hoặc phiên bản khác được quản lý.

run_id của scheduler hữu ích để truy nguồn nhưng chưa đủ làm khóa dữ liệu nghiệp vụ cho mọi trường hợp. Hai run có thể cùng nhắm một phân vùng; một run cũng có thể chứa nhiều task tạo các sản phẩm khác nhau.

Phép ghi candidate và công bố cần có giao thức rõ:

~~~text
Nếu chưa có kết quả hoàn tất cho request:
    xây và commit theo giao thức của kho dữ liệu

Nếu đã có kết quả hoàn tất khớp request:
    xác minh rồi trả lại cùng tham chiếu

Nếu cùng danh tính nhưng nội dung/hợp đồng khác:
    báo xung đột, không âm thầm ghi đè
~~~

Đây là yêu cầu ứng dụng; decorator @task không tự tạo transaction giữa Airflow metadata và kho đích. Việc tách mã cũng không tự mang lại exactly-once.

Nếu thử lại sau commit, writer phải xác nhận được đầu ra đã có mà không cộng doanh thu thêm lần nữa. Nếu đầu ra là tổng snapshot theo (khoảng, currency), cần phép thay thế/phiên bản phù hợp, không dùng phép cộng tổng cũ với tổng vừa tính lại.

## 9. Chuyển tham chiếu nhỏ qua bộ điều phối

Một task không nên trả toàn bộ tập đơn hàng để task sau nhận qua metadata scheduler. Kết quả nhỏ có thể là:

~~~json
{
  "dataset": "candidate.sales_daily",
  "request_id": "sales_request_001",
  "version": "candidate_v1",
  "manifest_ref": "shared_manifest_reference",
  "row_count": 2
}
~~~

Đây là object minh họa. row_count=2 là hai dòng nhóm currency ở kết quả của bài, không phải ba đơn đã thanh toán. Pipeline có thể ghi thêm order_count tổng hoặc báo cáo đối soát, nhưng phải đặt tên chỉ số đúng.

Trong Airflow, XCom được thiết kế cho lượng dữ liệu nhỏ; các task có thể chạy trên máy khác nhau. Truyền tham chiếu tới dữ liệu trong kho chung giúp tránh phụ thuộc vào bộ nhớ hoặc đường dẫn cục bộ của task trước. [XCom Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/xcoms.html).

Manifest nên đủ để xác nhận đầu ra nào được chỉ tới, schema gì, đã hoàn tất chưa và sinh từ input nào. Bản thân một URI không chứng minh dữ liệu còn tồn tại hoặc đúng phiên bản.

Không coi XCom là nơi lưu bền vững duy nhất cho lịch sử xuất bản. Vòng đời metadata điều phối và vòng đời sản phẩm dữ liệu có thể khác nhau; đầu ra đã công bố cần metadata truy nguồn theo yêu cầu lưu trữ của sản phẩm.

## 10. Đóng gói và chạy trong môi trường phù hợp

Một package import được trên máy scheduler chưa chắc đã có trên worker hay cluster. Cần quản lý cả code nghiệp vụ, dependency và cấu hình runtime như một artifact có phiên bản.

| Nơi chạy | Cách gọi có thể dùng | Điểm cần giữ |
|---|---|---|
| Tác vụ cục bộ hoặc CI | CLI gọi cùng application | Request tường minh, adapter thử hoặc kho thử |
| Worker Airflow | Task wrapper import package đã cài | Package/version có trên worker |
| Job container | Truyền request/manifest tới image đã chốt | Theo dõi image và output version |
| Spark cluster | Nộp ứng dụng biến đổi cùng dependency | Không đưa dữ liệu lớn về scheduler |

Spark có spark-submit để khởi chạy ứng dụng và truyền đối số ứng dụng; dependency phải được đóng gói/phân phối theo môi trường. [Nộp ứng dụng Spark 3.5.6](https://spark.apache.org/docs/3.5.6/submitting-applications.html).

Một adapter nộp Spark job cần phân biệt:

~~~text
đã gửi yêu cầu nộp
    -> có application/job ID
    -> job đang chạy
    -> job kết thúc thành công
    -> output manifest đã hoàn tất
~~~

Không đánh dấu “build xong” ngay khi chỉ nhận được job ID. Nếu task wrapper retry sau khi mất phản hồi nộp job, cần khả năng tìm lại job cho cùng yêu cầu hoặc cơ chế chống nộp trùng; tạo job mới mù có thể làm hai writer cùng ghi.

Task wrapper cũng cần xác định chuyện gì xảy ra khi timeout: job từ xa còn chạy hay đã bị hủy? Một trạng thái failed trong scheduler không tự bảo đảm mọi công việc bên ngoài đã dừng.

### Cấu hình được truyền ở đúng ranh giới

Khoảng dữ liệu, quy tắc tính và phiên bản input là một phần yêu cầu nghiệp vụ. Connection, tài nguyên tính toán và nơi lưu thường thuộc cấu hình triển khai. Tham chiếu thông tin xác thực được phân giải ở adapter chạy thực tế; không đưa bí mật vào request được log hoặc trả qua task.

Cần ghi lại phiên bản artifact thực thi. Chuỗi logic_version trong metadata không có giá trị tái lập nếu các worker thực tế chạy các package khác nhau nhưng cùng tự nhận một nhãn.

Một cách gọi CLI khái niệm có thể là:

~~~text
python -m sales_pipeline.entrypoints.build_cli --request-ref sales_request_001
~~~

Cú pháp này giả định entrypoint đã được ứng dụng triển khai; không phải lệnh có sẵn từ Airflow hoặc Python. Nó nhận cùng request như task wrapper, tránh tạo một công thức riêng chỉ dành cho backfill.

## 11. Quan hệ với SQL, dbt và đồ thị model

Phân tách không có nghĩa mọi quy tắc phải chuyển sang Python. Công thức có thể nằm trong SQL hoặc model dbt; adapter điều phối chọn tài nguyên và chờ kết quả.

dbt dùng ref để tham chiếu model và tạo quan hệ phụ thuộc trong đồ thị model. [Hàm ref của dbt](https://docs.getdbt.com/reference/dbt-jinja-functions/ref).

Nếu đã để dbt quản lý thứ tự model, hãy quyết định rõ một trong hai ranh giới:

- Orchestrator gọi một tập tài nguyên dbt đã chọn; dbt quản lý dependency bên trong tập theo khả năng của lệnh/cấu hình.
- Orchestrator hiển thị model thành task, với đồ thị được tạo từ metadata nhất quán và chính sách selection đã xác định.

Không sao chép dependency bằng tay ở nhiều nơi mà thiếu cách phát hiện lệch. Đồng thời, đồ thị model không thay thế các phụ thuộc bên ngoài như dữ liệu nguồn sẵn sàng, snapshot được chọn hay commit công bố cho consumer.

Một task bao quanh dbt cần trả trạng thái đúng và tham chiếu artifact chạy, không chỉ ghi log dòng lệnh rồi báo thành công bất kể kết quả.

## 12. Kiểm tra theo từng ranh giới

Bài không chạy kiểm thử. Khi triển khai, phân tách mã cho phép kiểm tra mỗi lớp bằng đúng bằng chứng của nó.

| Lớp kiểm tra | Đầu vào kiểm thử | Điều cần xác nhận |
|---|---|---|
| Lõi biến đổi | Order nhỏ trong bộ nhớ, S,E tường minh | Biên thời gian, lọc paid, loại trùng, nhóm currency |
| Lớp ứng dụng | Reader/writer thử có kiểm soát | Đọc đúng manifest, truyền đúng S,E, trả đúng artifact |
| Adapter storage | Kho thử với schema và giao thức thật | Đọc/ghi/commit, kết quả rỗng và lỗi kết nối |
| Adapter điều phối | Ngữ cảnh run và task được mô phỏng phù hợp | Tạo request đúng, ánh xạ lỗi, dependency |
| Tích hợp | Workflow nhỏ tới hệ thống thử | Môi trường package, vòng đời job, quality gate và xuất bản |
| Phục hồi | Lỗi tại ranh giới ghi/commit | Gọi lại không tạo tác động nghiệp vụ lặp |

Đối với lõi ở phần 4, tập ca tối thiểu có ý nghĩa:

| Ca độc lập | Kỳ vọng |
|---|---|
| Tập sáu dòng ở phần 2 | EUR count=1,total=4000; USD count=2,total=5000 |
| Thêm một bản sao giống hệt O1 | Kết quả không đổi |
| Cùng O3 nhưng amount khác | InvalidSalesInput |
| Đơn đúng S | Được chọn nếu paid và hợp lệ |
| Đơn đúng E | Không thuộc kỳ hiện tại |
| Bản cancelled hợp lệ | Không cộng vào doanh thu |
| Timestamp không có múi giờ | Báo lỗi |
| amount âm hoặc không phải số nguyên | Báo lỗi theo hợp đồng ví dụ |
| Input rỗng đã xác nhận hoàn tất | Danh sách nhóm rỗng |

Các ca perturbation phải chạy độc lập; không cộng mọi dòng gây lỗi vào cùng một tập rồi chỉ kiểm tra lỗi đầu tiên.

Kiểm tra application bằng writer thử không chứng minh transaction của warehouse thật đúng. Ngược lại, một workflow tích hợp chạy thành công một lần chưa kiểm tra hết các biên nghiệp vụ của hàm biến đổi. Mỗi kết quả kiểm tra cần nêu phạm vi của nó.

### Một bất biến hữu ích khi đổi scheduler

Nếu chỉ thay cách kích hoạt mà giữ request, input versions và logic version, kết quả nghiệp vụ phải giữ nguyên. Metadata vận hành như run_id hoặc thời điểm bắt đầu có thể thay đổi, nhưng EUR/USD totals không được đổi vì tên task hay giờ retry.

Đối với hệ tính toán phân tán, cần định nghĩa mức tương đương phù hợp kiểu dữ liệu. Ví dụ này dùng số nguyên cho tiền nên kết quả số học tường minh. Một phép tổng float lớn có thể có vấn đề thứ tự cộng; không dùng khẳng định “giống từng byte” cho mọi pipeline mà không xem hợp đồng.

## 13. Chuyển đổi một DAG đang có theo từng bước

Không cần thay toàn bộ nền tảng để có ranh giới rõ hơn. Với DAG chứa logic lớn, có thể thực hiện một chuỗi thay đổi nhỏ:

1. Ghi lại hợp đồng hiện tại: cột thời gian, khóa, filter, input và phép ghi.
2. Tách hàm tính toán nhận tham số rõ ràng; giữ nguyên ý nghĩa đã xác định.
3. Tách adapter đọc/ghi và tạo kết quả tham chiếu.
4. Cho task wrapper gọi lớp ứng dụng, chuyển ngữ cảnh thành request.
5. Thêm entrypoint khác nếu có nhu cầu chạy cục bộ/backfill, dùng cùng logic.
6. Đối chiếu kết quả trên tập đại diện trong phạm vi thử trước khi thay đường xuất bản.

Nếu trong quá trình tách phát hiện công thức cũ sai, nên ghi nhận thay đổi nghiệp vụ đó riêng trong kế hoạch và metadata. Không vừa sửa công thức vừa đổi cấu trúc mà không biết chênh lệch đầu ra đến từ đâu.

Không cần biến mọi biểu thức một dòng thành một service hoặc class. Ranh giới nên phục vụ khả năng hiểu, kiểm tra, tái sử dụng và phục hồi. Một pipeline SQL nhỏ có thể chỉ cần model SQL, một adapter gọi và request có schema.

### Đánh giá việc tách có đạt mục tiêu không

| Câu hỏi | Dấu hiệu mong muốn |
|---|---|
| Kiểm tra tổng hợp có cần khởi động Airflow không? | Không; có thể gọi lõi với dữ liệu nhỏ |
| Đổi cron có làm sửa công thức không? | Không; adapter chuyển khoảng đã chọn |
| Chạy cùng yêu cầu bằng CLI có dùng lại code không? | Có; không sao chép filter và SUM |
| Task retry có thể chọn nguồn mới âm thầm không? | Không; input được chốt hoặc tái tính được nhận diện |
| Lỗi schema có bị trả thành báo cáo rỗng không? | Không; lỗi được phân loại và phản ánh |
| Task sau có cần đọc file cục bộ của worker trước không? | Không; dùng artifact dùng chung có định danh |
| Có biết code nào tạo output nào không? | Có; metadata nối request, input, code và output |

Một DAG ngắn nhưng import module tự truy vấn nguồn lúc parse chưa đạt mục tiêu. Một package tách biệt nhưng writer vẫn INSERT cộng lặp cũng chưa giải quyết khả năng chạy lại.

## 14. Bài tập củng cố

Dùng độc lập từng câu trên tình huống của bài:

1. Hãy phân loại bốn thay đổi: chuyển lịch chạy sang 02:00, thêm trạng thái nghiệp vụ được phép, đổi bucket lưu candidate và tăng số lần retry task.
2. Với sáu dòng minh họa, vì sao không xuất một total_minor=9000 duy nhất?
3. Cùng input và S,E được gọi từ CLI thay vì Airflow. Những phần nào của kết quả được phép khác?
4. build_candidate đã ghi xong nhưng task mất kết nối trước khi nhận result. Giao diện writer cần hỗ trợ điều gì?
5. Hàm domain tự đọc Airflow Variable để lấy tỷ lệ thuế. Nó đã tách khỏi điều phối chưa?
6. Wrapper trả toàn bộ DataFrame qua XCom để task sau ghi. Ranh giới nào cần thay đổi?
7. Task nộp Spark job đã có job ID rồi báo success. Vì sao validate có thể chạy quá sớm?
8. Input rỗng và lỗi đọc nguồn đều được adapter trả []. Điều đó làm mất thông tin gì?
9. Lõi của ví dụ bị gọi với hai O3 khác amount. Chọn bản đầu tiên rồi tiếp tục có đúng hợp đồng không?
10. Đồ thị dbt đã có ref giữa model, nhưng DAG lại chép cạnh thủ công. Cần quyết định điều gì để tránh hai mô hình lệch nhau?

### Tự đối chiếu

1. Đổi lịch và retry thuộc điều phối; trạng thái được phép là quy tắc dữ liệu; bucket là cấu hình adapter lưu trữ. Đổi một phần vẫn có thể yêu cầu cập nhật contract hoặc kiểm tra tích hợp liên quan, nhưng không nên kéo sửa công thức không liên quan.
2. 9000 trộn 5000 USD minor với 4000 EUR minor. Chưa có tỷ giá hay quy tắc quy đổi; kết quả đúng giữ hai nhóm currency.
3. Metadata thực thi như run_id, attempt hoặc thời điểm có thể khác. Với cùng input versions, khoảng và logic, kết quả nghiệp vụ phải tương đương theo hợp đồng.
4. Writer cần tra lại hoặc xác nhận kết quả hoàn tất cho cùng request, rồi trả tham chiếu đó mà không tạo tác động lặp. Retry của task không tự giải quyết commit mơ hồ.
5. Chưa. Quy tắc còn phụ thuộc scheduler và cấu hình toàn cục. Truyền tham số thuế đã được chọn trong request/config có phiên bản phù hợp.
6. Task tính toán nên ghi artifact vào kho dùng chung, trả manifest/reference nhỏ. Không dùng metadata điều phối như đường vận chuyển tập dữ liệu lớn.
7. Job có thể vẫn đang chạy hoặc output chưa commit. Adapter phải theo dõi vòng đời và bằng chứng hoàn tất trước khi mở bước kiểm tra.
8. Mất khả năng phân biệt “không có đơn hợp lệ” với “không lấy được dữ liệu”. Lỗi nguồn không được chuyển thành báo cáo rỗng thành công.
9. Không. Hợp đồng của ví dụ yêu cầu báo xung đột. Nếu nguồn cho phép cập nhật đơn, phải thiết kế ngữ nghĩa version khác trước khi chọn.
10. Chọn rõ ranh giới sở hữu dependency: gọi tập dbt từ orchestrator hoặc tạo task từ metadata nhất quán. Phụ thuộc nguồn ngoài dbt và công bố sản phẩm vẫn cần được mô hình hóa riêng.

Tách mã có ý nghĩa khi một yêu cầu dữ liệu được biểu diễn rõ và cùng logic có thể được gọi từ nhiều điểm vào. Bộ điều phối quản lý lúc chạy và quan hệ công việc; pipeline giữ quy tắc, dữ liệu và giao thức tạo kết quả có thể kiểm tra, truy nguồn và chạy lại.
