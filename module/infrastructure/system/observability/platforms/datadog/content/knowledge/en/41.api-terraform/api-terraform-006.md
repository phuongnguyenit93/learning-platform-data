# Sử dụng SDK chính thức và cố định phiên bản

## 1. Mục tiêu của bài học

SDK API giúp automation Datadog tạo request, dùng model và đọc response theo cách nhất quán. Khi SDK hoặc dependency thay đổi ngoài dự kiến, cùng một script có thể không còn chạy giống hôm trước. Vì vậy, chọn SDK và quản lý phiên bản là một phần của độ tin cậy vận hành.

Bài thuộc chương **API và Terraform**, tập trung vào việc dùng **API client chính thức** và tạo môi trường có thể tái dựng. Đây là thư viện gọi API quản lý hoặc truy vấn Datadog, cần phân biệt với tracer thu APM, Browser RUM SDK và DogStatsD client.

Sau bài học, bạn cần:

- Tìm đúng package và nguồn tài liệu chính thức.
- Phân biệt phiên bản SDK, API v1/v2 và runtime.
- Pin dependency trực tiếp, hiểu dependency bắc cầu và artifact cài đặt.
- Viết một truy vấn chỉ đọc với model đúng phiên bản.
- Chuẩn bị kiểm tra, nâng cấp và quay lại bản trước theo kế hoạch.
- Ghi lại môi trường thực thi mà không đưa credential vào hồ sơ.

Bài dùng Python để minh họa cụ thể. Tính năng được đối chiếu ngày 29/11/2026; ví dụ chọn release **2.62.0** đã được xác minh, không phải cam kết rằng đây luôn là bản mới nhất khi bạn đọc. Các lệnh và chương trình trong bài chưa được chạy trên môi trường của người học.

## 2. Chọn đúng loại SDK

