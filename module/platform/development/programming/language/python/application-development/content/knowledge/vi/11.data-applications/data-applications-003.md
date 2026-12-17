# Phân biệt cache dữ liệu với cache tài nguyên Streamlit và thiết kế khóa tách dữ liệu người dùng

> **Trọng tâm bài học:** Phân biệt cache kết quả dữ liệu với cache đối tượng tài nguyên và chọn phạm vi chia sẻ phù hợp trong Streamlit. **Nguyên tắc cốt lõi:** Chỉ tái sử dụng kết quả khi nguồn, phạm vi dữ liệu và quyền hiện hành đều tương thích; khóa cache không thay thế kiểm tra quyền.

## Mục tiêu học tập

- Phân biệt `st.cache_data`, `st.cache_resource` và `st.session_state` theo đối tượng lưu, khả năng thay đổi và phạm vi chia sẻ.
- Thiết kế bộ đối số cache thể hiện nguồn dữ liệu, tổ chức, người dùng, quyền và bộ lọc có ý nghĩa.
- Tổ chức luồng kiểm tra quyền trước cache và truy vấn có tham số ràng buộc đúng phạm vi.
- Lựa chọn TTL, giới hạn số mục và chiến lược vô hiệu hóa theo yêu cầu độ mới và thu hồi quyền.
- Kiểm chứng tính tách dữ liệu của thiết kế đúng bằng dữ liệu giả, cả khi cache hit và miss.

Trong ứng dụng dữ liệu, một biểu đồ tải nhanh nhưng hiển thị nhầm dữ liệu của người khác là một lỗi nghiêm trọng. Vì vậy, lựa chọn cache không chỉ là quyết định về hiệu năng. Nó còn quyết định đối tượng nào được dùng chung, kết quả nào được phép tái sử dụng và khi nào phải đọc lại dữ liệu.

Bài học này tập trung vào hai lớp thường cùng xuất hiện trong ứng dụng Streamlit: tài nguyên kết nối đến cơ sở dữ liệu hoặc API, và kết quả truy vấn dùng để dựng giao diện. Mục tiêu là chọn đúng `st.cache_data`, `st.cache_resource`, đồng thời thiết kế khóa cache không làm mất ranh giới giữa tổ chức và người dùng.

Người học nên biết hàm Python, đối số, decorator, DataFrame và truy vấn SQL có tham số. Các ví dụ bảo vệ dữ liệu bằng thiết kế phòng ngừa; không sử dụng dữ liệu thật hoặc mô phỏng khai thác rò rỉ.

## 1. Hai câu hỏi khác nhau: giữ kết quả hay giữ đối tượng?

