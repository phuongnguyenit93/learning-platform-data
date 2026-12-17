# Dựng ứng dụng mẫu và tải lặp có kiểm soát để tái hiện từng sự cố, lưu cấu hình cùng số liệu trước khi sửa

> **Trọng tâm bài học:** Dựng hồ sơ chẩn đoán sự cố ứng dụng Python thông thường bằng sáu sự kiện nghiệp vụ tĩnh, hàm thuần và thời gian ảo; lưu cấu hình cùng số liệu trước khi đề xuất sửa. **Nguyên tắc cốt lõi:** Giữ nguyên dữ kiện và trạng thái ban đầu, chỉ đổi một yếu tố cho mỗi giả thuyết, rồi đọc kết quả đúng, tỷ lệ hoàn thành và vòng đời dữ liệu cùng với độ trễ.

## Mục tiêu học tập

Sau bài học, người học cần làm được:

- Xác định phần nghiệp vụ nhỏ đủ để minh họa một triệu chứng, với kết quả đúng được biết trước.
- Phân biệt đầu vào cố định, cấu hình có hiệu lực, trạng thái ban đầu và dữ liệu quan sát.
- Lập baseline, tức hồ sơ đối chiếu ban đầu, trước khi đề xuất sửa.
- Đọc cả độ trễ, tỷ lệ hoàn thành, tính đúng đắn và trạng thái giữ lại thay vì chỉ nhìn một con số.
- Mô tả được giới hạn của bằng chứng và điều kiện chấp nhận một thay đổi.

## Từ triệu chứng đến một hồ sơ có thể đối chiếu

Một ứng dụng Python có thể trả đúng kết quả nhưng xử lý chậm hơn sau một thay đổi; có thể kết thúc sớm vì cấu hình thời hạn không phù hợp; hoặc giữ lại dữ liệu trung gian ngoài vòng đời cần thiết. Nếu sửa ngay rồi mới tìm số liệu cũ, người xử lý mất điểm đối chiếu để biết điều gì thực sự thay đổi.

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python: tách nghiệp vụ khỏi lớp giao tiếp, cố định đầu vào và cấu hình, ghi lại bằng chứng, rồi chỉ thay một yếu tố cho mỗi giả thuyết. Cách tổ chức này hữu ích cho công cụ dòng lệnh, dịch vụ web và tác vụ nền. Các ví dụ chỉ xét sự cố ứng dụng thông thường, không xét sự cố an ninh.

**Giới hạn của bài:** “tải lặp có kiểm soát” ở đây là dùng lại **đúng sáu sự kiện nghiệp vụ tĩnh**, theo thứ tự, trong một mô hình thời gian ảo. Không tạo lưu lượng thật, không khởi động hay gọi bất kỳ dịch vụ cục bộ hoặc bên ngoài nào, không có đích mạng, tiến trình nền, công cụ tạo tải hay thử sức chịu đựng. Các đoạn Python chỉ mô tả hàm thuần trong bộ nhớ để đọc và suy luận; bài không yêu cầu thực thi ví dụ. Mọi cấu hình, bản ghi và số liệu dưới đây đều là **dữ liệu mô phỏng**, không phải kết quả đo hệ thống.

## 1. Chọn ứng dụng mẫu đủ nhỏ và có hợp đồng rõ ràng

Ứng dụng mẫu là bộ tính báo giá nội bộ. Mỗi sự kiện đại diện cho một phiếu gồm một đến ba dòng hàng; mỗi dòng có giá giả định 100.000 VND. Ứng dụng xác định tổng tiền, rồi trả kết quả hoặc trạng thái vượt ngân sách thời gian ảo.

```text
Sáu phiếu tĩnh
    -> nghiệp vụ tính báo giá
       -> mô hình tra cứu dữ liệu trong bộ nhớ
       -> mô hình vòng đời dữ liệu trung gian
    -> sáu bản ghi quan sát
    -> bảng tổng hợp và nhận định
```

Sơ đồ dưới tổ chức việc **đọc và suy luận trên dữ liệu tĩnh**, không biểu diễn một lần chạy dịch vụ:

```mermaid
flowchart TD
    A["Chốt hợp đồng báo giá và sáu phiếu tĩnh"] --> B["Lưu cấu hình và trạng thái đầu của BASE"]
    B --> C["Tính tay sáu bản ghi tuần tự theo công thức"]
    C --> D["Tổng hợp độ trễ, kết quả và vòng đời dữ liệu"]
    D --> E["Chọn một hồ sơ khác đúng một giá trị cấu hình"]
    E --> F["Đối chiếu từng phiếu và nêu giả thuyết"]
    F --> G["Ghi đề xuất sửa và dự đoán trước"]
    G --> H{"Hồ sơ đủ điều kiện đối chiếu?"}
    H -->|"Có"| I["Đánh giá theo tiêu chí và nêu giới hạn mô hình"]
    H -->|"Không"| J["Bổ sung bằng chứng tĩnh, chưa kết luận"]
    J --> B
```

Không cần dựng HTTP, hàng đợi hay cơ sở dữ liệu để học cách kiểm soát biến. Trong ứng dụng thật, lớp giao tiếp CLI, WSGI hoặc ASGI có thể gọi cùng một dịch vụ nghiệp vụ. Mô hình này chỉ giữ hợp đồng nghiệp vụ và vài yếu tố cấu hình để người đọc theo dõi nguyên nhân. Nó không mô tả hành vi của các máy chủ đó.

### 1.1. Tập sự kiện đóng băng

Mã bộ sự kiện là `quotes-six-v1`. Mỗi phiếu có mã riêng; hai nhóm ba phiếu có cùng cơ cấu số dòng nhưng không phải cùng một phiếu gửi lại.

| Thứ tự | Mã phiếu | Số dòng hàng | Tổng tiền đúng nếu hoàn thành, VND |
|---:|---|---:|---:|
| 1 | `ord-01` | 1 | 100.000 |
| 2 | `ord-02` | 2 | 200.000 |
| 3 | `ord-03` | 3 | 300.000 |
| 4 | `ord-04` | 1 | 100.000 |
| 5 | `ord-05` | 2 | 200.000 |
| 6 | `ord-06` | 3 | 300.000 |

Đây là khối lượng nghiệp vụ nhỏ, bình thường và cố định: sáu phiếu, tổng cộng 12 dòng hàng. Không thêm sự kiện, không nhân bản bộ sự kiện để làm hệ thống chậm đi. Việc lặp ở bài này là **đối chiếu lại cùng bộ dữ kiện** trong các hồ sơ độc lập.