Datadog công bố danh sách thư viện API và DogStatsD, phân biệt thư viện chính thức với thư viện cộng đồng. Cần đi từ danh mục và repository chính thức để xác nhận package. [Datadog Libraries](https://docs.datadoghq.com/extend/community/libraries/)

| Loại thư viện | Mục tiêu thường gặp | Ví dụ công việc |
| --- | --- | --- |
| API client | Gọi API Datadog | Đọc logs, quản lý monitor, lấy thông tin tài nguyên |
| Tracer hoặc APM SDK | Instrument ứng dụng | Sinh traces và ngữ cảnh runtime |
| RUM SDK | Quan sát phía người dùng | Views, actions, errors, replay theo cấu hình |
| DogStatsD client | Gửi metrics theo giao thức phù hợp | Counter, gauge, histogram |
| Terraform provider | Quản lý tài nguyên theo cấu hình | Plan/apply dashboard, monitor và tài nguyên hỗ trợ |

Cài đúng một package có chữ “Datadog” chưa chứng minh đã chọn đúng loại thư viện cho công việc.

Trong ví dụ Python, package phân phối là `datadog-api-client`, còn tên import là `datadog_api_client`. Repository chính thức giải thích client được sinh từ public OpenAPI specifications. [Python API client](https://github.com/DataDog/datadog-api-client-python)

Trước khi thêm dependency, ghi:

```text
Công việc cần làm:
Ngôn ngữ/runtime:
Package:
Repository:
Release/tag:
API operation cần:
Tài liệu của release:
Cách xác thực và site:
Người sở hữu automation:
```

Không dùng một package cùng tên gần giống chỉ vì ví dụ trên mạng dễ sao chép. Đối chiếu liên kết giữa tài liệu, repository và trang phân phối.

## 3. Các trục phiên bản cần quản lý riêng

| Trục | Ví dụ trong bài | Điều không được suy ra |
| --- | --- | --- |
| SDK package | datadog-api-client 2.62.0 | Không có nghĩa mọi endpoint là API v2 |
| API namespace | Module `v1` hoặc `v2` | Không phải phiên bản package cần cài |
| Runtime | Một bản Python được dự án kiểm chứng | Không tự khớp giữa máy cá nhân và CI |
| Dependency bắc cầu | HTTP library và các package mà SDK cần | Không tự cố định chỉ từ một dòng SDK |
| Artifact | Wheel hoặc source distribution cụ thể | Cùng version chưa mô tả toàn bộ môi trường build |
| Datadog backend | Dịch vụ API đang hoạt động | Pin client không đóng băng hành vi server |
| Terraform provider | Phiên bản provider của dự án | Không được pin bằng requirements của Python |

Ví dụ, một API client release có thể chứa cả `datadog_api_client.v1` và `datadog_api_client.v2`. Phải chọn module theo operation đang dùng; không thay tất cả `v1` thành `v2` chỉ vì package có major version 2.

Lập một manifest môi trường tự soạn:

```text
Ứng dụng: checkout-observability-report
SDK: datadog-api-client==2.62.0
Runtime: ghi đầy đủ bản Python thực tế đã kiểm chứng
OS/architecture: ghi môi trường build và chạy
Dependencies: lưu tập đã resolve theo công cụ dự án
Artifact: ghi digest hoặc định danh build
API operations: list_logs cùng các operation thực sự dùng
Site: site của môi trường được phép truy cập
```

Manifest là hồ sơ tái dựng, không cần chứa secret.

## 4. Xác minh release trước khi pin

Release 2.62.0 tồn tại trên repository và PyPI, công bố ngày 13/10/2026. Metadata và README của release nêu Python 3.10 trở lên. [Release 2.62.0](https://github.com/DataDog/datadog-api-client-python/releases/tag/2.62.0), [PyPI package](https://pypi.org/project/datadog-api-client/2.62.0/)

Khi chọn một release cho dự án, kiểm tra:

| Mục | Câu hỏi |
| --- | --- |
| Nguồn | Package có được liên kết từ repository chính thức không? |
| Runtime | Bản Python đang dùng có đáp ứng và được nhóm hỗ trợ không? |
| Operation | Method và model cần dùng có trong release không? |
| Changelog | Có thay đổi liên quan API, model hoặc transport không? |
| Dependency | Có xung đột với package đang dùng không? |
| Artifact | Môi trường triển khai lấy artifact nào? |
| Chính sách dự án | Có yêu cầu về phiên bản hoặc nguồn phân phối nội bộ không? |

“Cài được” chỉ xác nhận một bước. Cần kiểm tra import, model serialization và thao tác API phù hợp trước khi dùng cho job vận hành.

Tài liệu trên nhánh mặc định có thể khác release đã pin. Khi chẩn đoán một signature hoặc field, mở source và ví dụ ở tag tương ứng. Nếu dùng tài liệu mới hơn, ghi rõ điểm khác thay vì sửa package không có kế hoạch.

## 5. Pin dependency trực tiếp

Ví dụ một file requirements của ứng dụng:

```text
datadog-api-client==2.62.0
```

So sánh các biểu thức:

| Biểu thức | Ý nghĩa thực hành |
| --- | --- |
| `datadog-api-client` | Không ghi ràng buộc version trực tiếp |
| `datadog-api-client>=2.62.0` | Cho phép nhiều bản về sau |
| `datadog-api-client>=2.62.0,<3` | Có khoảng cho phép, chưa chọn duy nhất một bản |
| `datadog-api-client~=2.62.0` | Cho phép các bản tương thích theo quy tắc version specifier |
| `datadog-api-client==2.62.0` | Chọn release cụ thể theo specifier |

Quy tắc các toán tử được định nghĩa trong Python packaging specifications. [Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/)

Trong một ứng dụng hoặc job triển khai, exact pin giúp tránh chọn SDK khác chỉ vì thời điểm cài khác. Nó chưa cố định toàn bộ dependency bắc cầu hoặc môi trường hệ thống.

Với một thư viện tái sử dụng, chính sách dependency có thể cần khoảng tương thích thay vì ép mọi ứng dụng dùng đúng một release. Phân biệt ràng buộc công bố của thư viện với tập dependency cụ thể mà ứng dụng cuối triển khai.

Không ghi `latest` như một phiên bản có thể tái dựng. Một job chạy tốt ở máy cá nhân hôm nay không cho biết CI ngày mai sẽ resolve cùng tập package.

## 6. Tạo môi trường riêng và ghi nhận kết quả resolve

Các lệnh sau là ví dụ cho người học trong thư mục thực hành được phép, không được thực thi trong quá trình soạn bài này.

Ví dụ trên Windows, sau khi đã có requirements phù hợp:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m pip freeze --all
```

Dùng interpreter của môi trường riêng giúp tránh cài vào một Python rồi chạy bằng Python khác. Khi nhiều runtime cùng tồn tại, kiểm tra chính xác interpreter mà CI và job sử dụng.

`pip freeze` xuất các package đã cài; nó không tự tính một lockfile hay kết quả solver. `--all` thêm cả các package bootstrap theo hành vi của pip. [pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)

Ghi kết quả resolve trong môi trường sạch phục vụ đúng ứng dụng. Nếu lấy từ môi trường phát triển dùng chung, danh sách có thể chứa nhiều dependency không thuộc job.

Một hồ sơ nên có:

```text
Interpreter và phiên bản:
Phiên bản công cụ cài/resolve:
Nguồn package được phép:
Dependency trực tiếp:
Dependency thực tế đã resolve:
OS/architecture và marker môi trường:
Thời điểm tạo:
Bộ kiểm tra đi kèm:
```

Một file danh sách version có ích cho điều tra, nhưng chỉ được coi là đầu vào triển khai sau khi nhóm quyết định cách tái tạo và xác minh nó. Tránh đổi tên một snapshot thành “lock” rồi giả định mọi thuộc tính reproducibility đã được giải quyết.

## 7. Dependency bắc cầu, hash và artifact

SDK phụ thuộc các package khác; các package đó cũng có thể có dependency. Chỉ pin một dòng SDK chưa đủ chọn duy nhất toàn bộ cây dependency.

pip mô tả các mức tái lập cài đặt, gồm pin package và quản lý artifact. Một tập dependency đã resolve cần được tái tạo trong môi trường mục tiêu, không chỉ giữ tên SDK. [Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/)

Nếu dùng hash-checking, pip yêu cầu pin và hash cho tất cả requirements cùng dependency; không chỉ dòng SDK. Hash bảo vệ artifact đã chọn, không chứng minh code không có lỗi hoặc mọi cấu hình vận hành đều đúng. [Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/)

Mô hình cần lưu:

```text
Dependency trực tiếp
    → cây dependency đã resolve
    → artifact được phép
    → hash/digest và nguồn
    → runtime/OS mục tiêu
    → kiểm tra tương thích
    → artifact triển khai
```

Các câu hỏi thực hành:

| Câu hỏi | Lý do |
| --- | --- |
| Cài wheel hay build từ source? | Có thể cần công cụ và dependency build khác |
| Có nhiều OS/architecture không? | Artifact hoặc dependency theo marker có thể khác |
| Có extras như async không? | Có thể thêm tập dependency khác |
| CI có tự resolve lại không? | Có thể tạo môi trường khác dù source không đổi |
| Cache chứa gì? | Cache không thay thế manifest hoặc lock đã xác nhận |
| Artifact cũ có còn lấy được không? | Cần cho tái dựng và quay lại bản trước |

Nếu nhóm có công cụ lock đang dùng, áp dụng đúng định dạng và môi trường nó hỗ trợ. Không cần thêm một công cụ mới chỉ để đổi tên file. Điều cần đạt là có thể giải thích và tái tạo tập package đã được kiểm chứng.

Một pipeline triển khai có thể build một artifact từ tập đã resolve rồi dùng chính artifact đó ở các giai đoạn. Như vậy không phải mỗi môi trường tự chọn dependency lại theo thời điểm chạy.

## 8. Cấu hình danh tính và site tường minh

Ví dụ chính thức ở tag 2.62.0 hỗ trợ cấu hình bearer token cho Logs API. README cũng mô tả API/application key mặc định từ biến môi trường và cách đổi site qua `server_variables`. [Ví dụ Logs tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py), [README tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md)

Trong ví dụ tiếp theo:

```text
DD_SITE:
  Domain site được organization sử dụng, không phải URL giao diện.

DD_BEARER_TOKEN:
  Credential hợp lệ được cấp cho danh tính thực thi,
  có quyền và scope cần cho truy vấn đọc.

Dữ liệu:
  Một query nhỏ, dùng env:lab và thời gian tuyệt đối.
```

Tên biến được dùng để chương trình nhận cấu hình. Không đưa secret thật vào source hoặc requirements.

Danh tính có thể là người dùng làm nhiệm vụ cá nhân hoặc service account cho automation theo thiết kế tổ chức. SDK không tự cấp quyền dữ liệu chỉ vì import hoặc xác thực thành công.

Kiểm tra trước truy vấn:

| Mục | Cần biết |
| --- | --- |
| Organization | Token thuộc đúng nơi cần đọc |
| Site | API host được SDK dựng đúng |
| Quyền | Thao tác và tập dữ liệu được phép |
| Secret source | Nơi cấp và quản lý credential |
| Logging | Không in header hoặc response nhạy cảm |
| Vòng đời | Ai thu hồi, thay credential và xử lý khi hết hạn |

Cấu hình site sai có thể tạo lỗi khó phân biệt với vấn đề credential hoặc tài nguyên. Vì vậy ghi site cùng manifest môi trường, nhưng giữ secret ngoài manifest.

## 9. Ví dụ Python: đọc một trang logs

Đoạn chương trình tự soạn dưới đây dùng tên model và operation đã đối chiếu tại tag 2.62.0. Nó minh họa **một trang**, chưa phải job xuất toàn bộ logs. Chỉ chạy trong môi trường được phép sau khi chuẩn bị credential và query phù hợp.

```python
import os
from importlib.metadata import version

from datadog_api_client import ApiClient, Configuration
from datadog_api_client.exceptions import ApiException
from datadog_api_client.v2.api.logs_api import LogsApi
from datadog_api_client.v2.model.logs_list_request import LogsListRequest
from datadog_api_client.v2.model.logs_list_request_page import LogsListRequestPage
from datadog_api_client.v2.model.logs_query_filter import LogsQueryFilter
from datadog_api_client.v2.model.logs_sort import LogsSort


def read_lab_page():
    config = Configuration()
    config.server_variables["site"] = os.environ["DD_SITE"]
    config.access_token = os.environ["DD_BEARER_TOKEN"]

    query = LogsListRequest(
        filter=LogsQueryFilter(
            _from="2026-11-27T09:00:00Z",
            to="2026-11-27T09:05:00Z",
            query="service:checkout-api env:lab",
        ),
        sort=LogsSort.TIMESTAMP_ASCENDING,
        page=LogsListRequestPage(limit=5),
    )

    with ApiClient(config) as transport:
        return LogsApi(transport).list_logs(body=query)


if __name__ == "__main__":
    try:
        page = read_lab_page()
    except ApiException as exc:
        # Chỉ đưa mã trạng thái vào thông báo minh họa.
        raise SystemExit(f"Datadog API failed: status={exc.status}") from None

    print({
        "sdk": version("datadog-api-client"),
        "records_in_this_page": len(page.data or []),
    })
```

Tên thuộc tính Python `_from` khác JSON field `from`. Tên class, enum và operation phải lấy theo release đã pin. Source SDK xác định `list_logs` gọi endpoint Logs v2 tương ứng. [Logs example](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py), [LogsApi source](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/src/datadog_api_client/v2/api/logs_api.py)

Ví dụ dùng context manager cho transport và chỉ in số record cùng SDK version. Phần triển khai thực tế cần thêm timeout, deadline, kiểm tra metadata, pagination và đầu ra phù hợp yêu cầu công việc.

Số record của một trang không phải tổng số log của query. Trước khi dùng kết quả để đối soát hoặc báo cáo đầy đủ, đọc contract endpoint và kiểm tra trạng thái dữ liệu.

## 10. Tách SDK khỏi logic công việc

SDK nên nằm sau một ranh giới nhỏ trong ứng dụng:

```mermaid
flowchart LR
    A["Job: mục tiêu và phạm vi"] --> B["Adapter do nhóm quản lý"]
    B --> C["SDK version đã pin"]
    C --> D["Datadog API"]
    B --> E["Chuyển response thành kết quả của job"]
```

Ví dụ interface tự soạn:

```text
read_log_page(query, time_window, cursor)
    → records
    → next_cursor
    → completeness
    → safe_request_reference
```

Logic báo cáo không cần phụ thuộc mọi class generated của SDK. Adapter có thể chuyển response thành cấu trúc nội bộ nhỏ, phù hợp với công việc.

Lợi ích khi nâng cấp:

| Thay đổi | Nơi cần xem |
| --- | --- |
| Đổi import hoặc signature | Adapter |
| Model request đổi | Chỗ tạo request |
| Metadata response khác | Chỗ xác định completeness và cursor |
| Exception khác | Chỗ phân loại lỗi |
| Retry/transport thay đổi | Cấu hình và budget |
| Kết quả nghiệp vụ sai | Logic công việc và contract test |

Không sửa trực tiếp code generated trong package đã cài để chữa lỗi tạm. Thay đổi đó khó tái dựng và mất khi môi trường được cài lại. Nếu cần workaround, đặt ở lớp do nhóm quản lý, ghi rõ lý do và điều kiện bỏ.

Một wrapper cũng không nên sao chép toàn bộ API thành một SDK thứ hai. Chỉ bao phần cần để giữ contract của automation và cô lập các thay đổi liên quan.

## 11. Các tiện ích SDK vẫn cần chính sách của ứng dụng

README của release mô tả retry 429 qua `enable_retry`, số retry cấu hình được và custom retry policy. Custom policy có thể ưu tiên hơn một số tùy chọn retry thông thường. Một số listing operation có helper pagination; endpoint unstable cần opt-in theo operation. [SDK configuration](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md)

Không mặc định helper giải quyết toàn bộ yêu cầu công việc:

| Tiện ích | Ứng dụng vẫn phải quyết định |
| --- | --- |
| Pagination helper | Deadline, giới hạn record, checkpoint, dữ liệu chưa đủ |
| Retry | Thao tác nào an toàn để lặp, tổng budget và các lớp retry khác |
| Generated model | Dữ liệu có đúng ý nghĩa công việc không |
| Authentication | Danh tính, scope, site và vòng đời secret |
| Async/threading | Concurrency, quota và cancellation |
| Unstable operation | Chấp nhận thay đổi và kế hoạch kiểm chứng |
| Debug logging | Thông tin nào được phép ghi và ai xem |

Ví dụ nếu SDK có retry còn CI chạy lại toàn job, số request có thể tăng vượt dự kiến. Ghi rõ lớp chịu trách nhiệm retry và theo dõi attempts thực tế.

Pin một release có endpoint unstable không đóng băng backend. Khi dùng endpoint như vậy, cần một contract được kiểm tra thường xuyên và đường xử lý nếu backend thay đổi.

Không bật request debug rộng chỉ để kiểm tra version. Đọc metadata package và manifest đủ cho câu hỏi đó, trong khi debug request có thể làm tăng dữ liệu cần bảo vệ.

## 12. Kiểm tra tương thích thay vì chỉ kiểm tra import

Một import thành công không chứng minh query, serialization và response handling đúng. Chia kiểm tra theo lớp:

| Lớp | Ca kiểm tra có ý nghĩa |
| --- | --- |
| Môi trường | Đúng interpreter và version package |
| Dependency | Tập resolve không xung đột theo công cụ dự án |
| Request | Model tạo đúng field, thời gian và enum |
| Response | Đọc được record cùng metadata cần thiết |
| Lỗi | Phân loại quyền, quota, timeout và schema |
| Pagination | Giữ query, đọc đủ và dừng đúng |
| Ghi tài nguyên | Có cách đối chiếu khi kết quả chưa rõ |
| Công việc | Báo cáo hoặc tài nguyên đạt mục tiêu thực tế |

Sự thay đổi có thể xuất hiện ở model trước khi gửi request: tên field sai, enum không được hỗ trợ hoặc kiểu dữ liệu không còn được chấp nhận. Cũng có thể xuất hiện khi parse một response có field hoặc giá trị mới.

Ghi rõ môi trường và fixture tương ứng với release. Một mock quá đơn giản chỉ trả record mà bỏ metadata có thể che việc adapter đã mất xử lý warnings hoặc cursor.

Bộ fixture nên dùng dữ liệu giả được xây cho contract, không chứa credential hay log khách hàng. Khi cần kiểm tra integration, dùng phạm vi đọc nhỏ và tài nguyên thử được phép.

Với ví dụ một trang ở mục 9, kết quả kiểm chứng cần ghi “đọc được một trang theo query”, không nâng thành “job đã lấy đủ dữ liệu”.

## 13. Nâng cấp SDK như một thay đổi có thể đánh giá

Pin version tạo một mốc kiểm chứng; nó không phải lý do giữ dependency mãi ở một bản cũ. Cần có người theo dõi release và đánh giá thay đổi liên quan.

Changelog chính thức ghi các mục thêm mới và thay đổi theo release. Khi nâng, đọc toàn bộ khoảng từ bản đang dùng tới bản ứng viên, không chỉ mục đầu trang. [Changelog tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/CHANGELOG.md)

Quy trình đề xuất:

1. Ghi baseline đang chạy: SDK, dependency, runtime và artifact.
2. Chọn release ứng viên từ nguồn chính thức.
3. Đọc thay đổi về operation, model, authentication và transport liên quan.
4. Resolve trong môi trường sạch tương ứng môi trường đích.
5. Xem diff tập dependency và thay đổi adapter.
6. Chạy các kiểm tra contract và integration được phép.
7. Tạo artifact ứng viên có định danh rõ.
8. Triển khai phạm vi nhỏ, theo dõi tác vụ thực tế.
9. Mở rộng khi kết quả đạt tiêu chí.
10. Lưu baseline mới và cách quay lại.

Mẫu đề xuất tự soạn:

```text
Baseline:
- SDK 2.62.0 trong ví dụ
- Artifact và tập dependency đã kiểm chứng

Ứng viên:
- Release do nhóm chọn sau khi đối chiếu nguồn
- Không dùng chữ "latest" thay cho số version

Lý do:
- Operation cần dùng, sửa lỗi hoặc thay đổi cần thiết

Phạm vi:
- Job nào, site nào, thao tác nào

Kiểm chứng:
- Request/response contract
- Pagination và lỗi
- Kết quả báo cáo hoặc tài nguyên

Phục hồi:
- Artifact baseline
- Credential/config còn tương thích
- Người quyết định và dấu hiệu cần quay lại
```

Không đổi cùng lúc SDK, runtime, cơ chế authentication và logic nghiệp vụ nếu không có lý do và kế hoạch phân biệt tác động. Khi nhiều trục cùng đổi, cần ghi riêng từng thay đổi để biết lỗi đến từ đâu.

Không suy một release mới hơn luôn tương thích chỉ từ số major giống nhau. Đọc thay đổi và kiểm chứng những operation automation thực sự dùng.

## 14. Triển khai và quay lại bản trước

Một artifact đã kiểm chứng nên được nhận diện bằng version hoặc digest cụ thể. Nếu mỗi lần deploy lại cài dependency từ một khoảng mở, “quay lại source cũ” chưa chắc quay lại môi trường cũ.

Bảng cần giữ:

| Thành phần | Điều kiện quay lại có ý nghĩa |
| --- | --- |
| Source của job | Có commit hoặc version rõ |
| SDK và dependency | Có tập đã kiểm chứng |
| Runtime | Còn môi trường thực thi tương ứng |
| Artifact | Có thể lấy và triển khai bản đã chọn |
| Config | Site, feature flags và retry policy được ghi |
| Credential | Vẫn hợp lệ hoặc có cách cấp thay phù hợp |
| API/backend | Contract cần dùng còn được hỗ trợ |
| Remote resources | Biết thay đổi nào đã xảy ra và có cần đối chiếu không |

Pin SDK không quay ngược những tài nguyên đã tạo hoặc sửa qua API. Nếu bản ứng viên đã thay đổi monitor hoặc dashboard, quay lại package chưa chắc phục hồi trạng thái tài nguyên.

Tình huống giả lập:

```text
Bản job A và B đọc cùng query.
B có SDK hoặc dependency mới.
B đọc sai metadata nên báo hoàn tất quá sớm.

Quay lại cần:
- Triển khai artifact A đã biết.
- Xác định các báo cáo do B tạo.
- Đánh dấu phần dữ liệu chưa đủ và xử lý lại có kiểm soát.
```

Với thao tác ghi, còn cần xem tài nguyên remote và trạng thái công việc trước khi chạy lại. Tránh tạo trùng chỉ vì đổi client về bản trước.

Một tiêu chí phục hồi nên gắn với hành vi: tỷ lệ lỗi, thời gian hoàn tất, tính đầy đủ và tính đúng của output. Chỉ thấy package version đã đổi chưa đủ xác nhận công việc đã phục hồi.

## 15. Tình huống giả lập: cùng SDK nhưng môi trường khác nhau

Giả sử nhóm có một job báo cáo checkout.

| Môi trường | SDK trực tiếp | Các yếu tố khác |
| --- | --- | --- |
| Máy cá nhân | 2.62.0 | Môi trường cũ có nhiều package dùng chung |
| CI | 2.62.0 | Resolve mới khi build |
| Job triển khai | 2.62.0 | Runtime và image khác CI |

Job chỉ lỗi trong môi trường triển khai. Không đủ căn cứ kết luận Datadog API hỏng hoặc exact pin không có giá trị.

Kế hoạch điều tra:

1. Xác nhận interpreter thực sự chạy.
2. Đọc version package đã cài, không chỉ requirements.
3. So tập dependency và extras.
4. So runtime, OS, image và nguồn cài.
5. So site, danh tính, proxy và cấu hình liên quan.
6. Xác định lỗi ở import, tạo model, network, authentication hay parse response.
7. Dựng lại bằng artifact hoặc manifest đã biết.
8. Thay một yếu tố trong phạm vi thử để kiểm chứng giả thuyết.

Sổ bằng chứng:

```text
Quan sát:
- Cả ba nơi ghi SDK 2.62.0 trong khai báo.
- Chưa xác nhận tập package thực tế giống nhau.

Giả thuyết:
- Dependency bắc cầu, runtime hoặc config khác.

Bằng chứng cần:
- Metadata package đã cài.
- Manifest build.
- Loại exception và thời điểm.
- Contract request/response được phép kiểm tra.

Kết luận hiện tại:
- Chưa đủ để quy lỗi cho backend hoặc SDK.
```

Sau xử lý, cập nhật đầu vào build và kiểm tra môi trường triển khai, không chỉ sửa tạm trên máy đang lỗi.

Một job in đúng version SDK là bằng chứng hữu ích, nhưng chưa mô tả toàn bộ môi trường. Kết hợp version với artifact và manifest giúp người trực tái dựng được tình huống.

## 16. Quan sát client và bảo vệ dữ liệu chẩn đoán

SDK làm giảm phần code giao tiếp cần tự viết, nhưng automation vẫn cần log và số đo của chính nó.

Thông tin phù hợp để ghi:

| Thông tin | Mục đích |
| --- | --- |
| SDK version | Biết client đang dùng |
| Adapter/job version | Gắn với logic ứng dụng |
| Runtime và artifact ID | Tái dựng môi trường |
| Operation | Biết API đang gọi |
| Site không nhạy cảm | Phát hiện gọi sai môi trường |
| HTTP status và error class | Phân loại lỗi |
| Request reference được phép | Đối chiếu với nguồn |
| Attempts, latency, page count | Quan sát retry và tiến độ |
| Completeness | Tránh báo thành công khi thiếu dữ liệu |

Ví dụ tự soạn:

```json
{
  "job": "checkout-report",
  "sdk_package": "datadog-api-client",
  "sdk_version": "2.62.0",
  "operation": "list_logs",
  "records_in_page": 5,
  "result": "page_received",
  "completeness": "not_yet_evaluated"
}
```

`page_received` và `not_yet_evaluated` là nhãn của ví dụ, không phải trạng thái do Datadog quy định.

Không ghi bearer token, API/application key hoặc response logs đầy đủ vào chẩn đoán chỉ để xem SDK có hoạt động hay không. Nếu cần dữ liệu sâu hơn, thu phần tối thiểu trong phạm vi và thời gian rõ.

Cảnh báo nên gắn với mục tiêu: job không hoàn tất, thiếu dữ liệu, không thể xác thực hoặc hành động ghi chưa rõ kết quả. Một exception đã được xử lý phù hợp có thể không có cùng tác động với việc job dừng và bỏ mất output.

Khi báo lỗi cho người duy trì SDK, chuẩn bị version, runtime, operation, traceback đã xử lý thông tin nhạy cảm và ví dụ tái hiện nhỏ. Tránh đưa secret hoặc dữ liệu khách hàng vào issue công khai.

## 17. Bài thực hành và hồ sơ hoàn tất

### Bài tập A: Nhận diện đúng thư viện

Một nhóm muốn tạo báo cáo từ Logs API nhưng đang tìm Browser RUM SDK. Viết lại yêu cầu chọn thư viện: công việc, package, repository, release và operation cần có.

Giải thích vì sao API namespace v2 không phải chỉ dẫn cài một package có version bằng 2.

### Bài tập B: Đánh giá mức cố định

Với từng khai báo, nêu phần nào đã cố định và phần nào còn thay đổi:

| Khai báo | Câu hỏi cần trả lời |
| --- | --- |
| `datadog-api-client` | SDK nào có thể được chọn ở lần cài sau? |
| `>=2.62.0,<3` | Có một release duy nhất chưa? |
| `==2.62.0` | Dependency bắc cầu đã được chọn hết chưa? |
| Tập dependency đã resolve | Runtime và artifact có được ghi không? |
| Artifact có digest | Config và backend API có bị đóng băng không? |

### Bài tập C: Kiểm tra ví dụ chỉ đọc

Đối chiếu đoạn code ở mục 9 với tag được chọn. Xác định:

- Tên package và tên import.
- API namespace.
- Cách truyền thời gian bắt đầu qua `_from`.
- Nơi lấy site và credential.
- Điều gì được in ra.
- Vì sao một trang chưa đủ chứng minh query đã được đọc hết.

Không cần gọi API để trả lời phần cấu trúc. Nếu thực hành integration, dùng tài khoản, dữ liệu và phạm vi đã được giao.

### Bài tập D: Chuẩn bị nâng cấp

Lập đề xuất từ baseline tới một release ứng viên do bạn xác minh. Không tự bịa số version hoặc thay đổi của release. Ghi thay đổi liên quan, diff dependency, kiểm tra contract, tiêu chí triển khai và artifact phục hồi.

### Bộ kiểm tra gợi ý

| Ca | Expected |
| --- | --- |
| Môi trường sạch cài tập đã chọn | Đúng SDK và dependency theo manifest |
| Import model cần dùng | Thành công trên runtime đã chọn |
| Tạo request với field hợp lệ | Serialization khớp contract |
| Field hoặc enum không hợp lệ | Lỗi được phân loại, không che đi |
| Response có metadata | Adapter đọc đúng completeness và cursor |
| Credential thiếu hoặc sai site | Lỗi rõ, không in secret |
| Thay SDK ứng viên | Bộ contract liên quan vẫn đạt hoặc có thay đổi được giải thích |
| Triển khai artifact cũ | Công việc phục hồi theo tiêu chí đã đặt |

Các ca là thiết kế kiểm tra, không phải kết quả đã chạy trong bài.

### Mẫu hồ sơ bàn giao

```text
CÔNG VIỆC
Job và API operations thực sự dùng

THƯ VIỆN
Package, repository, release/tag và tài liệu

MÔI TRƯỜNG
Runtime, OS/architecture, toolchain và artifact

DEPENDENCIES
Pin trực tiếp, tập resolve/lock theo công cụ, hash nếu áp dụng

CẤU HÌNH
Site, loại danh tính, retry/pagination policy
Không ghi secret

KIỂM CHỨNG
Import, model, request/response, lỗi và kết quả nghiệp vụ

TRIỂN KHAI
Phạm vi, người theo dõi, dấu hiệu cần dừng

PHỤC HỒI
Artifact baseline và phần tài nguyên/output cần đối chiếu

CÒN LẠI
Giới hạn và người chịu trách nhiệm
```

## 18. Tài liệu đối chiếu

Nguồn chính thức để tìm SDK và kiểm tra cách cố định môi trường:

- [Datadog Libraries](https://docs.datadoghq.com/extend/community/libraries/): thư viện chính thức và cộng đồng.
- [Python API client repository](https://github.com/DataDog/datadog-api-client-python): nguồn client và các liên kết.
- [Release 2.62.0](https://github.com/DataDog/datadog-api-client-python/releases/tag/2.62.0): release được dùng trong ví dụ.
- [PyPI 2.62.0](https://pypi.org/project/datadog-api-client/2.62.0/): metadata và artifact phân phối.
- [README tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md): cấu hình và tiện ích theo release.
- [Logs example tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py): tên model và operation.
- [Changelog tại tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/CHANGELOG.md): lịch sử thay đổi.
- [Python version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): ý nghĩa các ràng buộc.
- [pip Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): tái dựng cài đặt.
- [pip Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking và dependency.
- [pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/): giới hạn của việc ghi package đã cài.

Lưu package, release, tập dependency, runtime và artifact cùng bằng chứng kiểm chứng. SDK chính thức giảm công việc giao tiếp API; môi trường được quản lý và quy trình nâng cấp rõ ràng giúp automation vận hành ổn định.