Streamlit thường chạy lại mã ứng dụng khi người dùng tương tác. Một truy vấn chậm không nên bị thực hiện lại chỉ vì người dùng đổi cách trình bày. Tương tự, một mô hình lớn không nên được khởi tạo lại mỗi lần dựng giao diện. Cơ chế cache giúp xử lý cả hai, nhưng theo hai cách khác nhau. [Tổng quan caching của Streamlit](https://docs.streamlit.io/develop/concepts/architecture/caching).

Hãy đặt hai câu hỏi trước khi thêm decorator:

1. **Tôi muốn tái sử dụng một giá trị đã tính?** Ví dụ: bảng doanh thu, dữ liệu JSON đã làm sạch, kết quả dự đoán. Đây thường là cache dữ liệu.
2. **Tôi muốn tiếp tục sử dụng chính đối tượng đã khởi tạo?** Ví dụ: engine quản lý pool kết nối, mô hình đã nạp vào bộ nhớ. Đây thường là cache tài nguyên.

Một màn hình báo cáo có thể dùng cả hai:

```mermaid
flowchart TD
    A["Streamlit chạy lại"] --> B["Kiểm tra quyền hiện hành"]
    B -->|Được phép| C["Tra cache_data bằng khóa đủ phạm vi"]
    B -->|Bị từ chối| H["Dừng, không hiển thị báo cáo"]
    C -->|Hit| E["Nhận bản sao DataFrame"]
    C -->|Miss| D["Lấy engine từ cache_resource"]
    D --> F["Mở connection và truy vấn đúng phạm vi"]
    F --> E
    E --> G["Định dạng và hiển thị trong phiên"]
```

Không đặt nguyên hàm dựng trang vào cache để tránh phải suy nghĩ về các lớp này. Cần nhìn thấy rõ đâu là kiểm tra quyền, đâu là tính toán có thể bỏ qua và đâu là hiển thị.

## 2. So sánh ba công cụ thường bị nhầm lẫn

| Công cụ | Thứ cần giữ | Cách dùng điển hình | Câu hỏi phải kiểm tra |
|---|---|---|---|
| `st.cache_data` | Kết quả dữ liệu, trả về bản sao cho từng lần gọi | DataFrame, danh sách bản ghi, phép biến đổi | Kết quả có phụ thuộc người dùng không? |
| `st.cache_resource` | Chính đối tượng tài nguyên | Engine/pool, mô hình đã nạp | Có an toàn khi nhiều nơi dùng đồng thời không? |
| `st.session_state` | Trạng thái của một phiên | Bộ lọc, bản nháp, lựa chọn giao diện | Khi đổi tài khoản cần bỏ trạng thái nào? |

`st.cache_data` lưu giá trị theo cơ chế tuần tự hóa; `st.cache_resource` giữ đối tượng có thể bị thay đổi tại chỗ. Cache mặc định có phạm vi toàn cục của ứng dụng đang chạy. Các phiên bản hiện hành cũng hỗ trợ `scope="session"` để giới hạn theo phiên; cần đối chiếu API với phiên bản đã khóa trong dự án. [API cache dữ liệu](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data), [API cache tài nguyên](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_resource).

Điểm quan trọng: **bản sao riêng không có nghĩa là nội dung riêng**. Nếu hai người nhận bản sao của cùng một bảng sai phạm vi, dữ liệu vẫn bị chia sẻ sai. Ngược lại, một tài nguyên dùng chung có thể hoàn toàn hợp lý nếu nó không chứa trạng thái riêng của từng người.

`st.session_state` phù hợp với trạng thái qua các lần chạy lại trong một phiên, không phải kho hồ sơ bền vững. Một người có thể mở nhiều phiên; một phiên cũng có thể trải qua việc đăng xuất rồi đăng nhập tài khoản khác. Không đồng nhất “phiên trình duyệt” với “danh tính đã được cấp quyền”. [Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state).

### Ví dụ về sự khác nhau khi sửa kết quả

Với bảng do `st.cache_data` trả về, giao diện có thể thêm một cột phục vụ trình bày vào bản sao đang có. Thay đổi đó không phải cách cập nhật dữ liệu nguồn và không phải cách thay thế nội dung cache cho lần gọi sau.

Với mô hình do `st.cache_resource` trả về, thay đổi thuộc tính của mô hình là thay đổi trên đối tượng dùng lại. Không gắn `current_user`, lịch sử hội thoại riêng hay tùy chọn riêng của một khách hàng vào tài nguyên toàn cục này.

## 3. Thiết kế khóa từ ý nghĩa của kết quả

Về mô hình tư duy, một kết quả cache được nhận diện bởi hàm và các đối số tham gia băm. Thay đổi mã hàm có thể làm cache mất hiệu lực, nhưng không nên coi đó là cách tự động theo dõi mọi thay đổi ở cơ sở dữ liệu, thư viện hoặc dịch vụ phía sau. [Cơ chế kiểm tra hàm và đầu vào](https://docs.streamlit.io/develop/concepts/architecture/caching).

Quy tắc thiết kế của bài học là:

> Chỉ cho phép hai lần gọi dùng chung một mục cache khi cùng một kết quả hợp lệ cho cả hai ngữ cảnh truy cập tại thời điểm sử dụng.

Đây là một điều kiện về nghiệp vụ và quyền truy cập, không chỉ là so sánh hai bộ lọc trên giao diện.

### 3.1. Chọn các chiều của khóa

Giả sử ứng dụng cho nhân viên xem đơn hàng của chính mình trong một tổ chức. Khóa logic có thể gồm:

```text
(
  định_danh_nguồn,
  phiên_bản_cấu_hình_kết_nối,
  phiên_bản_báo_cáo,
  tenant_id,
  user_id,
  phiên_bản_quyền,
  ngày_bắt_đầu,
  ngày_kết_thúc
)
```

| Chiều | Lý do cần xét |
|---|---|
| `tenant_id` | Hai tổ chức có thể có các bộ lọc giống nhau nhưng dữ liệu khác nhau |
| `user_id` | Hai nhân viên trong cùng tổ chức có thể chỉ được xem đơn của mình |
| Phiên bản quyền | Kết quả cũ có thể không còn phù hợp sau thay đổi phạm vi hoặc che cột |
| Khoảng ngày, phân trang, thứ tự | Mọi tham số làm thay đổi tập kết quả cần được phân biệt |
| Nguồn và phiên bản cấu hình | Chuyển cơ sở dữ liệu, tài khoản dịch vụ hoặc môi trường không được dùng nhầm kết quả cũ |
| Phiên bản báo cáo | Thay quy tắc tính hoặc cấu trúc đầu ra có thể cần chủ động tạo không gian cache mới |

Không phải báo cáo nào cũng cần khóa theo người dùng. Danh mục sản phẩm công khai có thể chia sẻ toàn bộ. Báo cáo dùng chung trong một tổ chức có thể khóa theo tổ chức và phạm vi quyền đã chuẩn hóa. Tuy nhiên, chỉ bỏ `user_id` khi đã chứng minh rằng nội dung và quyền xem thực sự giống nhau. Tên vai trò như `manager` thường không đủ: hai người cùng vai trò vẫn có thể được phân công hai vùng khác nhau.

### 3.2. Chuẩn hóa đầu vào, không xóa khác biệt có ý nghĩa

- Dùng mã nội bộ ổn định thay cho tên hiển thị hoặc email có thể đổi.
- Dùng đối tượng `date`, số nguyên và tuple rõ nghĩa thay cho chuỗi ghép tùy ý.
- Nếu tập trạng thái không có thứ tự, có thể chuẩn hóa thành `tuple(sorted(set(statuses)))` sau khi kiểm tra giá trị hợp lệ.
- Nếu thứ tự ảnh hưởng kết quả, chẳng hạn cột sắp xếp hoặc danh sách ưu tiên, phải giữ thứ tự đó.
- Quy định rõ ngày kết thúc có bao gồm hay không; với thời gian cần thống nhất múi giờ.
- Giới hạn khoảng ngày và kích thước trang để không tạo vô hạn tổ hợp cache nặng.

Không dùng `hash()` dựng sẵn làm một mã danh tính bền vững giữa các tiến trình. Cũng không cần tự ghép một chuỗi khóa khi có thể truyền các đối số có tên, dễ kiểm tra hơn.

### 3.3. Những phụ thuộc ẩn cần đưa ra ngoài

Nếu hàm cache đọc người dùng hiện tại từ biến toàn cục, cookie, `st.session_state` hoặc một client có thể đổi tài khoản, chữ ký hàm chưa thể hiện đầy đủ ngữ cảnh kết quả. Hãy giải quyết danh tính bên ngoài rồi truyền các mã phạm vi đã được xác thực vào hàm.

Tham số bắt đầu bằng `_` được Streamlit loại khỏi việc tạo khóa. Vì vậy, tên như `_tenant_id`, `_user_id` hoặc `_permissions` không phù hợp khi các giá trị này quyết định dữ liệu trả về. `hash_funcs` tùy chỉnh cũng phải bảo toàn mọi khác biệt có ý nghĩa; một hàm băm quá đơn giản có thể gom các ngữ cảnh khác nhau thành cùng khóa. [Quy tắc băm đối số](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data).

Loại một `_connection` khỏi khóa chỉ hợp lý khi các đối số còn lại đã mô tả đầy đủ nguồn và phạm vi. Nếu đối tượng kết nối mang tài khoản hoặc quyền khác nhau, chỉ bỏ qua nó không làm các nguồn đó trở nên tương đương.

## 4. Khóa cache không thay thế kiểm tra quyền

Thêm `tenant_id` và `user_id` giúp phân tách kết quả. Nó không chứng minh người đang gọi có quyền dùng hai mã đó. Các giá trị nhận từ widget, URL hoặc yêu cầu phía trình duyệt là đầu vào cần kiểm tra, không phải chứng cứ cấp quyền.

Luồng xử lý nên là:

```text
Danh tính từ cơ chế đăng nhập đáng tin cậy
                  │
                  ▼
Đọc quyền hiện hành và kiểm tra tổ chức được chọn
                  │
                  ▼
Kiểm tra quyền thực hiện thao tác + chuẩn hóa bộ lọc
                  │
                  ▼
Gọi cache bằng ngữ cảnh đã xác thực
          ┌───────┴────────┐
          ▼                ▼
        Hit              Miss
          │                │
          │         Truy vấn có ràng buộc phạm vi
          │                │
          └───────┬────────┘
                  ▼
               Hiển thị
```

**Kiểm tra quyền phải chạy cả khi cache hit.** Phần thân hàm cache có thể không chạy lại khi đã có kết quả. Vì vậy, một lời kiểm tra quyền chỉ đặt bên trong hàm cache không bảo vệ được mọi lần sử dụng.

Ví dụ, quyền xem báo cáo của một nhân viên vừa bị thu hồi. Dù mục cache của người đó vẫn còn trong bộ nhớ, lớp xử lý bên ngoài phải từ chối trước khi tra cứu và hiển thị. Khi người đó vẫn có quyền xem nhưng phạm vi bị thu hẹp, một phiên bản quyền mới giúp tránh tái sử dụng kết quả của phạm vi cũ.

Phiên bản quyền phải do hệ thống quản lý quyền cung cấp và phải thay đổi khi các quy tắc liên quan thay đổi. Không lấy một con số cũ lưu từ lúc đăng nhập rồi mặc định nó luôn hiện hành. Nếu chính dữ liệu phân quyền cũng được cache, cần xác định rõ độ trễ thu hồi quyền mà hệ thống chấp nhận; TTL của báo cáo không giải quyết vấn đề này.

Việc đã gửi dữ liệu đến trình duyệt không thể được hoàn tác chỉ bằng xóa cache phía máy chủ. Với dữ liệu nhạy cảm, thiết kế quyền, xuất tệp và thời hạn truy cập phải được cân nhắc từ đầu.

## 5. Sản phẩm mẫu: engine dùng chung, đơn hàng tách theo người

### 5.1. Phạm vi và điều kiện của ví dụ

Đoạn mã sau minh họa lớp báo cáo, **không phải một ứng dụng đăng nhập hoàn chỉnh**. Nó giả định:

- Ứng dụng đã có cơ chế đăng nhập và dịch vụ phân quyền đáng tin cậy.
- Trước mỗi lần hiển thị, lớp tích hợp lấy lại ngữ cảnh quyền hiện hành và tạo `CurrentAccess` phía máy chủ.
- Mỗi người chỉ được xem đơn hàng do chính mình sở hữu trong tổ chức đang được phép truy cập.
- Cơ sở dữ liệu PostgreSQL có bảng `reporting.orders`, gồm `tenant_id`, `owner_id`, `order_id`, `created_on`, `status`, `total_vnd`. `created_on` là kiểu ngày, không phải timestamp.
- Tài khoản cơ sở dữ liệu của ứng dụng chỉ có quyền đọc cần thiết. Đã cài Streamlit, pandas, SQLAlchemy 2.x và trình điều khiển PostgreSQL phù hợp.
- Cấu hình bí mật phía máy chủ chứa URL kết nối tại `st.secrets["databases"]["orders_reporting"]["url"]`. Không đưa URL chứa mật khẩu vào mã nguồn hoặc giao diện.

Engine quản lý pool là tài nguyên dùng lại; `Connection` lấy ra từ engine có vòng đời trong từng lần truy vấn. Không chia sẻ một `Connection` hoặc một ORM `Session` đang thực hiện giao dịch giữa các phiên. [Vòng đời Engine và Connection trong SQLAlchemy](https://docs.sqlalchemy.org/en/20/core/connections.html).

### 5.2. Mã lớp dữ liệu và hiển thị

```python
from dataclasses import dataclass
from datetime import date

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


@dataclass(frozen=True)
class CurrentAccess:
    tenant_id: str
    user_id: str
    permissions_revision: int
    can_read_own_orders: bool


# Giá trị do cấu hình triển khai phía máy chủ quản lý.
SOURCE_ID = "orders_reporting"
DB_CONFIG_REVISION = "reader-config-v1"
REPORT_VERSION = "own-orders-v1"


@st.cache_resource
def get_engine(source_id: str, db_config_revision: str) -> Engine:
    # db_config_revision cố ý tham gia khóa tài nguyên.
    # Tăng revision khi cấu hình kết nối tương ứng thay đổi.
    url = st.secrets["databases"][source_id]["url"]
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=60, max_entries=256, show_spinner=False)
def read_own_orders(
    source_id: str,
    db_config_revision: str,
    report_version: str,
    tenant_id: str,
    user_id: str,
    permissions_revision: int,
    start_on: date,
    end_on: date,
) -> pd.DataFrame:
    # report_version và permissions_revision là các chiều của khóa,
    # dù không cần xuất hiện trong câu SQL của báo cáo đơn giản này.
    engine = get_engine(source_id, db_config_revision)
    statement = text("""
        SELECT order_id, created_on, status, total_vnd
        FROM reporting.orders
        WHERE tenant_id = :tenant_id
          AND owner_id = :user_id
          AND created_on >= :start_on
          AND created_on < :end_on
        ORDER BY created_on, order_id
        LIMIT 500
    """)
    params = {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "start_on": start_on,
        "end_on": end_on,
    }
    with engine.connect() as connection:
        return pd.read_sql_query(statement, connection, params=params)


def render_own_report(
    access: CurrentAccess,
    start_on: date,
    end_on: date,
) -> None:
    # Hàm này KHÔNG được cache.
    if not access.can_read_own_orders:
        st.error("Bạn không có quyền xem báo cáo này.")
        st.stop()

    if not access.tenant_id or not access.user_id:
        st.error("Không xác định được phạm vi truy cập hợp lệ.")
        st.stop()

    if not start_on < end_on:
        st.warning("Ngày kết thúc phải sau ngày bắt đầu.")
        st.stop()

    if (end_on - start_on).days > 31:
        st.warning("Mỗi lần chỉ xem tối đa 31 ngày.")
        st.stop()

    try:
        frame = read_own_orders(
            source_id=SOURCE_ID,
            db_config_revision=DB_CONFIG_REVISION,
            report_version=REPORT_VERSION,
            tenant_id=access.tenant_id,
            user_id=access.user_id,
            permissions_revision=access.permissions_revision,
            start_on=start_on,
            end_on=end_on,
        )
    except SQLAlchemyError:
        st.error("Chưa thể tải báo cáo. Vui lòng thử lại sau.")
        st.stop()
    st.caption(
        "Báo cáo đơn hàng của bạn. Ngày kết thúc không bao gồm. "
        "Tối đa 500 dòng đầu; kết quả có thể trễ tối đa khoảng một phút "
        "so với nguồn tại thời điểm truy vấn."
    )
    st.dataframe(frame)
```

Ứng dụng thực tế phải nối lớp trên với bộ điều hợp xác thực: xác định người đang đăng nhập, kiểm tra tổ chức được chọn, lấy quyền hiện hành, sau đó mới gọi `render_own_report`. Không tạo `CurrentAccess` bằng cách chép nguyên các mã và cờ quyền từ query parameter hoặc widget.

`frozen=True` chỉ ngăn sửa trường theo cách gán thông thường trong Python. Nó không biến một đối tượng thành chứng thực bảo mật. Điều đáng tin là nguồn tạo ra ngữ cảnh và quy trình kiểm tra quyền, không phải tên lớp hay dataclass.

### 5.3. Vì sao cách chia lớp này quan trọng?

- **Engine không chứa người dùng hiện tại.** Mã nguồn cấu hình được chọn phía máy chủ, còn tổ chức và chủ sở hữu được đưa vào từng truy vấn.
- **Cả hai mã phạm vi đều tham gia khóa và SQL.** Khóa ngăn dùng nhầm kết quả; điều kiện SQL ngăn tải nhầm tập bản ghi khi cache miss.
- **Quyền hiện hành được xác định trước cache.** Một mục cache tồn tại không phải là giấy phép sử dụng nó.
- **Kết quả chỉ có các cột phục vụ báo cáo.** Không tải thừa thông tin cá nhân rồi hy vọng giao diện sẽ luôn ẩn đúng.
- **Bộ lọc ngày có ý nghĩa thống nhất.** Khoảng `[start_on, end_on)` tránh cách hiểu khác nhau giữa khóa và SQL.
- **Phiên bản kết nối xuất hiện ở cả hai lớp.** Khi đổi nguồn hoặc tài khoản dịch vụ, chỉ tạo engine mới nhưng giữ khóa dữ liệu cũ sẽ chưa đủ.

`pool_pre_ping=True` hỗ trợ phát hiện kết nối không còn sống khi lấy từ pool; nó không phải kiểm tra quyền và không bảo đảm mọi lỗi giao dịch sẽ tự phục hồi. [Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html).

Trong hệ thống có nhiều quy tắc hơn, như chia sẻ đơn cho nhóm hoặc giới hạn theo vùng, điều kiện SQL và ngữ cảnh quyền phải mở rộng tương ứng. Không đổi ví dụ thành báo cáo “toàn tổ chức” chỉ bằng cách bỏ điều kiện chủ sở hữu mà không thiết kế lại quyền và khóa.

### 5.4. Hoàn thiện ứng dụng phòng lab từ đầu vào đến màn hình

**Kịch bản:** Nhân viên giả `U1` tại tổ chức giả `T1` xem đơn từ ngày 01/01/2025 đến trước ngày 01/02/2025. Báo cáo chấp nhận cache 60 giây. Môi trường là một PostgreSQL lab riêng, không chứa dữ liệu thật; không chạy phần khởi tạo dưới đây trên cơ sở dữ liệu đang phục vụ nghiệp vụ.

Chuẩn bị Python trong môi trường ảo và một cơ sở dữ liệu PostgreSQL lab trống. Dùng tài khoản quản trị **của lab** để chạy SQL sau đúng một lần. Tài khoản đọc mà ứng dụng sẽ dùng phải được cấp `USAGE` trên schema `reporting` và `SELECT` trên bảng `reporting.orders`; không dùng tài khoản khởi tạo làm tài khoản chạy ứng dụng.

```sql
CREATE SCHEMA reporting;
CREATE TABLE reporting.orders (
    tenant_id text NOT NULL,
    owner_id text NOT NULL,
    order_id text NOT NULL,
    created_on date NOT NULL,
    status text NOT NULL,
    total_vnd bigint NOT NULL CHECK (total_vnd >= 0),
    PRIMARY KEY (tenant_id, order_id)
);
INSERT INTO reporting.orders
    (tenant_id, owner_id, order_id, created_on, status, total_vnd)
VALUES
    ('T1', 'U1', 'O101', DATE '2025-01-02', 'paid', 120000),
    ('T1', 'U1', 'O102', DATE '2025-01-20', 'paid', 80000),
    ('T1', 'U2', 'O201', DATE '2025-01-07', 'paid', 300000),
    ('T2', 'U1', 'O301', DATE '2025-01-08', 'paid', 700000);
```

Lưu **toàn bộ mã ở mục 5.2** vào `app.py`, rồi nối đoạn sau vào cuối chính tệp đó. Bộ điều hợp lab cố định danh tính ở phía máy chủ, không có widget hay URL để tự nhận làm người khác. Nó chỉ thay thế phần đăng nhập trong lab, không được đưa nguyên vào ứng dụng thật.

```python
def get_lab_access() -> CurrentAccess:
    # Chỉ dùng dữ liệu giả trong lab riêng.
    # Bản triển khai thật phải lấy quyền hiện hành từ dịch vụ tin cậy.
    return CurrentAccess(
        tenant_id="T1",
        user_id="U1",
        permissions_revision=1,
        can_read_own_orders=True,
    )


def main() -> None:
    st.title("Báo cáo đơn hàng của tôi — dữ liệu giả")
    access = get_lab_access()  # Chạy lại trước mỗi lần render.
    start_on = st.date_input("Từ ngày", value=date(2025, 1, 1))
    end_on = st.date_input("Đến trước ngày", value=date(2025, 2, 1))
    render_own_report(access, start_on, end_on)


if __name__ == "__main__":
    main()
```

Đặt URL kết nối thật của **tài khoản chỉ đọc lab** tại `.streamlit/secrets.toml`, trong mục `[databases.orders_reporting]` với khóa `url`. Dạng URL là `postgresql+psycopg://USER:PASSWORD@HOST:PORT/DBNAME`; thay các thành phần bằng cấu hình lab và mã hóa ký tự đặc biệt theo quy tắc URL. Không commit tệp secrets. Khi chạy từ thư mục chứa `app.py` và `.streamlit`, dùng:

```bash
python -m pip install streamlit pandas "SQLAlchemy>=2,<3" "psycopg[binary]>=3,<4"
streamlit run app.py
```

Các lệnh trên là hướng dẫn chạy cho người học; sau khi xác nhận môi trường hoạt động, khóa phiên bản phụ thuộc của dự án để lần triển khai sau có thể tái lập. Ví dụ chính không cần `scope`; riêng ví dụ phạm vi phiên ở mục 6 cần bản Streamlit hỗ trợ tham số đó.

**Đầu ra nghiệm thu:** Với bộ lọc mặc định, bảng có đúng hai dòng sau theo thứ tự; tổng kiểm tra bên ngoài bảng là `200000` VND. Hai đơn của chủ sở hữu hoặc tổ chức khác không thuộc kết quả hợp lệ.

| order_id | created_on | status | total_vnd |
|---|---|---|---:|
| O101 | 2025-01-02 | paid | 120000 |
| O102 | 2025-01-20 | paid | 80000 |

Giữ nguyên bộ lọc và cho ứng dụng chạy lại trong TTL thì kết quả vẫn là hai dòng này. Để kiểm tra đường hit một cách chắc chắn, dùng bộ đếm truy vấn trong repository giả như mục 10, không kết luận chỉ từ tốc độ hiển thị.

**Nhánh biên và ngoại lệ:** Đổi ngày kết thúc thành 01/01/2025 phải nhận cảnh báo và dừng trước lời gọi cache; đổi thành 02/02/2025 cũng bị từ chối vì vượt 31 ngày. Khoảng `[01/03/2025, 02/03/2025)` hợp lệ nhưng trả bảng rỗng, không được lấy kết quả tháng một để thay thế. Với ca kiểm thử quyền bị thu hồi, bộ điều hợp quyền giả trả `can_read_own_orders=False` trước lần render kế tiếp, và giao diện phải dừng bằng thông báo từ chối ngay cả khi khóa cũ còn trong cache.

Các quyết định ở mục 5.3 giải thích thiết kế của sản phẩm này: một pool dùng chung nhưng không chứa danh tính, cùng phạm vi xuất hiện trong khóa lẫn SQL, và kiểm tra quyền nằm ở đường gọi không được cache. Cấu hình kết nối lỗi cần được chẩn đoán phía máy chủ; không đưa URL chứa mật khẩu hoặc chi tiết lỗi cơ sở dữ liệu ra màn hình người dùng.

## 6. Chọn phạm vi chia sẻ nhỏ nhất cần thiết

Có ba quyết định độc lập:

1. Tài nguyên có thể dùng chung không?
2. Kết quả có thể dùng chung không?
3. Ai được sử dụng kết quả ở lần truy cập hiện tại?

Một engine dùng chung không buộc mọi người dùng chung một DataFrame. Một DataFrame đã tách theo người cũng không buộc mỗi người phải có riêng một pool kết nối.

Với dữ liệu chỉ phục vụ một phiên, các phiên bản hỗ trợ phạm vi phiên cho phép viết:

```python
@st.cache_data(scope="session", ttl=120, max_entries=8)
def summarize_private_upload(
    owner_id: str,
    content: bytes,
    parser_version: str,
) -> dict[str, int]:
    # Ví dụ chỉ đếm dữ liệu văn bản đã được lớp tiếp nhận giới hạn kích thước.
    text_value = content.decode("utf-8")
    return {
        "lines": len(text_value.splitlines()),
        "characters": len(text_value),
    }
```

Đây là lựa chọn giảm phạm vi tái sử dụng, không phải thay thế xác thực. Lớp gọi vẫn phải kiểm tra người hiện tại được xử lý tệp đó. `owner_id` cần đến từ danh tính đã kiểm tra, không từ tên tệp. Nếu cùng một phiên đổi tài khoản, phạm vi phiên không tự thể hiện thay đổi danh tính trong mọi kết quả mà ứng dụng giữ.

Ở bản Streamlit chưa hỗ trợ `scope`, có thể quản lý kết quả riêng trong `st.session_state` hoặc không cache tác vụ nhạy cảm. Khi lưu thủ công, ứng dụng phải tự quản lý khóa, thời điểm hết hạn, giới hạn bộ nhớ và dọn trạng thái khi danh tính đổi.

Không dùng tên tệp làm định danh duy nhất: hai tệp cùng tên có thể có nội dung khác nhau. Nếu thay nội dung bytes bằng digest để giảm chi phí xử lý khóa, vẫn giữ phạm vi chủ sở hữu và dùng thuật toán băm nội dung phù hợp. Bản thân digest không chứng minh quyền sở hữu tệp.

## 7. Dữ liệu còn mới và dữ liệu còn được phép xem là hai việc khác nhau

### 7.1. TTL và giới hạn dung lượng

`ttl=60` là chính sách thời gian cho một mục cache, không phải một tác vụ nền tự truy vấn lại mỗi phút. `max_entries` giới hạn số mục, không trực tiếp giới hạn tổng RAM. Ngoài ra, tài liệu Streamlit lưu ý TTL của cache dữ liệu bị bỏ qua khi bật lưu bền bằng `persist="disk"` hoặc `persist=True`; không kết hợp các tùy chọn rồi mặc định dữ liệu sẽ được loại đúng hạn. [Các tham số cache dữ liệu](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data).

Trong ví dụ đơn hàng, 60 giây là mức chấp nhận trễ cho báo cáo, không phải cam kết về độ mới của cơ sở dữ liệu sao chép phía sau. Nếu nguồn đã trễ hai phút, cache không thể làm nó mới hơn. Hệ thống cần số liệu chính xác tức thời nên truy vấn trực tiếp ở thao tác quyết định thay vì dựa vào bảng xem trước có cache.

Ước lượng số mục tiềm năng:

```text
Số người dùng × số ngữ cảnh quyền × số tổ hợp bộ lọc × số phiên bản còn tồn tại
```

Ví dụ giả định 100 người, mỗi người tạo 12 khoảng lọc khác nhau, mỗi kết quả khoảng 2 MB: chỉ phần dữ liệu đã xấp xỉ 2,4 GB nếu giữ đủ 1.200 mục. Bộ nhớ thực tế còn có đối tượng Python, bản sao tại nơi gọi và các tài nguyên khác. `max_entries=256` làm giới hạn số mục nhỏ hơn, nhưng không bảo đảm một ngân sách RAM cố định.

### 7.2. Vô hiệu hóa sau cập nhật

Sau khi cập nhật dữ liệu thành công, có thể:

- Chấp nhận kết quả cũ trong TTL đã công bố nếu nghiệp vụ cho phép.
- Xóa các mục liên quan mà ứng dụng biết chính xác.
- Dùng phiên bản tập dữ liệu do backend quản lý, đưa phiên bản đó vào khóa.
- Bỏ cache ở đường đọc yêu cầu nhất quán cao.

Ví dụ xóa đúng một tổ hợp trong ứng dụng ở trên:

```python
read_own_orders.clear(
    source_id=SOURCE_ID,
    db_config_revision=DB_CONFIG_REVISION,
    report_version=REPORT_VERSION,
    tenant_id=access.tenant_id,
    user_id=access.user_id,
    permissions_revision=access.permissions_revision,
    start_on=start_on,
    end_on=end_on,
)
```

Lệnh này chỉ xóa tổ hợp được chỉ định. Một đơn hàng có thể xuất hiện trong nhiều khoảng ngày đã cache, nên xóa một tổ hợp không phải là xóa mọi báo cáo chịu ảnh hưởng. `read_own_orders.clear()` có phạm vi rộng hơn, còn `st.cache_data.clear()` ảnh hưởng cache dữ liệu của nhiều hàm. Không gắn thao tác xóa toàn bộ cache vào nút đăng xuất thông thường của mọi người. [API xóa cache](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data).

Tăng phiên bản khóa ngăn lần gọi mới dùng lại khóa cũ nhưng không đồng nghĩa dữ liệu cũ đã được xóa vật lý. Chính sách lưu giữ và xóa dữ liệu cần xử lý cả cache lưu đĩa, bản sao và hệ thống lưu trữ liên quan.

### 7.3. Khi quyền thay đổi hoặc đăng xuất

Khi đăng xuất hay đổi tài khoản, bỏ bảng xem trước, bản nháp và lựa chọn riêng đang giữ trong phiên. Khi quyền thay đổi, lấy lại quyền hiện hành trước lần hiển thị tiếp theo. Không chỉ xóa DataFrame rồi tiếp tục tin vào một ngữ cảnh quyền cũ.

Với yêu cầu thu hồi quyền nghiêm ngặt giữa lúc đang tính báo cáo, cần có quyết định ủy quyền gần thời điểm trả kết quả hoặc một backend kiểm soát việc truy cập theo chính sách thích hợp. Cache không tự giải quyết cuộc đua giữa cập nhật quyền và một yêu cầu đang chạy.

## 8. Tài nguyên dùng chung phải không mang trạng thái riêng ngoài ý muốn

`st.cache_resource` phù hợp với đối tượng đắt tiền, không có nghĩa mọi đối tượng kết nối đều an toàn để chia sẻ. Tài nguyên toàn cục phải chịu được truy cập đồng thời; có thể dùng tài nguyên theo phiên nếu cần cô lập hơn. [Yêu cầu về tài nguyên cache](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_resource).

Một số nguyên tắc thiết kế:

- Với cơ sở dữ liệu, ưu tiên engine/pool phù hợp; lấy connection hoặc transaction theo từng thao tác rồi trả lại đúng cách.
- Với client API, không đổi một thuộc tính như `client.token` theo người đang dùng nếu client được chia sẻ. Dùng ngữ cảnh yêu cầu riêng theo tài liệu của SDK hoặc tài nguyên riêng với khóa phạm vi đầy đủ.
- Với mô hình dùng chung, truyền đầu vào và tùy chọn theo lần suy luận. Nếu thư viện không bảo đảm an toàn đồng thời, cần cơ chế đồng bộ hoặc worker riêng; không giả định decorator tự sửa điều đó.
- Nếu dùng trạng thái tenant trên kết nối cơ sở dữ liệu, phải hiểu chính xác vòng đời transaction và cơ chế đặt lại khi trả về pool. Không để một kết nối còn mang ngữ cảnh người trước được cấp cho người sau.
- Khi đổi cấu hình tài nguyên, lên kế hoạch giải phóng tài nguyên cũ. Xóa tham chiếu cache không phải bằng chứng mọi socket hoặc connection đang được sử dụng đã đóng ngay.

Đừng cache thao tác ghi như tạo đơn, gửi email hay ghi nhận thanh toán để “tránh chạy lại”. Cache có thể bỏ qua lần thực thi cần thiết; khi cache hết hạn hoặc tiến trình khởi động lại, thao tác lại có thể chạy. Với nghiệp vụ cần chống lặp, thiết kế tính lũy đẳng ở dịch vụ và cơ sở dữ liệu.

Cũng nên giữ lệnh dựng giao diện ngoài hàm cache. Kết quả cần cache là dữ liệu; thông báo cấp quyền, tên người xem và quyết định hiển thị thuộc luồng giao diện hiện hành.

## 9. Bảo vệ nơi lưu cache và vận hành nhiều bản sao

Cache chứa dữ liệu nhạy cảm vẫn là một nơi lưu dữ liệu nhạy cảm. Không ghi access token hoặc mật khẩu vào log để quan sát khóa. Không dùng tên người dùng trong chỉ số giám sát có nhãn không giới hạn. Chỉ ghi những mã nội bộ tối thiểu cần cho chẩn đoán và kiểm soát ai được đọc chúng.

`st.cache_data` sử dụng pickle. Chỉ khôi phục dữ liệu cache từ nơi tin cậy và bảo vệ quyền ghi thư mục cache; không nhận tệp pickle do người dùng tải lên để dùng như một mục cache. Đây là ranh giới tin cậy cần phòng ngừa, không phải một định dạng trao đổi dữ liệu an toàn cho đầu vào bất kỳ. [Cảnh báo về tuần tự hóa](https://docs.streamlit.io/develop/concepts/architecture/caching).

Không coi cache trong một tiến trình là dịch vụ cache phân tán dùng chung cho mọi replica. Khi triển khai nhiều bản sao, cần xác định cache nào ở từng nơi, cách phát tán sự kiện vô hiệu hóa và cách xử lý dữ liệu nguồn thay đổi. Một lệnh `.clear()` ở một bản sao không phải giao thức xóa toàn cụm.

Nếu cần vô hiệu hóa đồng bộ trên nhiều bản sao, có thể quản lý phiên bản dữ liệu tập trung hoặc đưa cache vào một dịch vụ được thiết kế cho mục đích đó. Dù dùng công cụ nào, khóa vẫn phải chứa đúng phạm vi và đường đọc vẫn phải kiểm tra quyền.

Các chỉ số hữu ích gồm thời gian truy vấn khi miss, thời gian trả kết quả khi hit, lượng mục cache, bộ nhớ tiến trình và độ trễ dữ liệu quan sát được. Tỷ lệ hit cao không phải thành công nếu nguyên nhân là gom nhầm mọi người vào một khóa quá rộng.

## 10. Kiểm tra thiết kế bằng dữ liệu giả trước khi triển khai

Dùng hai tổ chức giả `T1`, `T2`; tại `T1` có hai người giả `U1`, `U2`. Chuẩn bị các đơn có mã khác nhau, không dùng dữ liệu khách hàng thật. Mục tiêu là xác nhận bất biến tách dữ liệu của thiết kế đúng, không tái hiện một ứng dụng cố ý có lỗi.

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Cùng người, cùng tổ chức, cùng quyền và khoảng ngày | Có thể tái sử dụng kết quả nếu còn hiệu lực |
| `U1` và `U2` cùng `T1`, cùng khoảng ngày | Kết quả vẫn tách theo chủ sở hữu |
| Cùng mã người nhưng khác tổ chức trong mô hình cho phép mã cục bộ | Không dùng chung kết quả |
| Người dùng chọn tổ chức mình không thuộc về | Bị từ chối trước khi truy cập cache báo cáo |
| Quyền xem báo cáo bị thu hồi sau lần xem đầu | Lần hiển thị kế tiếp bị từ chối dù cache còn dữ liệu |
| Phạm vi quyền thay đổi nhưng vẫn được xem | Lần gọi dùng ngữ cảnh và phiên bản quyền mới |
| Đổi bộ lọc hoặc phiên bản cấu hình kết nối | Không dùng nhầm mục của ngữ cảnh cũ |
| Sửa bản DataFrame nhận về để trình bày | Không làm thay đổi báo cáo ở lần gọi khác |
| Hai phiên truy vấn đồng thời | Không chia sẻ connection đang mở hoặc trạng thái riêng |
| Đăng xuất rồi đăng nhập tài khoản khác trong cùng phiên | Không giữ lại bảng và trạng thái riêng của tài khoản trước |
| Nhiều replica | Chính sách hết hạn và vô hiệu hóa hoạt động theo thiết kế đã công bố |

Kiểm tra cả đường hit lẫn miss. Có thể dùng bộ đếm ở lớp repository giả để xác định khi nào truy vấn được gọi, thay vì suy đoán từ việc trang hiển thị nhanh. Phần kiểm tra quyền nên có bộ đếm riêng để xác nhận nó vẫn chạy ở lần đọc từ cache.

Tách kiểm thử quyền của lớp gọi khỏi kiểm thử tham số SQL và khỏi kiểm thử cache. Cách này giúp phân biệt ba lỗi khác nhau: danh tính đầu vào sai, truy vấn không đủ điều kiện, hoặc tái sử dụng kết quả sai phạm vi.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| 1. Chỉ khóa báo cáo riêng theo khoảng ngày | Bỏ sót tổ chức hoặc chủ sở hữu làm các ngữ cảnh không tương đương có thể dùng chung kết quả | Truyền `tenant_id`, `user_id` đã xác thực và phiên bản quyền bằng đối số được băm; ràng buộc cùng phạm vi trong SQL. Kiểm chứng bằng các tập dữ liệu giả có đầu ra kỳ vọng riêng. |
| 2. Chỉ kiểm tra quyền bên trong hàm cache | Khi hit, thân hàm có thể bị bỏ qua nên quyết định cấp quyền không được đánh giá lại | Đặt kiểm tra quyền hiện hành ở hàm gọi không cache trước mỗi lần dùng kết quả; bộ đếm kiểm tra quyền phải tăng ở cả hit lẫn miss. |
| 3. Dùng `_user_id` để tránh xử lý băm | Dấu gạch dưới loại tham số khỏi khóa dù nó quyết định kết quả | Đổi thành `user_id` có kiểu ổn định, không loại các chiều phạm vi khỏi băm. Chỉ bỏ `_connection` khi nguồn và phạm vi đã được mô tả đầy đủ bởi đối số khác. |
| 4. Gắn token hay `current_user` lên client được `cache_resource` toàn cục trả về | Một đối tượng bị sửa tại chỗ và chia sẻ đồng thời có thể mang trạng thái riêng sang yêu cầu khác | Giữ tài nguyên chung không mang danh tính, truyền thông tin theo từng yêu cầu theo hợp đồng SDK; nếu không hỗ trợ, dùng tài nguyên riêng với vòng đời và phạm vi phù hợp. |
| 5. Coi TTL là cơ chế thu hồi quyền hoặc lịch tự tải lại | TTL chỉ điều khiển thời hạn tái sử dụng dữ liệu theo cấu hình, không tái xác thực người dùng hay tự chạy mọi phút | Tách chính sách độ mới khỏi quyết định quyền; lấy quyền hiện hành trước đọc, tăng phiên bản phạm vi khi cần. Nếu dùng cache đĩa, kiểm tra tương tác giữa `persist` và TTL. |
| 6. Xóa một bộ lọc rồi cho rằng mọi báo cáo ở mọi replica đều đã mới | Một bản ghi có thể thuộc nhiều khoảng lọc và mỗi replica có cache riêng | Liệt kê các khóa chịu ảnh hưởng hoặc dùng phiên bản dữ liệu tập trung; kiểm tra trên từng replica và công bố độ trễ còn lại. Không xóa cache toàn cục theo mỗi lần đăng xuất. |

Các lỗi trên dùng để rà soát thiết kế phòng ngừa. Không tạo một ứng dụng cố ý sai hay dùng dữ liệu thật để chứng minh rò rỉ.

## Bài thực hành

### Bài 1. Chọn nơi lưu theo đối tượng

Đầu vào gồm: danh mục tiền tệ công khai tải từ API, engine PostgreSQL có pool không mang người dùng hiện tại, bộ lọc ngày đang chọn trong một phiên, và bảng tổng hợp đơn của riêng `T1/U1`. Engine được thư viện cho phép dùng đồng thời; danh mục chấp nhận trễ một ngày, bảng riêng chấp nhận trễ 60 giây.

**Đầu ra:** Lập bảng bốn dòng, mỗi dòng ghi công cụ lưu, phạm vi chia sẻ và các chiều khóa tối thiểu nếu có cache. Nêu vì sao không dùng một công cụ cho cả bốn đối tượng.

### Bài 2. Thiết kế và so sánh khóa hợp lệ

Một báo cáo riêng lọc theo tập trạng thái không có thứ tự. Nguồn, phiên bản cấu hình và phiên bản báo cáo của bốn yêu cầu đều giống nhau; khoảng ngày đều là `[01/01/2025, 01/02/2025)`.

| Yêu cầu | tenant_id | user_id | permissions_revision | statuses |
|---|---|---|---:|---|
| A | T1 | U1 | 5 | paid, pending |
| B | T1 | U1 | 5 | pending, paid, paid |
| C | T1 | U2 | 5 | paid, pending |
| D | T2 | U1 | 6 | paid, pending |

Các trạng thái trên đều hợp lệ. **Đầu ra:** Viết một cấu trúc khóa logic có tên các chiều, quy tắc chuẩn hóa trạng thái và nhóm yêu cầu được phép dùng chung một mục. Giải thích vì sao việc dùng chung khóa vẫn đòi hỏi kiểm tra quyền riêng cho từng lần gọi.

### Bài 3. Lập tiêu chí kiểm chứng biên và cache hit

Repository giả chỉ có các bản ghi đã nêu ở mục 5.4. Quyền giả ban đầu cho phép `T1/U1`; cache báo cáo bắt đầu rỗng, các lần gọi diễn ra trong 10 giây và không có tiến trình khác xen vào. Đường gọi đúng luôn kiểm tra quyền trước rồi mới kiểm tra ngày và gọi cache. Theo dõi hai bộ đếm độc lập: `AUTH` tăng mỗi lần đánh giá quyền; `QUERY` tăng mỗi lần thực sự truy vấn repository.

Thực hiện lần lượt bốn ca: (1) khoảng mặc định `[01/01/2025, 01/02/2025)`; (2) lặp cùng yêu cầu; (3) ngày đầu bằng ngày cuối là 01/01/2025; (4) bộ quyền giả chuyển sang từ chối trước khi yêu cầu lại khoảng mặc định. Không thay đổi khóa hay làm sai thiết kế để thử lỗi.

**Đầu ra:** Bảng bốn dòng ghi kết quả màn hình, `AUTH` và `QUERY` tích lũy sau mỗi ca. Nêu thêm kết quả mong đợi của một ca độc lập dùng khoảng hợp lệ nhưng không có đơn trong tháng ba.

### Bài 4. Tổng hợp chính sách cho ba nhóm dữ liệu

Một ứng dụng cho ba nhóm xem dữ liệu:

1. Mọi người xem danh mục tỉnh/thành công khai.
2. Mỗi doanh nghiệp xem báo cáo tổng hợp doanh thu của chính doanh nghiệp đó. Hai người trong cùng doanh nghiệp chỉ được dùng chung kết quả khi có cùng phạm vi cửa hàng được phép xem.
3. Mỗi nhân viên xem ghi chú cá nhân của mình. Ghi chú có thể được sửa từ một ứng dụng khác.

Một mô hình phân loại văn bản nạp mất nhiều thời gian, dùng chung bộ trọng số và không giữ lịch sử riêng của người dùng. Ghi chú chấp nhận trễ tối đa 30 giây ở nguồn đọc trực tiếp; quyền bị thu hồi phải được áp dụng ở lần đọc kế tiếp. Ứng dụng dự kiến chạy hai replica.

**Đầu ra:** Một bảng quyết định cho ba nhóm và mô hình, gồm: dùng `cache_data` hay cân nhắc `cache_resource`, các chiều khóa, vị trí kiểm tra quyền và chính sách độ mới. Kèm đoạn mô tả cách phản ánh sửa ghi chú từ ứng dụng khác và cách phối hợp hai replica. Không cần mã đăng nhập hoặc mô phỏng khai thác.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

| Đối tượng | Công cụ và phạm vi | Khóa / lý do |
|---|---|---|
| Danh mục tiền tệ | `cache_data`, có thể chia sẻ toàn ứng dụng, TTL 86400 giây nếu chính sách nguồn cho phép | Nguồn và phiên bản định dạng; thêm ngôn ngữ hoặc bộ lọc nếu chúng làm thay đổi kết quả. Không cần danh tính vì dữ liệu công khai như nhau. |
| Engine | `cache_resource`, chia sẻ khi thật sự an toàn đồng thời | Nguồn và phiên bản cấu hình kết nối; giữ chính đối tượng pool thay vì tuần tự hóa nó. |
| Bộ lọc ngày | `session_state`, riêng phiên | Không phải cache tính toán; dọn hoặc đặt lại giá trị riêng khi đổi tài khoản. |
| Bảng đơn riêng | `cache_data`, TTL 60, khóa tách phạm vi | Nguồn, phiên bản cấu hình/báo cáo, tenant, user, phiên bản quyền và khoảng ngày. Dùng bản sao dữ liệu không tự tạo ranh giới quyền, nên vẫn phải kiểm tra quyền. |

Không dùng cùng một công cụ vì pool cần danh tính đối tượng, dữ liệu cần giá trị có thể sao chép, còn widget cần trạng thái phiên chứ không cần tái sử dụng tính toán.

**Bài 2.** Khóa logic là `(source_id, db_config_revision, report_version, tenant_id, user_id, permissions_revision, start_on, end_on, statuses_normalized)`. Sau kiểm tra giá trị hợp lệ, chuẩn hóa tập trạng thái bằng `tuple(sorted(set(statuses)))`. A và B cùng nhóm vì tập trạng thái bằng nhau và các chiều còn lại giống nhau. C có chủ sở hữu khác; D khác tổ chức và phiên bản quyền, nên mỗi yêu cầu đó có khóa riêng. Chuẩn hóa chỉ bỏ thứ tự và phần tử trùng vì đề xác nhận chúng không có ý nghĩa. Kiểm tra quyền vẫn chạy mỗi lần vì trùng khóa chỉ mô tả kết quả, không xác nhận người đang gọi còn được phép xem.

**Bài 3.**

| Ca | Kết quả màn hình | AUTH tích lũy | QUERY tích lũy |
|---|---|---:|---:|
| 1 | Hai đơn O101, O102 | 1 | 1 |
| 2 | Vẫn hai đơn, có thể lấy từ cache | 2 | 1 |
| 3 | Cảnh báo ngày không hợp lệ, dừng | 3 | 1 |
| 4 | Từ chối quyền, không hiển thị báo cáo | 4 | 1 |

Ca 2 chứng minh kiểm tra quyền vẫn chạy ở hit; ca 3 và 4 không cần đọc dữ liệu. Ca độc lập `[01/03/2025, 02/03/2025)` với quyền cho phép trả bảng rỗng đúng cấu trúc; nếu cache của ca đó rỗng, truy vấn tăng một lần. Rỗng là kết quả hợp lệ, không phải lý do dùng lại bảng của khoảng khác.

**Bài 4.**

| Loại | Cache và khóa | Quyền và độ mới |
|---|---|---|
| Danh mục công khai | `cache_data`; nguồn, phiên bản dữ liệu/định dạng và bộ lọc có nghĩa | Kiểm tra điều kiện truy cập của nguồn nếu có; chọn TTL theo lịch cập nhật, không bắt buộc khóa theo người. |
| Doanh thu doanh nghiệp | `cache_data`; tổ chức, tập cửa hàng chuẩn hóa, phiên bản quyền/chính sách, bộ lọc, nguồn và phiên bản báo cáo | Quyền hiện hành trước cache. Không chỉ khóa theo tên vai trò. Nếu chưa chứng minh tương đương dữ liệu và quyền, giữ thêm user ID là lựa chọn thận trọng. |
| Ghi chú riêng | `cache_data` nếu chấp nhận độ trễ; khóa theo tổ chức/người dùng, nguồn, phiên bản quyền và bộ lọc | Kiểm tra chủ sở hữu và quyền mỗi lần. TTL không quá 30 giây với nguồn trực tiếp, không bật persist làm bỏ qua TTL, hoặc dùng phiên bản dữ liệu có thẩm quyền. |
| Mô hình phân loại | `cache_resource` nếu thư viện bảo đảm suy luận đồng thời an toàn; khóa theo phiên bản trọng số và cấu hình khởi tạo | Không giữ lịch sử riêng trên mô hình. Nếu cache kết quả suy luận, dùng `cache_data` với phiên bản mô hình, đầu vào và phạm vi riêng tư phù hợp. |

Với ghi chú thay đổi từ ứng dụng khác, chỉ gọi `.clear()` sau thao tác ghi trong Streamlit là chưa đủ. TTL ngắn tại cả hai replica cho phép trễ trong ngân sách đã nêu nếu nguồn đọc không trễ; nếu yêu cầu mới ngay sau ghi, dùng phiên bản dữ liệu tập trung được đọc hiện hành trước cache hoặc sự kiện vô hiệu hóa đến mọi replica. Phải tính cả độ trễ truyền sự kiện, nguồn và yêu cầu đang xử lý vào cam kết, không coi một `.clear()` cục bộ là xóa toàn cụm. Mọi đường đọc dữ liệu riêng đi qua kiểm tra quyền hiện hành, vì độ mới dữ liệu và thu hồi quyền là hai chính sách khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mỗi lần gọi nhận một bản sao từ `cache_data` vẫn chưa bảo đảm hai người chỉ thấy dữ liệu của mình?
2. Điểm khác biệt quan trọng giữa cache engine/pool và cache một `Connection` đang mở là gì?
3. Khi nào có thể bỏ `user_id` khỏi khóa của báo cáo dùng chung trong tổ chức?
4. Điều gì xảy ra nếu quyền của người dùng đổi nhưng phiên bản quyền trong đối số vẫn lấy từ lúc đăng nhập?
5. `ttl=60` có đồng nghĩa truy vấn tự chạy mỗi phút không? Cần chú ý gì khi dùng `persist="disk"`?
6. Vì sao `scope="session"` và `session_state` vẫn cần xử lý khi cùng một phiên đổi tài khoản?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **Bản sao chỉ tách đối tượng có thể sửa, không tách ý nghĩa dữ liệu.** Nếu khóa không phân biệt phạm vi, nhiều người vẫn nhận các bản sao của cùng một bảng không phù hợp; cần khóa đúng và kiểm tra quyền ở ngoài cache.
2. **Engine quản lý việc cấp phát kết nối, còn connection có vòng đời thao tác/giao dịch.** Dùng pool an toàn đồng thời rồi lấy connection theo từng truy vấn giúp tránh trộn trạng thái giao dịch; decorator không biến connection dùng chung thành an toàn.
3. **Chỉ khi đã chứng minh tập dữ liệu, cột được phép xem và chính sách truy cập tương đương.** Khóa vẫn phải thể hiện tổ chức, phạm vi được chuẩn hóa, phiên bản chính sách, nguồn và bộ lọc; cùng tên vai trò chưa đủ bằng chứng.
4. **Khóa có thể vẫn trỏ đến kết quả của phạm vi quyền cũ.** Cần lấy quyền hiện hành từ nguồn tin cậy trước sử dụng và thay đổi revision khi chính sách liên quan đổi; tăng revision tùy ý ở phía người dùng không tạo ra quyền.
5. **Không.** TTL giới hạn thời hạn tái sử dụng; lần truy cập phù hợp sau hết hạn mới cần tính lại theo cách chạy thông thường. Theo API, TTL bị bỏ qua khi dùng persist trên đĩa, nên phải đối chiếu cấu hình với cam kết độ mới thay vì chỉ nhìn con số 60.
6. **Phiên không phải danh tính.** Tài khoản mới có thể kế thừa bảng xem trước hay lựa chọn riêng còn giữ trong phiên; phải dọn trạng thái nhạy cảm, lấy lại quyền và đưa phạm vi danh tính đúng vào lời gọi tiếp theo.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi hàm đã phân loại rõ là cache giá trị, cache tài nguyên hay chỉ giữ trạng thái phiên; không cache thao tác ghi có tác dụng phụ.
- [ ] Danh tính, tổ chức và quyền hiện hành được lấy phía máy chủ từ nguồn tin cậy, không tin trực tiếp widget hoặc query parameter.
- [ ] Kiểm tra quyền vẫn chạy trước mọi lần dùng kết quả, bao gồm cache hit và lần gọi sau thu hồi quyền.
- [ ] Mọi chiều làm thay đổi kết quả có trong khóa: nguồn, cấu hình, phạm vi dữ liệu/quyền, bộ lọc và phiên bản thích hợp; không bị bỏ qua bởi tiền tố `_` hoặc hàm băm tùy chỉnh.
- [ ] SQL dùng tham số và ràng buộc cả tổ chức lẫn chủ sở hữu theo chính sách; chỉ trả cột cần thiết bằng tài khoản cơ sở dữ liệu đủ quyền tối thiểu.
- [ ] Bộ lọc ngày, giá trị rỗng, giới hạn 31 ngày và quy tắc ngày kết thúc loại trừ đã có kết quả kiểm chứng; tập trạng thái chỉ được chuẩn hóa sau kiểm tra hợp lệ.
- [ ] Tài nguyên dùng chung không mang token/danh tính thay đổi theo người; thread safety, vòng đời connection và giải phóng tài nguyên đã được xem xét.
- [ ] TTL, cấu hình persist, số mục và kích thước dữ liệu được đối chiếu với độ mới cùng ngân sách RAM; có giới hạn cho bộ lọc tạo khóa.
- [ ] Thay đổi dữ liệu từ ứng dụng khác và nhiều replica có chính sách hết hạn/vô hiệu hóa rõ ràng; không giả định `.clear()` cục bộ có hiệu lực toàn cụm.
- [ ] Đăng xuất/đổi tài khoản dọn bảng và bản nháp riêng trong phiên; secrets, cache đĩa và log được bảo vệ, kiểm thử chỉ dùng dữ liệu giả.

## Kết luận

Chọn cache dữ liệu khi muốn giữ kết quả; chọn cache tài nguyên khi muốn dùng lại chính đối tượng. Sau đó thiết kế phạm vi chia sẻ và khóa theo ý nghĩa nghiệp vụ, không theo số lượng tham số tối thiểu để chương trình chạy.

Một thiết kế tốt giữ được bốn điều cùng lúc: kết quả đúng người, truy vấn đúng phạm vi, quyền được kiểm tra ở mỗi lần sử dụng và dữ liệu có chính sách hết hạn rõ ràng. Chỉ tối ưu tỷ lệ cache hit sau khi các điều kiện đó đã được bảo đảm.

## Tài liệu tham khảo

1. [Streamlit — Caching overview](https://docs.streamlit.io/develop/concepts/architecture/caching): Tra mô hình chạy lại, lựa chọn hai loại cache, rủi ro thay đổi đối tượng và ranh giới tin cậy của dữ liệu tuần tự hóa.
2. [Streamlit — st.cache_data](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data): Tra đối số tham gia băm, TTL, persist, scope, giới hạn số mục và cách xóa cache dữ liệu.
3. [Streamlit — st.cache_resource](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_resource): Tra phạm vi chia sẻ đối tượng, yêu cầu an toàn đồng thời và tùy chọn vòng đời tài nguyên theo phiên bản đang dùng.
4. [Streamlit — st.session_state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state): Tra vòng đời trạng thái phiên và cách đọc, đặt, xóa trạng thái giao diện.
5. [SQLAlchemy 2.0 — Working with Engines and Connections](https://docs.sqlalchemy.org/en/20/core/connections.html): Tra cách lấy connection theo thao tác, quản lý transaction và giải phóng engine.
6. [SQLAlchemy 2.0 — Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html): Tra cơ chế pool, pre-ping và việc đặt lại trạng thái kết nối khi trả về pool.