Hợp đồng của baseline:

1. Có đúng một bản ghi cho mỗi mã phiếu, giữ nguyên thứ tự.
2. Cả sáu phiếu hoàn thành và có tổng tiền bằng bảng trên.
3. Tổng cộng các báo giá là 1.200.000 VND. Đây là phép kiểm tra dữ liệu, không phải doanh thu đã ghi nhận.
4. Không giữ dữ liệu trung gian của phiếu sau khi hoàn thành.
5. Không có thử lại, xử lý song song, tác dụng phụ ghi dữ liệu hay phụ thuộc bên ngoài.

### 1.2. Những gì được cố định và những gì được thay đổi

| Nhóm | Giữ cố định trong mọi hồ sơ |
|---|---|
| Nghiệp vụ | Giá 100.000 VND/dòng, cùng quy tắc tổng tiền |
| Dữ liệu | Sáu phiếu của `quotes-six-v1`, đúng thứ tự |
| Mô hình | Phiên bản quy tắc `quote-model-v1` |
| Cách xử lý | Tuần tự, một phiếu kết thúc rồi mới bắt đầu phiếu tiếp theo |
| Trạng thái ban đầu | Đồng hồ ảo bằng 0, số đơn vị giữ lại bằng 0 |
| Quan sát | Cùng các trường, đơn vị và quy tắc tổng hợp |

Chỉ ba giá trị cấu hình được dùng để tạo các tình huống độc lập: cách tra cứu, ngân sách thời gian ảo và chính sách giữ lịch sử. Mỗi tình huống chỉ khác baseline ở **một** giá trị. Không cộng dồn lỗi của tình huống trước sang tình huống sau.

## 2. Định nghĩa thời gian và trạng thái trước khi đọc số liệu

Không có đồng hồ thật trong ví dụ. Chi phí của một phiếu được **quy ước** bằng công thức:

```text
planned_ms = 8 + 2 × số_dòng + 4 × planned_lookups
elapsed_ms = min(planned_ms, budget_ms)
status = ok nếu planned_ms <= budget_ms, ngược lại budget_exceeded
end_virtual_ms = start_virtual_ms + elapsed_ms
start của phiếu kế tiếp = end của phiếu hiện tại
```

Ý nghĩa các thành phần:

- `8 ms` là chi phí nền giả định cho một phiếu.
- `2 ms/dòng` là chi phí nghiệp vụ giả định.
- `4 ms/đơn vị tra cứu` là chi phí giả định cho kế hoạch truy xuất dữ liệu.
- Chế độ `batch` có `planned_lookups = 1` cho mỗi phiếu; `per_item` có giá trị bằng số dòng của phiếu.
- `budget_ms` là giới hạn **của mô hình**. Khi vượt giới hạn, mô hình kết thúc phiếu tại giới hạn và không trả tổng tiền.

`planned_lookups` đếm thao tác **được lên kế hoạch**, không chứng minh đã có từng ấy truy vấn hoàn thành. `planned_ms` là chi phí đầy đủ theo công thức ngay cả khi phiếu bị cắt tại ngân sách. Hai trường này giúp giải thích mô hình, nhưng không phải những số liệu tự nhiên có sẵn trong mọi ứng dụng thật.

`retained_units` đếm số dòng hàng mà chính sách giả định giữ trong lịch sử. Mô hình chỉ cộng một số nguyên, không tạo bộ đệm dữ liệu tương ứng. Đơn vị này không phải byte, MB, RSS hay lượng bộ nhớ Python đã cấp phát.

> Các con số chi phí do bài học đặt ra để có thể tính tay. Chúng không xuất phát từ benchmark Python, từ hệ quản trị cơ sở dữ liệu hoặc từ máy chủ WSGI/ASGI nào.

## 3. Đóng băng cấu hình trước khi sửa

Tên hồ sơ baseline là `BASE`. Nội dung cấu hình mô phỏng cần lưu cùng số liệu, thay vì chỉ ghi “dùng cấu hình mặc định”:

```yaml
evidence_id: BASE
evidence_kind: simulated
execution: not_performed
model_revision: quote-model-v1
workload_id: quotes-six-v1
runtime_target: CPython 3.13
runtime_observed: not_measured
dependencies: standard-library-only
initial_state:
  virtual_ms: 0
  retained_units: 0
processing:
  order: sequential
  events: 6
  retries: 0
effective_config:
  lookup_mode: batch
  budget_ms: 50
  keep_history: false
config_source: fixed-values-in-lesson
```

`runtime_target` nêu phiên bản dùng để đọc cú pháp; nó không xác nhận đã kiểm tra một trình thông dịch cụ thể. Trong bài, cấu hình có hiệu lực được cung cấp trực tiếp bằng các giá trị cố định, không đọc từ biến môi trường hay tập tin ngoài.

Trong hồ sơ của một sự cố thực, “cấu hình có hiệu lực” là giá trị ứng dụng thực sự dùng sau các bước nạp và ghi đè. Ví dụ, tập tin mặc định ghi một giá trị nhưng tham số khởi động đã ghi đè nó thì cần lưu giá trị sau ghi đè và nguồn tương ứng. Khi chưa biết, ghi **chưa xác minh**, không dùng giá trị dự định để thay cho giá trị quan sát.

Hồ sơ cấu hình còn cần định danh bản phát hành, phiên bản Python, bộ phụ thuộc đã khóa và các thông tin môi trường liên quan tới giả thuyết. Không cần thu thập mọi thứ trên máy. Không đưa thông tin xác thực, nội dung khách hàng hoặc toàn bộ môi trường vào hồ sơ; ví dụ này chỉ dùng mã phiếu và dữ liệu giả.

### Ma trận tình huống mô phỏng

| Hồ sơ | `lookup_mode` | `budget_ms` | `keep_history` | Khác biệt duy nhất so với `BASE` |
|---|---|---:|---|---|
| `BASE` | `batch` | 50 | `false` | Không có |
| `LOOKUP` | `per_item` | 50 | `false` | Tra cứu theo từng dòng |
| `DEADLINE` | `batch` | 15 | `false` | Ngân sách ngắn hơn |
| `HISTORY` | `batch` | 50 | `true` | Giữ lịch sử sau phiếu |

Mỗi hàng là một hồ sơ độc lập, bắt đầu lại từ trạng thái 0. Các tên hồ sơ là nhãn của mô hình, không phải lịch sử những lần đã thực thi.

## 4. Sản phẩm mẫu: bộ báo giá thuần Python và hồ sơ đối chiếu

**Kịch bản đầu-cuối:** Nhóm phát triển cần giải thích vì sao hồ sơ `LOOKUP` chậm hơn `BASE` dù báo giá vẫn đúng. Đầu vào là `quotes-six-v1`, giá 100.000 VND/dòng, trạng thái đầu bằng 0 và hai cấu hình ở ma trận mục 3. Sản phẩm hoàn chỉnh gồm định nghĩa hàm dưới đây, sáu bản ghi baseline ở mục 5, bảng đối chiếu mục 7 và phiếu đề xuất sửa có tiêu chí ở mục 8. Chuỗi này đi từ hợp đồng đến bằng chứng, nhận định và dự đoán sau sửa; không có kết quả thực thi hay xác nhận phát hành.

Đoạn mã sau là **định nghĩa minh họa, không có lời gọi thực thi**. Hàm chỉ nhận một trong bốn tên hồ sơ, xử lý đúng sáu phần tử hằng và trả về các giá trị mô phỏng. Nó không chờ thật, không mở tập tin, không dùng mạng, không tạo luồng và không gọi dịch vụ.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    lookup_mode: str
    budget_ms: int
    keep_history: bool


@dataclass(frozen=True)
class Observation:
    evidence_id: str
    order_id: str
    item_count: int
    start_virtual_ms: int
    end_virtual_ms: int
    planned_ms: int
    elapsed_ms: int
    status: str
    planned_lookups: int
    total_vnd: int | None
    retained_units: int


def model(case: str) -> tuple[Observation, ...]:
    """Mô hình sáu phiếu với thời gian ảo; không thực hiện I/O."""
    configs = {
        "BASE": Config("batch", 50, False),
        "LOOKUP": Config("per_item", 50, False),
        "DEADLINE": Config("batch", 15, False),
        "HISTORY": Config("batch", 50, True),
    }
    if case not in configs:
        raise ValueError("Chỉ có bốn hồ sơ mô phỏng cố định")
    cfg = configs[case]
    events = (
        ("ord-01", 1),
        ("ord-02", 2),
        ("ord-03", 3),
        ("ord-04", 1),
        ("ord-05", 2),
        ("ord-06", 3),
    )
    clock_ms = 0
    retained_units = 0
    rows: list[Observation] = []

    for order_id, item_count in events:
        lookups = 1 if cfg.lookup_mode == "batch" else item_count
        planned_ms = 8 + 2 * item_count + 4 * lookups
        elapsed_ms = min(planned_ms, cfg.budget_ms)
        completed = planned_ms <= cfg.budget_ms
        if completed and cfg.keep_history:
            retained_units += item_count
        rows.append(
            Observation(
                evidence_id=case,
                order_id=order_id,
                item_count=item_count,
                start_virtual_ms=clock_ms,
                end_virtual_ms=clock_ms + elapsed_ms,
                planned_ms=planned_ms,
                elapsed_ms=elapsed_ms,
                status="ok" if completed else "budget_exceeded",
                planned_lookups=lookups,
                total_vnd=item_count * 100_000 if completed else None,
                retained_units=retained_units,
            )
        )
        clock_ms += elapsed_ms

    return tuple(rows)
```

Cấu hình và quan sát dùng `dataclass` để biểu diễn các trường rõ ràng. `frozen=True` chặn cách gán thông thường vào trường sau khi tạo; nó không phải cơ chế bất biến sâu cho mọi đối tượng Python. Trong ví dụ, các trường chỉ chứa số, chuỗi, boolean hoặc `None`. Tài liệu chính thức giải thích cả mã được sinh bởi `dataclass` và giới hạn của chế độ frozen. [Python: dataclasses](https://docs.python.org/3.13/library/dataclasses.html)

Những lựa chọn thiết kế cần chú ý:

- Trạng thái đồng hồ và bộ đếm chỉ nằm trong hàm, không nằm ở biến toàn cục có thể mang giá trị từ hồ sơ cũ.
- Bộ sự kiện được định nghĩa cố định; không có tham số tăng số phiếu hay tăng tốc độ gửi.
- Danh sách `rows` có đúng sáu phần tử. Nó là sản phẩm quan sát, không phải bộ đệm lịch sử của ứng dụng giả định.
- Không sinh ngoại lệ Python để giả lập quá thời gian. `budget_exceeded` là một trạng thái nghiệp vụ trong mô hình, không phải bằng chứng một `TimeoutError` đã xảy ra.
- `None` ở tổng tiền có nghĩa là không có báo giá hoàn thành; không được đổi thành 0 VND vì hai ý nghĩa khác nhau.

**Nhánh ngoại lệ và biên của sản phẩm mẫu:** Nếu tên hồ sơ không thuộc bốn khóa cố định, hàm từ chối bằng `ValueError` trước vòng xử lý; không diễn giải lỗi nhập nhãn thành một phiếu nghiệp vụ thất bại. Với hồ sơ hợp lệ `DEADLINE`, các phiếu vượt ngân sách vẫn có bản ghi nhưng `total_vnd=None`, nên phần tổng hợp phải phân biệt thiếu báo giá với báo giá 0 VND. Theo điều kiện `planned_ms <= budget_ms`, bằng đúng ngân sách được coi là hoàn thành; đây là quy tắc của công thức, không phải bảo đảm về thời hạn dịch vụ thật.

## 5. Lập baseline từ từng phiếu, rồi mới tổng hợp

Bảng sau được **tính tay theo mô hình `BASE`**, không phải đầu ra đã chạy. Mọi giá trị thời gian đều là ms ảo; `planned_lookups` bằng 1 và `retained_units` bằng 0 ở cả sáu hàng.

| Phiếu | Dòng hàng | Bắt đầu ảo | Kết thúc ảo | `elapsed_ms` | Trạng thái | Tổng tiền, VND |
|---|---:|---:|---:|---:|---|---:|
| `ord-01` | 1 | 0 | 14 | 14 | `ok` | 100.000 |
| `ord-02` | 2 | 14 | 30 | 16 | `ok` | 200.000 |
| `ord-03` | 3 | 30 | 48 | 18 | `ok` | 300.000 |
| `ord-04` | 1 | 48 | 62 | 14 | `ok` | 100.000 |
| `ord-05` | 2 | 62 | 78 | 16 | `ok` | 200.000 |
| `ord-06` | 3 | 78 | 96 | 18 | `ok` | 300.000 |

Với phiếu ba dòng, phép tính là `8 + 2 × 3 + 4 × 1 = 18 ms ảo`. Tổng thời gian tuần tự là `14 + 16 + 18 + 14 + 16 + 18 = 96 ms ảo`.

### 5.1. Quy ước tổng hợp phải đi cùng báo cáo

Bài dùng các quy tắc sau:

- `completed_count`: số hàng có trạng thái `ok`.
- `failure_ratio`: số hàng `budget_exceeded` chia cho **tổng sáu phiếu**.
- `mean_elapsed_ms`: tổng `elapsed_ms` chia cho sáu, bao gồm cả phiếu không hoàn thành.
- `p95_elapsed_ms`: sắp xếp sáu độ trễ tăng dần rồi chọn phần tử ở vị trí `ceil(0,95 × 6) = 6`, đếm từ 1. Đây là quy tắc **nearest-rank** của bài.
- `retained_end`: `retained_units` của hàng cuối, cùng đơn vị logic đã định nghĩa.
- `correct_completed_count`: số phiếu hoàn thành có tổng tiền đúng với bảng đầu vào; cần đọc kèm số phiếu đã hoàn thành.

Các hàm như `statistics.mean()` và `statistics.quantiles()` có ý nghĩa, tham số và quy tắc riêng; không được giả định kết quả phân vị của mọi thư viện đều giống nearest-rank ở trên. Tài liệu Python mô tả trung bình số học và các phương pháp phân vị của thư viện chuẩn. [Python: statistics](https://docs.python.org/3.13/library/statistics.html)

Với chỉ sáu phiếu, p95 nearest-rank trùng giá trị lớn nhất. Nó giúp kiểm tra tính nhất quán của ví dụ, **không** ước lượng đáng tin cậy phần đuôi độ trễ của vận hành thực tế. Không suy ra công suất phục vụ từ `6 / 0,096`: thời gian ở đây chỉ là biến cộng dồn trong công thức.

### 5.2. Một bản ghi có đủ ngữ cảnh

Bản ghi dưới đây cũng là dữ liệu mô phỏng được viết sẵn cho `ord-03` của baseline:

```json
{
  "evidence_kind": "simulated",
  "evidence_id": "BASE",
  "model_revision": "quote-model-v1",
  "workload_id": "quotes-six-v1",
  "event": "quote_finished",
  "order_id": "ord-03",
  "item_count": 3,
  "start_virtual_ms": 30,
  "end_virtual_ms": 48,
  "planned_ms": 18,
  "elapsed_ms": 18,
  "status": "ok",
  "planned_lookups": 1,
  "total_vnd": 300000,
  "retained_units": 0
}
```

Trong ứng dụng thật, thư viện `logging` cho phép gắn trường ngữ cảnh qua `extra` và thông tin ngoại lệ qua `exc_info`. Các khóa bổ sung không được trùng trường dành sẵn của `LogRecord`; nếu formatter yêu cầu một trường thì các bản ghi đi qua formatter đó cần cung cấp trường tương ứng. Bài chỉ dùng bản ghi tĩnh, không cấu hình nơi gửi log hoặc phát sinh log thực. [Python: logging](https://docs.python.org/3.13/library/logging.html)

## 6. Đọc ba tình huống độc lập

### 6.1. `LOOKUP`: thao tác lặp theo số dòng

Chỉ đổi `lookup_mode` từ `batch` sang `per_item`. Với một, hai, ba dòng, số thao tác dự kiến lần lượt là một, hai, ba. Chi phí tương ứng:

```text
1 dòng: 8 + 2 × 1 + 4 × 1 = 14 ms ảo
2 dòng: 8 + 2 × 2 + 4 × 2 = 20 ms ảo
3 dòng: 8 + 2 × 3 + 4 × 3 = 26 ms ảo
```

Độ trễ theo thứ tự sáu phiếu là `14, 20, 26, 14, 20, 26`. Tất cả đều dưới ngân sách 50 ms ảo, vì vậy vẫn hoàn thành và có tổng tiền đúng.

- **Triệu chứng mô phỏng:** phiếu nhiều dòng chậm hơn tương đối rõ; trung bình tăng từ 16 lên 20 ms ảo.
- **Bằng chứng phân biệt:** tổng thao tác dự kiến tăng từ 6 lên 12; dữ liệu, công thức nghiệp vụ và ngân sách giữ nguyên.
- **Giả thuyết trong mô hình:** thay đổi cách truy xuất làm lặp chi phí theo từng dòng.
- **Giới hạn:** không có trace cơ sở dữ liệu; chưa thể kết luận một ứng dụng thật có truy vấn N+1 hay thiếu chỉ mục từ bảng này.

Đề xuất sửa trong phạm vi mô hình là đưa `lookup_mode` về `batch`, không tăng ngân sách hoặc thay bộ dữ liệu cùng lúc. Kết quả dự đoán sau thay đổi là trở về dãy `14, 16, 18, 14, 16, 18`. Đây là dự đoán theo công thức, chưa phải xác nhận một bản sửa đã được triển khai.

### 6.2. `DEADLINE`: cấu hình thời hạn làm mất kết quả

Chỉ đổi `budget_ms` từ 50 xuống 15. Chi phí đầy đủ vẫn là `14, 16, 18, 14, 16, 18`, nhưng thời lượng được ghi nhận bị giới hạn thành `14, 15, 15, 14, 15, 15`.

| Phiếu | Chi phí đầy đủ ảo | Thời lượng ghi nhận ảo | Trạng thái | Tổng tiền, VND |
|---|---:|---:|---|---:|
| `ord-01` | 14 | 14 | `ok` | 100.000 |
| `ord-02` | 16 | 15 | `budget_exceeded` | Không có |
| `ord-03` | 18 | 15 | `budget_exceeded` | Không có |
| `ord-04` | 14 | 14 | `ok` | 100.000 |
| `ord-05` | 16 | 15 | `budget_exceeded` | Không có |
| `ord-06` | 18 | 15 | `budget_exceeded` | Không có |

- **Triệu chứng mô phỏng:** chỉ hai trên sáu phiếu có báo giá; bốn phiếu bị kết thúc tại giới hạn.
- **Bằng chứng phân biệt:** cấu hình ngân sách 15 ms ảo thấp hơn chi phí của phiếu hai và ba dòng; không có thay đổi số thao tác dự kiến.
- **Bẫy đọc số liệu:** trung bình `88 / 6 ≈ 14,67 ms ảo` thấp hơn baseline 16, nhưng tỷ lệ không hoàn thành lại là `4 / 6 ≈ 66,7%`. Không thể gọi đây là cải thiện.
- **Giới hạn:** quy tắc cắt thời gian chỉ là định nghĩa của mô hình. Thời hạn thực ở lớp ứng dụng, giao thức, proxy hoặc driver có thể có ngữ nghĩa khác nhau, nhất là về hủy việc đang làm.

Đề xuất trong mô hình là khôi phục giá trị baseline đã biết, đồng thời giữ cách tra cứu không đổi. Không rút ra lời khuyên tăng mọi timeout của một hệ thống thật. Nếu muốn có giá trị cấu hình mới, cần có yêu cầu nghiệp vụ và bằng chứng phù hợp, thay vì chọn một con số chỉ để biểu đồ trông đẹp.

### 6.3. `HISTORY`: giữ dữ liệu vượt vòng đời cần thiết

Chỉ đổi `keep_history` thành `true`. Độ trễ và tổng tiền không đổi trong mô hình này. Số đơn vị logic giữ lại sau từng phiếu là:

```text
Phiếu:            ord-01  ord-02  ord-03  ord-04  ord-05  ord-06
retained_units:        1       3       6       7       9      12
```

- **Triệu chứng mô phỏng:** các phiếu đã hoàn thành nhưng bộ đếm dữ liệu được giữ không trở về 0.
- **Bằng chứng phân biệt:** cùng sáu phiếu, cùng độ trễ, cùng kết quả; chỉ chính sách vòng đời thay đổi.
- **Giả thuyết trong mô hình:** lịch sử trung gian bị giữ sau khi không còn cần thiết theo hợp đồng baseline.
- **Giới hạn:** 12 đơn vị logic không chứng minh có 12 đối tượng Python, không chuyển đổi được sang MB và chưa chứng minh rò rỉ bộ nhớ của một tiến trình.

Đề xuất trong mô hình là bỏ giữ lịch sử khi nghiệp vụ không yêu cầu. Nếu một ứng dụng thật cần lịch sử, phải xác định rõ nơi lưu, thời hạn và giới hạn giữ, thay vì áp dụng tùy tiện chính sách của ví dụ.

Về công cụ quan sát, `tracemalloc` theo dõi các khối bộ nhớ do Python cấp phát và có thể so sánh snapshot để xem thay đổi theo vị trí cấp phát. Nó không đồng nghĩa với phép đo toàn bộ RSS của tiến trình. Bài này không tạo snapshot thật và không dùng công cụ đó để tái hiện tăng bộ nhớ. [Python: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html)

## 7. Đối chiếu số liệu mà không xóa mất triệu chứng

Toàn bộ bảng dưới là **kết quả tính tay mô phỏng**, không phải số đo thực nghiệm. “Đúng/hoàn thành” so sánh với tổng tiền của từng phiếu ở mục 1.

| Hồ sơ | Hoàn thành/tổng | Đúng/hoàn thành | Trung bình ms ảo | p95 ms ảo | Tổng thao tác dự kiến | Đơn vị giữ cuối |
|---|---|---|---:|---:|---:|---:|
| `BASE` | 6/6 | 6/6 | 16 | 18 | 6 | 0 |
| `LOOKUP` | 6/6 | 6/6 | 20 | 26 | 12 | 0 |
| `DEADLINE` | 2/6 | 2/2 | 14,67 | 15 | 6 | 0 |
| `HISTORY` | 6/6 | 6/6 | 16 | 18 | 6 | 12 |

Không để ô “2/2 đúng” che khuất bốn phiếu không hoàn thành ở `DEADLINE`. Không để độ trễ giống baseline che khuất vấn đề vòng đời ở `HISTORY`. Cũng không dùng tổng thao tác **dự kiến** của `DEADLINE` làm số truy vấn đã hoàn thành.

Một hồ sơ sự cố nên giữ ba lớp thông tin:

1. **Bản ghi từng phiếu:** dùng để truy ra phiếu nào lệch và lệch ở bước nào.
2. **Bảng tổng hợp:** dùng để nhìn cơ cấu kết quả và so sánh các hồ sơ cùng điều kiện.
3. **Nhận định:** nêu điều bảng chứng minh được, giả thuyết còn lại và điều chưa đo.

Trước khi thay đổi bất kỳ cấu hình nào, gắn cấu hình cùng bảng đầu vào và bản ghi với một `evidence_id` ổn định. Không ghi đè bằng chứng “trước sửa” bằng số liệu “sau sửa”. Trong bài này, các cấu phần đã được trình bày ngay trong tài liệu; không có tập tin bằng chứng hay kết quả chạy nào được sinh thêm.

## 8. Quy trình lưu hồ sơ và đề xuất sửa có kiểm soát

### Bước 1: Viết triệu chứng theo dữ kiện

Thay vì “ứng dụng bị chậm”, viết: “Trong hồ sơ mô phỏng `LOOKUP`, phiếu ba dòng có thời lượng 26 ms ảo so với 18 ms ảo ở `BASE`; cả hai hoàn thành và cùng tổng tiền.” Câu này chỉ rõ đối tượng, đơn vị, điểm đối chiếu và tính đúng đắn.

### Bước 2: Kiểm tra hồ sơ trước sửa đã đủ chưa

Hồ sơ cần bao gồm:

- Nhãn mô phỏng hoặc đo thực tế, không trộn lẫn hai loại.
- Bản sửa đổi ứng dụng/mô hình và định danh bộ dữ liệu.
- Cấu hình có hiệu lực và nguồn của từng khác biệt liên quan.
- Trạng thái ban đầu, thứ tự xử lý, số sự kiện và đơn vị.
- Dữ liệu từng sự kiện, công thức tổng hợp và kết quả tổng hợp.
- Triệu chứng, giả thuyết, điều chưa biết và thay đổi dự định.

Có đủ số liệu nhưng thiếu cấu hình thì chưa tái lập được điều kiện. Có cấu hình nhưng thiếu bản ghi từng phiếu thì khó giải thích vì sao trung bình đổi.

### Bước 3: Chỉ định một thay đổi và dự đoán trước

Ví dụ phiếu đề xuất cho `LOOKUP`:

```yaml
evidence_kind: simulated
before_id: LOOKUP
reference_id: BASE
workload_id: quotes-six-v1
hypothesis: repeated-lookup-cost-per-item
proposed_change:
  field: lookup_mode
  from: per_item
  to: batch
unchanged:
  budget_ms: 50
  keep_history: false
  initial_virtual_ms: 0
  initial_retained_units: 0
prediction:
  completed_count: 6
  correct_completed_count: 6
  mean_elapsed_virtual_ms: 16
  p95_elapsed_virtual_ms: 18
  planned_lookup_total: 6
  retained_end_units: 0
verification_state: predicted-only-not-executed
```

Đây là đề xuất và dự đoán, chưa phải một bản sửa đã được kiểm chứng. Việc ghi dự đoán trước giúp tránh chọn lời giải thích sau khi đã nhìn kết quả.

### Bước 4: Đặt tiêu chí chấp nhận và tiêu chí bác bỏ

Trong phạm vi suy luận mô hình:

- Tiêu chí chấp nhận cho thay đổi `LOOKUP` là trở về đúng các dự đoán trong phiếu trên với cùng sáu phiếu.
- Nếu tổng tiền sai, không chấp nhận dù thời gian giảm.
- Nếu số sự kiện khác sáu, trạng thái không bắt đầu từ 0 hoặc nhiều cấu hình cùng đổi, phép đối chiếu không hợp lệ.
- Nếu chỉ tiêu không đổi như dự đoán, ghi giả thuyết chưa được hỗ trợ; không tự chỉnh thêm biến để ép kết luận.

Với sự cố thực, còn cần kết quả quan sát phù hợp và quy trình phát hành riêng. Bài này dừng ở thiết kế hồ sơ, suy luận và tiêu chí, không triển khai thay đổi lên ứng dụng nào.

### Bước 5: Giữ khả năng quay về trạng thái đã biết

Ghi lại giá trị trước sửa, phạm vi ảnh hưởng và cách nhận biết một thay đổi không đạt. Trong mô hình, quay về chỉ là đối chiếu lại bản cấu hình `BASE`. Không suy ra rằng mọi thay đổi cơ sở dữ liệu hoặc dữ liệu nghiệp vụ thực đều đảo ngược được bằng việc trả một cờ cấu hình về giá trị cũ.

## 9. Tách bằng chứng mô phỏng khỏi quan sát vận hành

Mô hình tạo sự rõ ràng về biến, nhưng cố ý bỏ qua nhiều yếu tố của một ứng dụng Python đã phát hành.

| Câu hỏi | Bài này có trả lời không? | Thông tin còn thiếu |
|---|---|---|
| Vì sao chi phí công thức tăng ở `LOOKUP`? | Có | Không thiếu trong phạm vi công thức đã cho |
| Một endpoint thật chậm ở bước nào? | Không | Quan sát thực của đúng phiên bản và ngữ cảnh xử lý |
| Máy chủ đang dùng WSGI hay ASGI và cấu hình nào có hiệu lực? | Không | Cấu hình triển khai thực đã xác minh |
| Có khóa cơ sở dữ liệu hoặc chờ kết nối không? | Không | Bằng chứng thực của tầng dữ liệu tương ứng |
| RSS tăng có phải rò rỉ Python không? | Không | Loại phép đo, vòng đời đối tượng và bằng chứng phân bổ phù hợp |
| Một thay đổi đã sửa được sự cố trên môi trường vận hành chưa? | Không | Kết quả kiểm chứng và xác nhận phát hành riêng |

Nếu một báo cáo thực có thời lượng xử lý, cần biết thời lượng đó đo từ đâu đến đâu và bằng loại đồng hồ nào. `time.perf_counter()` của Python dùng để đo khoảng thời gian ngắn; điểm gốc không có ý nghĩa độc lập, chỉ chênh lệch giữa các lần đọc mới có ý nghĩa. Nó tính cả thời gian chờ, còn `process_time()` đo thời gian CPU của tiến trình và không tính thời gian ngủ. Bài không gọi các hàm này: `clock_ms` chỉ là đồng hồ ảo cộng dồn. [Python: time](https://docs.python.org/3.13/library/time.html#time.perf_counter)

Không gắn nhãn “CPU cao”, “nghẽn I/O”, “thiếu worker” hay “rò rỉ đã xác nhận” khi chỉ có bảng thời gian ảo. Khi hiện tượng thật không khớp mô hình nhỏ này, ghi rõ mô hình chưa giải thích được, thay vì tăng khối lượng hoặc tạo một sự cố lớn hơn để tìm bằng chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể trong hồ sơ bài học |
|---|---|---|
| Ghi đè bảng `LOOKUP` bằng bảng dự đoán sau sửa | Mất bằng chứng trước sửa, không còn điểm so sánh nguyên vẹn | Giữ `before_id: LOOKUP`, `reference_id: BASE` và phiếu đề xuất riêng ở mục 8; ghi trạng thái `predicted-only-not-executed` thay vì gọi dự đoán là số đo |
| Đổi cách tra cứu và ngân sách trong cùng một phép đối chiếu | Không tách được phần thay đổi do từng biến | Khi xét `LOOKUP`, chỉ đề xuất `per_item` → `batch`; giữ ngân sách 50, không giữ lịch sử và trạng thái đầu bằng 0 |
| Gọi trung bình 14,67 ms ảo của `DEADLINE` là cải thiện | Thời lượng bị cắt tại ngân sách làm mất bốn kết quả | Đặt `2/6` hoàn thành, `4/6` không hoàn thành cạnh trung bình; không chấp nhận thay đổi nếu chưa đủ sáu báo giá đúng |
| Đổi `None` thành 0 khi cộng hoặc trình bày báo giá | Trộn phiếu chưa hoàn thành với báo giá có giá trị bằng 0 | Giữ `None` ở từng hàng, ghi “Không có” trong bảng và chỉ cộng tổng tiền của các hàng `ok`; vẫn báo số phiếu bị thiếu |
| Ghi 12 `retained_units` là 12 MB bị rò rỉ | Đơn vị logic không phải phép đo cấp phát hay RSS, dẫn đến kết luận sai loại bằng chứng | Ghi đúng “12 đơn vị logic giữ cuối”; nêu chưa có phép đo byte và chưa xác nhận rò rỉ tiến trình |
| Cộng tiếp đồng hồ hoặc bộ đếm của hồ sơ trước | Các hồ sơ không còn độc lập, chênh lệch có thể do trạng thái cũ | Đối chiếu mỗi hồ sơ từ `virtual_ms=0`, `retained_units=0`; kiểm tra hàng đầu bắt đầu tại 0 và vẫn đủ sáu mã phiếu theo thứ tự |
| Đọc `planned_lookups` hoặc p95 như số đo của hệ thống thật | Thao tác dự kiến không bảo đảm đã hoàn thành; p95 của sáu giá trị chỉ trùng giá trị lớn nhất theo nearest-rank | Giữ từ “dự kiến” cho thao tác; ghi công thức chọn vị trí thứ sáu, đơn vị ms ảo và không suy ra công suất phục vụ hay độ trễ đuôi vận hành |

## Bài thực hành

Chỉ dùng bảng và công thức trong tài liệu. Không cần thực thi mã hoặc tạo thêm sự kiện. Mỗi bài độc lập, dùng đúng sáu phiếu tĩnh và các hồ sơ đã cho; đầu ra là phép tính hoặc hồ sơ nhận định trên giấy, không phải một lần chạy.

1. Với `BASE`, giải thích vì sao `ord-06` bắt đầu tại 78 ms ảo và kết thúc tại 96 ms ảo. Vì sao không thể gọi 96 ms là thời gian chạy thực tế của Python?
2. Với `LOOKUP`, tính tổng chi phí ảo và phần tăng so với baseline. Trường nào hỗ trợ giả thuyết chi phí tra cứu lặp? Trường nào cần kiểm tra để tránh chấp nhận một báo giá sai?
3. Với `DEADLINE`, tính tỷ lệ không hoàn thành và tổng tiền của các báo giá hoàn thành. Giải thích vì sao `mean_elapsed_ms` giảm không đủ để kết luận tốt hơn.
4. Với `HISTORY`, so sánh mức tăng bộ đếm ở ba phiếu đầu và ba phiếu cuối. Có thể kết luận bao nhiêu MB đã bị rò rỉ không?
5. Viết một nhận định ba câu cho `DEADLINE`: dữ kiện, giả thuyết trong mô hình và giới hạn. Không thêm kết luận về proxy, mạng hay driver chưa được quan sát.
6. Một bạn đổi cả `lookup_mode` lẫn `budget_ms`, rồi so sánh với `LOOKUP`. Giải thích vì sao hồ sơ đó không kiểm chứng riêng giả thuyết về cách tra cứu. Từ dữ kiện `LOOKUP` và `BASE`, viết một phiếu đề xuất chỉ đổi một biến: nêu giá trị trước/sau, các điều kiện giữ nguyên, sáu độ trễ dự đoán và ít nhất hai điều kiện bác bỏ. Chỉ lập hồ sơ dự đoán, không thực thi hay thêm cấu hình mới.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>


1. Năm phiếu đầu có tổng `14 + 16 + 18 + 14 + 16 = 78`. Phiếu cuối thêm 18 thành 96. Cả hai giá trị là tổng số theo công thức, không dùng đồng hồ đo.
2. Tổng là `2 × (14 + 20 + 26) = 120 ms ảo`, tăng 24 so với 96, tương đương 25%. Tổng thao tác dự kiến tăng từ 6 lên 12 hỗ trợ giải thích trong mô hình. Cần kiểm tra tổng tiền từng phiếu và đủ sáu phiếu hoàn thành.
3. Không hoàn thành `4/6 ≈ 66,7%`. Chỉ `ord-01` và `ord-04` hoàn thành, tổng báo giá 200.000 VND. Các phiếu bị cắt làm thời lượng thấp hơn nhưng mất kết quả; đây là lý do phải đọc trạng thái cùng độ trễ.
4. Ba phiếu đầu tăng 6 đơn vị logic; ba phiếu cuối tăng thêm 6. Không có số byte hoặc phép đo bộ nhớ, nên không thể suy ra MB hay xác nhận rò rỉ tiến trình.
5. Ví dụ: “Hồ sơ mô phỏng `DEADLINE` có bốn phiếu vượt ngân sách 15 ms ảo. Theo công thức, chi phí đầy đủ của các phiếu đó là 16 hoặc 18 ms ảo nên giới hạn cấu hình giải thích trạng thái. Dữ liệu này không xác định hành vi thời hạn của bất kỳ dịch vụ thật nào.”
6. Có hai biến đổi cùng lúc nên không tách được đóng góp của mỗi biến. Cần giữ nguyên bộ sự kiện, trạng thái ban đầu và mọi cấu hình ngoài biến đang xét, rồi suy luận trên hồ sơ đối chiếu tương ứng. Phiếu hợp lệ: `before_id=LOOKUP`, `reference_id=BASE`, `lookup_mode: per_item → batch`; giữ `budget_ms=50`, `keep_history=false`, đúng `quotes-six-v1`, xử lý tuần tự và hai trạng thái đầu bằng 0. Dự đoán sáu độ trễ là `14, 16, 18, 14, 16, 18` ms ảo, đủ sáu báo giá đúng và số đơn vị giữ cuối bằng 0. Bác bỏ phép đối chiếu nếu sai bộ dữ kiện hoặc đổi thêm biến; không chấp nhận đề xuất nếu thiếu/sai báo giá dù độ trễ giảm. Đây là dự đoán chưa được thực thi vì chỉ suy ra từ công thức đã cho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần ghi cấu hình có hiệu lực và nguồn của nó, thay vì chỉ lưu cấu hình dự định?
2. `planned_lookups` có đồng nghĩa với số truy vấn đã hoàn thành không? Dữ kiện nào trong bài làm rõ sự khác biệt này?
3. Vì sao p95 nearest-rank của bộ sáu phiếu chưa mô tả đáng tin cậy độ trễ đuôi của hệ thống vận hành?
4. `frozen=True` có biến mọi dữ liệu lồng trong một đối tượng thành bất biến sâu không? Vì sao ví dụ này vẫn dễ kiểm soát?
5. Vì sao một nhãn hồ sơ không hợp lệ dẫn đến `ValueError`, còn vượt ngân sách trong hồ sơ hợp lệ lại là trạng thái `budget_exceeded`?
6. Việc các tổng tiền đúng và độ trễ giống baseline có đủ chứng minh mọi mặt đều đạt hợp đồng không? Chỉ ra một phản ví dụ đã có trong bài.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cấu hình dự định có thể bị giá trị nạp sau ghi đè. Ghi giá trị có hiệu lực và nguồn mới mô tả điều kiện ứng dụng thực sự dùng; nếu chưa xác minh thì phải ghi rõ, không điền theo phỏng đoán.
2. Không. Trường này mô tả kế hoạch của công thức; ở `DEADLINE`, bốn phiếu bị cắt trước chi phí đầy đủ nhưng trường dự kiến vẫn được giữ, nên không thể dùng nó để đếm truy vấn hoàn tất.
3. Với sáu phần tử, vị trí `ceil(0,95 × 6)` là 6 nên chỉ chọn giá trị lớn nhất. Bộ dữ kiện nhỏ và thời gian quy ước không thể đại diện cho phân bố vận hành hoặc chứng minh năng lực phục vụ thật.
4. Không. Chế độ frozen ngăn gán trường theo cách thông thường, không đóng băng sâu mọi đối tượng được tham chiếu. Ví dụ chỉ dùng trường số, chuỗi, boolean và `None`, nên không có cấu trúc lồng có thể thay đổi để phải quản lý thêm.
5. Nhãn không hợp lệ là đầu vào nằm ngoài hợp đồng bốn hồ sơ và bị từ chối trước khi xử lý phiếu. Vượt ngân sách là kết quả được mô hình dự kiến cho một phiếu hợp lệ; lưu thành trạng thái giúp giữ đủ sáu hàng và không nhầm với lỗi nhập nhãn.
6. Chưa đủ. `HISTORY` có sáu báo giá đúng và cùng độ trễ với `BASE` nhưng giữ lại 12 đơn vị logic, trái điều kiện không giữ dữ liệu trung gian sau hoàn thành. Vì thế phải kiểm tra cả vòng đời dữ liệu chứ không chỉ tiền và thời lượng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ mọi cấu hình, bản ghi và số liệu là mô phỏng; không gọi chúng là kết quả đã chạy hoặc đo.
- [ ] Giữ đúng `quotes-six-v1`: sáu mã phiếu theo thứ tự, số dòng `1, 2, 3, 1, 2, 3`, tổng 12 dòng, không nhân bản sự kiện.
- [ ] Ghi giá 100.000 VND/dòng và đối chiếu tổng tiền của từng phiếu hoàn thành với hợp đồng.
- [ ] Đính kèm `evidence_id`, `quote-model-v1`, nguồn cấu hình và đủ ba giá trị cấu hình có hiệu lực cho mỗi hồ sơ.
- [ ] Kiểm tra mỗi hồ sơ bắt đầu từ đồng hồ ảo 0 và bộ đếm giữ lại 0; xử lý tuần tự, không thử lại.
- [ ] Giữ nguyên bằng chứng trước sửa; phiếu đề xuất phải nêu giá trị trước/sau của đúng một biến và các điều kiện không đổi.
- [ ] Kiểm tra sáu bản ghi có đủ trạng thái, `planned_ms`, `elapsed_ms`, tổng tiền hoặc `None` và bộ đếm giữ lại theo đúng đơn vị.
- [ ] Báo tỷ lệ hoàn thành trên tổng sáu phiếu cùng tỷ lệ đúng trong số hoàn thành; không để `2/2` che khuất bốn kết quả thiếu.
- [ ] Ghi quy tắc p95 nearest-rank và phạm vi thời gian ảo; không suy ra công suất thật hoặc byte bộ nhớ từ đơn vị logic.
- [ ] Mô tả cách xử lý nhãn hồ sơ không hợp lệ, phân biệt nó với vượt ngân sách và giữ `None` khác 0 VND.
- [ ] Có dự đoán trước và ít nhất hai điều kiện bác bỏ; chưa có quan sát thực thì trạng thái vẫn là `predicted-only-not-executed`.
- [ ] Giữ toàn bộ bài ở mức đọc, tính tay và thiết kế hồ sơ: không thực thi mã, tạo lưu lượng, gọi dịch vụ hay mở rộng sang tái hiện sự cố an ninh.

## Kết luận

Một ứng dụng mẫu có ích cho chẩn đoán khi hợp đồng nghiệp vụ rõ, bộ dữ kiện nhỏ cố định và mỗi nhận định gắn với bằng chứng có nguồn gốc. Lưu cấu hình cùng bản ghi trước sửa giúp giữ nguyên điểm đối chiếu. Đọc độ trễ cùng tỷ lệ hoàn thành, kết quả đúng và vòng đời dữ liệu giúp tránh “sửa” một chỉ số nhưng làm mất mục tiêu nghiệp vụ. Trong bài này, mọi kết luận chỉ có hiệu lực trong mô hình thời gian ảo đã định nghĩa; không có phép thử hay thay đổi nào trên dịch vụ thật.

## Tài liệu tham khảo

Các nguồn dưới hỗ trợ tra cứu cấu trúc dữ liệu và ý nghĩa phép quan sát trong Python; không phải hướng dẫn tạo lưu lượng hoặc bằng chứng mô hình đã được thực thi.

- [Python 3.13: dataclasses](https://docs.python.org/3.13/library/dataclasses.html): Tra cách khai báo bản ghi cấu hình, bản ghi quan sát và giới hạn của `frozen=True`.
- [Python 3.13: statistics](https://docs.python.org/3.13/library/statistics.html): Tra trung bình và các phương pháp phân vị; phân biệt phương pháp thư viện với nearest-rank được định nghĩa trong bài.
- [Python 3.13: logging](https://docs.python.org/3.13/library/logging.html): Tra `LogRecord`, trường ngữ cảnh qua `extra` và thông tin ngoại lệ để đọc đúng một hồ sơ quan sát có cấu trúc.
- [Python 3.13: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html): Tra phạm vi theo dõi cấp phát Python và ý nghĩa so sánh snapshot; phân biệt với RSS và bộ đếm logic của mô hình.
- [Python 3.13: time.perf_counter](https://docs.python.org/3.13/library/time.html#time.perf_counter): Tra ngữ nghĩa đo khoảng thời gian và đối chiếu với `process_time()`; tránh gọi đồng hồ cộng dồn ảo là phép đo thực.
