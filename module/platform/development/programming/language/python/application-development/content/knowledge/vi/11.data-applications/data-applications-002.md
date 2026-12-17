# Tổ chức widget, form, callback và st.session_state theo cơ chế chạy lại của Streamlit

> **Trọng tâm bài học:** Tổ chức widget, form và callback theo thứ tự cập nhật trạng thái rồi chạy lại script để kết quả không mất sau tương tác. **Nguyên tắc cốt lõi:** Tách đầu vào đang chỉnh khỏi điều kiện đã áp dụng, chỉ cập nhật kết quả sau khi xác thực thành công và dựng giao diện từ trạng thái đã lưu.

## Mục tiêu học tập

- Giải thích thứ tự cập nhật widget, chạy callback và chạy lại script.
- Chọn tương tác cập nhật ngay hoặc gom đầu vào bằng form.
- Phân biệt trạng thái widget, trạng thái nghiệp vụ và dữ liệu lưu bền vững.
- Viết callback đọc đúng giá trị mới, giữ kết quả qua nhiều lần chạy lại.
- Thiết kế thao tác áp dụng, báo lỗi và đặt lại mà không sửa widget sai thời điểm.

Một màn hình dữ liệu thường có nhiều việc cùng lúc: nhận bộ lọc, kiểm tra đầu vào, gọi hàm xử lý và trình bày kết quả. Với Streamlit, khó khăn không nằm ở việc đặt một ô nhập hay một nút bấm, mà ở câu hỏi: **sau tương tác tiếp theo, đoạn mã nào chạy lại và dữ liệu nào còn tồn tại?**

Trong chương Giao diện dữ liệu của module phát triển ứng dụng Python, bài này tập trung vào cách tổ chức luồng tương tác để giao diện không mất kết quả, không dùng nhầm giá trị cũ và không vô tình gọi lại một thao tác nghiệp vụ. Ví dụ xuyên suốt là màn hình lọc danh mục hàng hóa. Dữ liệu nằm trong mã để người học tập trung vào cơ chế giao diện; khi thay bằng cơ sở dữ liệu hoặc API, nguyên tắc tổ chức vẫn giữ nguyên.

Bạn cần biết hàm, `dict`, `list`, câu lệnh điều kiện và cách dùng môi trường ảo Python. Các ví dụ dùng mô hình chạy lại toàn bộ script mặc định; fragment và các phạm vi chạy lại cục bộ không nằm trong phạm vi bài.

## 1. Bắt đầu từ một lượt chạy, không phải một vòng lặp giao diện

### 1.1. Script là bản mô tả giao diện ở thời điểm hiện tại

Ở lượt mở trang đầu tiên, Streamlit thực thi script từ trên xuống dưới. Các lệnh như `st.title`, `st.text_input` và `st.dataframe` tạo nội dung trang. Khi người dùng thay đổi một widget thông thường ngoài form, mặc định script được thực thi lại. Giao diện mới được tính từ đầu vào và trạng thái hiện tại, không phải bằng cách tiếp tục thực thi từ dòng có widget đó. Đây là mô hình mặc định; Streamlit cũng có công cụ điều khiển phạm vi chạy lại cho các nhu cầu khác. [Tài liệu mô hình ứng dụng Streamlit](https://docs.streamlit.io/get-started/fundamentals/summary).

Ví dụ độc lập:

```python
import streamlit as st

st.title("Ước tính giá trị hàng tồn")
quantity = st.number_input("Số lượng", min_value=0, value=10, step=1)
unit_price = st.number_input("Đơn giá (nghìn đồng)", min_value=0, value=50, step=10)
st.metric("Giá trị (nghìn đồng)", quantity * unit_price)
```

Nếu đổi số lượng từ 10 thành 12, các lệnh tạo tiêu đề và ô nhập cũng được chạy lại, không chỉ phép nhân. Việc chạy lại script không có nghĩa là Streamlit luôn dựng lại toàn bộ trang như một lần tải trang trình duyệt mới.

Không cần viết `while True` để giữ ứng dụng sống, cũng không cần tự gọi lại hàm `main()` khi mỗi widget thay đổi. Tiến trình Streamlit quản lý việc phục vụ trang và nhận tương tác; script của bạn mô tả một lượt dựng giao diện.

### 1.2. Thứ tự của một tương tác thông thường

Đối với widget có `key` và callback trong mô hình đang xét:

```mermaid
flowchart TD
    A["Người dùng thay đổi widget ngoài form"] --> B["Cập nhật giá trị trong Session State"]
    B --> C{"Có callback đã đăng ký?"}
    C -->|Có| D["Chạy callback để chuyển trạng thái"]
    C -->|Không| E["Chạy lại script từ trên xuống dưới"]
    D --> E
    E --> F["Dựng giao diện từ trạng thái mới"]
```

Callback là phần chạy trước lượt dựng trang, không phải một công việc tự động chạy nền. Nếu callback tính toán lâu, người dùng vẫn phải đợi. Thứ tự cập nhật giá trị trước callback là lý do callback có thể đọc giá trị vừa nhập qua `st.session_state`. [Tài liệu hành vi widget](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior).

### 1.3. Biến thông thường không phải bộ nhớ qua tương tác

Đoạn mã sau có lỗi về thiết kế trạng thái:

```python
import streamlit as st

count = 0
if st.button("Tăng"):
    count += 1
st.write("Giá trị:", count)
```

Ở lần bấm nào, script cũng bắt đầu bằng `count = 0`, nên số hiển thị chỉ tăng lên 1. Khi một tương tác khác làm script chạy lại, nó lại về 0. Đây không phải lỗi của phép cộng mà là việc khởi tạo biến trong từng lượt chạy.

Hãy tự hỏi hai câu trước khi thêm một biến:

1. Giá trị này có thể tính lại hoàn toàn từ đầu vào hiện tại không?
2. Nếu không, nó cần sống trong một lượt chạy, trong phiên người dùng, hay lâu hơn phiên?

Ví dụ, `quantity * unit_price` là dữ liệu suy ra, có thể tính lại. “Bộ lọc đã áp dụng lần cuối” là một lựa chọn của người dùng cần được giữ qua các lượt chạy. “Đơn hàng đã thanh toán” phải được ghi ở hệ thống lưu trữ nghiệp vụ, không chỉ ở trạng thái giao diện.

## 2. Tổ chức widget và bố cục bằng các khóa ổn định

### 2.1. Giá trị trả về và khóa widget

Widget trả về giá trị để mã Python sử dụng. Chẳng hạn, ô nhập văn bản trả về chuỗi, hộp chọn nhiều trả về danh sách lựa chọn, còn nút bấm trả về giá trị Boolean mô tả sự kiện trong lượt chạy liên quan. Khi gán `key`, widget còn được liên kết với một mục trong `st.session_state`. [Tài liệu widget](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior).

```python
query = st.text_input("Tên hàng", key="catalog_query")
# Trong lượt dựng trang này, hai cách đọc thể hiện cùng giá trị widget.
st.write(query)
st.write(st.session_state["catalog_query"])
```

Không bắt buộc mọi widget đều có khóa do bạn đặt, nhưng nên đặt khóa tường minh cho widget cần callback, cần khôi phục giá trị hoặc được tạo theo dữ liệu động. Dùng khóa mô tả vai trò, chẳng hạn `catalog_query`, thay vì `input1`.

Một quy ước hữu ích:

| Loại khóa | Ví dụ | Chủ sở hữu giá trị |
|---|---|---|
| Đầu vào widget | `filter_min_price` | Widget, hoặc mã khởi tạo trước khi tạo widget |
| Trạng thái nghiệp vụ trong phiên | `applied_filters` | Hàm xử lý hành động |
| Kết quả đã tính | `report_rows` | Luồng tạo báo cáo |
| Thông báo giao diện | `filter_errors` | Luồng kiểm tra dữ liệu |

Đây chỉ là quy ước đặt tên của ứng dụng, không phải các tiền tố đặc biệt do Streamlit quy định.

Không dùng cùng một khóa cho hai widget khác nhau trong cùng trang. Khi dựng widget trong vòng lặp, khóa nên dựa trên mã bản ghi ổn định:

```python
for product in products:
    st.checkbox(
        f"Chọn {product['name']}",
        key=f"selected_product_{product['id']}",
    )
```

Không nên lấy số thứ tự dòng làm định danh nếu danh sách có thể đổi thứ tự. Sau khi sắp xếp, dòng số 0 có thể là một sản phẩm khác, nhưng khóa `selected_product_0` vẫn còn mang ý nghĩa của lần dựng trước. Khóa giúp nối trạng thái giao diện với đúng đối tượng; nó không thay thế việc kiểm tra mã sản phẩm ở tầng nghiệp vụ.

### 2.2. Bố cục không phải ranh giới thực thi

`st.sidebar`, `st.columns` và các container giúp nhóm nội dung theo cách người dùng nhìn thấy. Chúng không tự biến các nhóm đó thành các script độc lập. Ví dụ, một ô chọn trong sidebar vẫn có thể làm phần báo cáo ở khu vực chính chạy lại.

Nên bố trí theo ý định sử dụng:

- Sidebar: bộ lọc và hành động áp dụng hoặc đặt lại.
- Vùng đầu trang: tên báo cáo, điều kiện đang sử dụng.
- Vùng kết quả: chỉ số, bảng và thông báo không có dữ liệu.
- Vùng tùy chọn trình bày: bật/tắt cột hoặc đổi kiểu hiển thị.

Tách **tùy chọn trình bày** khỏi **điều kiện chạy nghiệp vụ**. Bật một cột không nên khiến ứng dụng gọi lại API tạo báo cáo.

## 3. Dùng st.session_state như trạng thái của một phiên

### 3.1. Khởi tạo có điều kiện

`st.session_state` giữ giá trị giữa các lượt chạy trong cùng phiên. Có thể truy cập bằng cú pháp tương tự từ điển. Phải khởi tạo khóa trước khi đọc nó; không gán lại giá trị mặc định trong mọi lượt chạy. [API Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state).

```python
import streamlit as st

if "counter" not in st.session_state:
    st.session_state["counter"] = 0

if st.button("Tăng bộ đếm"):
    st.session_state["counter"] += 1

st.write("Giá trị:", st.session_state["counter"])
```

So sánh:

```python
# Sai nếu mục tiêu là giữ giá trị qua tương tác:
st.session_state["counter"] = 0
```

Lệnh gán này vẫn là Python thông thường và vẫn được chạy lại. Session State không bảo vệ dữ liệu khỏi việc chính ứng dụng ghi đè lên nó.

### 3.2. Phân biệt ba nơi chứa dữ liệu

| Nơi chứa | Phù hợp với | Không nên được xem là |
|---|---|---|
| Biến cục bộ của lượt chạy | Giá trị trung gian, dữ liệu dẫn xuất rẻ | Bộ nhớ giữa các tương tác |
| `st.session_state` | Lựa chọn đang thao tác, báo cáo đã tính của phiên | Kho dữ liệu bền vững hoặc nhật ký giao dịch |
| Cơ sở dữ liệu hoặc dịch vụ lưu trữ | Hồ sơ, công việc và thay đổi cần khôi phục lâu dài | Trạng thái tạm của mọi ô nhập |

Trạng thái phiên gắn với kết nối của phiên người dùng, không phải một hồ sơ bền vững của tài khoản. Tải lại trang có thể làm mất trạng thái; hai tab mở ứng dụng thường tạo các phiên riêng. Không hứa rằng người dùng sẽ tìm lại bản nháp sau khi đóng trình duyệt chỉ vì bạn đã dùng Session State. [Giới hạn của Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state).

Với ứng dụng thực tế, có thể giữ `job_id` hoặc `record_id` trong phiên rồi dùng mã đó để tải lại kết quả từ dịch vụ. Không coi một biến module toàn cục là trạng thái riêng của từng người dùng.

### 3.3. Không dùng trạng thái nút để thay cho trạng thái màn hình

`st.button` trả về `True` trong lượt chạy do lần bấm đó tạo ra và trở về `False` ở lượt chạy tiếp theo. Vì vậy, một bảng chỉ được hiển thị bên trong nhánh `if st.button("Tạo báo cáo"):` sẽ biến mất khi người dùng tương tác với widget khác. Cần lưu kết quả hoặc cờ hiển thị riêng, không cố ép giá trị của nút thành `True`. [Tài liệu hành vi nút bấm](https://docs.streamlit.io/develop/concepts/design/buttons).

Mẫu tư duy nên là:

```text
Sự kiện bấm nút → tạo hoặc thay đổi trạng thái
Trạng thái đang có → quyết định nội dung hiển thị trong mọi lượt chạy
```

Ví dụ:

```python
if "report_rows" not in st.session_state:
    st.session_state["report_rows"] = None

if st.button("Tạo báo cáo"):
    st.session_state["report_rows"] = [{"Mã": "A01", "Số lượng": 12}]

st.checkbox("Hiện ghi chú", key="show_note")

# Không đặt phần này bên trong nhánh xử lý nút Tạo báo cáo.
if st.session_state["report_rows"] is not None:
    st.dataframe(st.session_state["report_rows"])
```

Dùng `None` cho “chưa có kết quả”, còn danh sách rỗng `[]` cho “đã xử lý nhưng không có dòng phù hợp”. Nếu kiểm tra bằng `if report_rows:` thì hai tình huống này bị gộp làm một.

## 4. Callback: chuyển trạng thái trước khi dựng lại giao diện

### 4.1. Truyền hàm, không gọi hàm khi khai báo widget

```python
import streamlit as st

if "counter" not in st.session_state:
    st.session_state["counter"] = 0


def increment():
    st.session_state["counter"] += 1


st.write("Giá trị:", st.session_state["counter"])
st.button("Tăng", on_click=increment)
```

Ở đây, số được hiển thị phía trên nút vẫn cập nhật đúng sau lần bấm, vì `increment` đã chạy trước lượt dựng trang. Nếu đặt phép tăng vào nhánh `if st.button` phía dưới dòng hiển thị, dòng phía trên đã đọc giá trị cũ trong lượt chạy đó.

Hai cách viết không tương đương:

```python
# Đúng: đăng ký hàm để Streamlit gọi khi có sự kiện.
st.button("Tăng", on_click=increment)

# Sai với mục đích trên: gọi ngay trong lúc script đang dựng widget.
# st.button("Tăng", on_click=increment())
```

Với các widget hỗ trợ sự kiện thay đổi, tham số thường là `on_change`; với nút bấm, dùng `on_click`. Hãy kiểm tra API của widget thay vì giả định mọi widget đều có cùng loại sự kiện. [Hướng dẫn thêm trạng thái bằng callback](https://docs.streamlit.io/develop/concepts/architecture/session-state).

### 4.2. Đọc giá trị mới từ khóa widget

Một lỗi tinh vi là truyền giá trị widget hiện tại vào `args`, rồi mong nó trở thành giá trị mới tại thời điểm callback được gọi. Đối số callback được xác định khi khai báo widget, không được tự đánh giá lại thành đầu vào mới của lần tương tác sau. Với giá trị vừa nhập, đọc khóa tương ứng trong thân callback. [Thứ tự xử lý và đối số callback](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior).

```python
import streamlit as st

if "normalized_query" not in st.session_state:
    st.session_state["normalized_query"] = ""


def normalize_query():
    st.session_state["normalized_query"] = (
        st.session_state["query_input"].strip().casefold()
    )


st.text_input("Tên cần tìm", key="query_input", on_change=normalize_query)
st.write("Chuỗi dùng để tìm:", st.session_state["normalized_query"])
```

Ngược lại, `args` phù hợp để truyền ngữ cảnh cố định như mã bản ghi mà một nút thao tác nhắm tới:

```python
# mark_selected phải được định nghĩa trước khi tạo các nút.
def mark_selected(product_id):
    st.session_state["selected_product_id"] = product_id


for product in products:
    st.button(
        f"Xem {product['name']}",
        key=f"open_{product['id']}",
        on_click=mark_selected,
        args=(product["id"],),
    )
```

### 4.3. Callback thay đổi trạng thái, thân script hiển thị trạng thái

Nên để callback làm ít việc và có mục đích rõ: chuẩn hóa đầu vào, chuyển một bước trong quy trình hoặc gọi một hàm nghiệp vụ rồi lưu kết quả. Các lệnh hiển thị đặt ở thân script để thông báo và kết quả xuất hiện ở vị trí ổn định trong những lượt chạy sau.

Không gọi `st.rerun()` chỉ để “bảo đảm callback có hiệu lực”. Với luồng mặc định, sau callback đã có một lượt chạy lại. Đối với thao tác nặng, callback không phải giải pháp chạy nền; cần một cơ chế tác vụ nền riêng nếu người dùng phải tiếp tục làm việc trong khi tác vụ còn chạy.

## 5. Form là ranh giới gửi đầu vào, không phải giao dịch cơ sở dữ liệu

### 5.1. Khi nào nên gom widget thành form?

Dùng widget ngoài form khi thay đổi cần phản hồi ngay và chi phí xử lý nhỏ, ví dụ bật một cột hay lọc một danh sách ngắn. Dùng form khi nhiều trường tạo thành một yêu cầu thống nhất, chẳng hạn khoảng giá, nhóm hàng và tên tìm kiếm cùng quyết định một báo cáo.

Trong form, các thay đổi được giữ ở phía trình duyệt cho đến khi người dùng gửi form. Khi gửi, các giá trị được chuyển thành một nhóm đến máy chủ rồi script chạy lại. Một widget ngoài form gây chạy lại không đồng nghĩa với việc những chỉnh sửa chưa gửi trong form đã được chuyển đến Python. [Hướng dẫn sử dụng form](https://docs.streamlit.io/develop/concepts/architecture/forms).

```python
with st.form("price_range_form"):
    minimum = st.number_input("Giá từ", min_value=0, value=0, step=50)
    maximum = st.number_input("Giá đến", min_value=0, value=2000, step=50)
    submitted = st.form_submit_button("Áp dụng")

if submitted:
    if minimum > maximum:
        st.error("Giá từ không được lớn hơn giá đến.")
    else:
        st.success(f"Đã nhận khoảng giá {minimum}–{maximum}.")
```

Đơn vị giá trong ví dụ là nghìn đồng. Thông báo trong nhánh `submitted` chỉ phục vụ lượt gửi hiện tại. Nếu cần giữ nó qua các tương tác khác, lưu thông báo hoặc kết quả vào trạng thái.

### 5.2. Hai cách xử lý gửi form

**Cách A: kiểm tra `submitted` phía sau form.** Đơn giản khi các phần dùng kết quả đều được dựng sau khối xử lý.

**Cách B: callback trên `st.form_submit_button`.** Hữu ích khi phần đầu trang cũng phải nhìn thấy trạng thái mới ngay trong lượt dựng lại. Callback đọc các trường form qua khóa Session State, không đọc biến cục bộ đã được tính ở lượt dựng trước. [Hành vi gửi form và callback](https://docs.streamlit.io/develop/concepts/architecture/forms).

Chọn một nơi duy nhất để chạy nghiệp vụ. Nếu vừa xử lý trong callback, vừa xử lý lại trong `if submitted`, một lần bấm có thể tạo hai lần gọi dịch vụ.

Những ràng buộc cơ bản:

- Mỗi form cần ít nhất một `st.form_submit_button`.
- Không lồng form trong form.
- Không đặt `st.button` hay `st.download_button` bên trong form.
- Trong form, chỉ nút gửi form được có callback; không gắn `on_change` cho các trường trong form. [API `st.form`](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form).

Nếu hộp chọn thứ hai phải đổi danh sách tùy chọn ngay khi hộp chọn thứ nhất đổi, đừng gom cả hai vào một form rồi trông đợi phản hồi tức thì. Có thể đưa trường điều khiển ra ngoài form hoặc chia thao tác thành các bước rõ ràng.

`clear_on_submit=True` yêu cầu đặt lại các widget của form về mặc định sau khi gửi. Nó không có nghĩa là dữ liệu đã được kiểm tra hoặc lưu thành công. Với bộ lọc cần giữ nguyên để sửa lỗi, `clear_on_submit=False` thường dễ sử dụng hơn. [Tham số của form](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form).

### 5.3. Tách đầu vào đang sửa và điều kiện đã áp dụng

Có hai sự thật khác nhau trong màn hình lọc:

- **Đầu vào widget:** những gì người dùng đang chỉnh hoặc vừa gửi.
- **Điều kiện đã áp dụng:** bộ dữ liệu hợp lệ đã tạo ra kết quả đang hiển thị.

Không cập nhật điều kiện đã áp dụng trước khi kiểm tra dữ liệu. Nếu khoảng giá không hợp lệ, giữ báo cáo hợp lệ trước đó và giải thích rằng lần gửi mới chưa được áp dụng. Khi sao chép `list` hoặc `dict` từ widget thành bản chụp điều kiện, cần tránh chia sẻ cùng một đối tượng mutable rồi sửa nó tại chỗ. Trong ví dụ dưới, danh sách nhóm được chuyển thành `tuple` để thể hiện một bản chụp không chỉnh sửa tại chỗ.

## 6. Ví dụ hoàn chỉnh: danh mục với bộ lọc được áp dụng có chủ đích

### 6.1. Yêu cầu và dữ liệu

Màn hình có bốn sản phẩm, giá tính bằng **nghìn đồng**:

| Mã | Tên | Nhóm | Giá | Tồn kho |
|---|---|---|---:|---:|
| A01 | Chuột không dây | Phụ kiện | 350 | 12 |
| A02 | Bàn phím cơ | Phụ kiện | 900 | 7 |
| D01 | Màn hình 24 inch | Thiết bị | 1800 | 4 |
| D02 | Webcam | Thiết bị | 650 | 9 |

Quy tắc của ví dụ:

1. Chỉ lọc dữ liệu khi bấm **Áp dụng** và các điều kiện hợp lệ.
2. Phải chọn ít nhất một nhóm; giá thấp nhất không vượt giá cao nhất.
3. Lần gửi lỗi không xóa báo cáo hợp lệ trước đó.
4. Bật/tắt mã hàng chỉ đổi cách trình bày, không tăng số lần lọc thành công.
5. **Đặt lại** xóa báo cáo, lỗi và bộ đếm, đưa các trường nhập về mặc định.

Lưu đoạn mã vào `app.py` trong dự án thử nghiệm của bạn. Trong môi trường ảo đã kích hoạt, cài và chạy:

```bash
python -m pip install streamlit
python -m streamlit run app.py
```

Khi đưa vào dự án dùng chung, ghi phiên bản phụ thuộc đã kiểm thử vào cấu hình phụ thuộc hoặc lockfile của dự án. Không cần cơ sở dữ liệu hay dịch vụ ngoài để thực hành ví dụ này.

### 6.2. Mã ứng dụng

```python
import streamlit as st


GROUPS = ("Phụ kiện", "Thiết bị")
PRODUCTS = (
    {"id": "A01", "name": "Chuột không dây", "group": "Phụ kiện", "price": 350, "stock": 12},
    {"id": "A02", "name": "Bàn phím cơ", "group": "Phụ kiện", "price": 900, "stock": 7},
    {"id": "D01", "name": "Màn hình 24 inch", "group": "Thiết bị", "price": 1800, "stock": 4},
    {"id": "D02", "name": "Webcam", "group": "Thiết bị", "price": 650, "stock": 9},
)


def init_state():
    defaults = {
        "filter_query": "",
        "filter_groups": list(GROUPS),
        "filter_min_price": 0,
        "filter_max_price": 2000,
        "applied_filters": None,
        "report_rows": None,
        "filter_errors": [],
        "successful_runs": 0,
        "show_product_id": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def validate_filters(filters):
    errors = []
    if not filters["groups"]:
        errors.append("Hãy chọn ít nhất một nhóm hàng.")
    if filters["min_price"] > filters["max_price"]:
        errors.append("Giá từ không được lớn hơn giá đến.")
    return errors


def filter_products(products, filters):
    query = filters["query"].casefold()
    return [
        dict(product)
        for product in products
        if query in product["name"].casefold()
        and product["group"] in filters["groups"]
        and filters["min_price"] <= product["price"] <= filters["max_price"]
    ]


def apply_filters():
    candidate = {
        "query": st.session_state["filter_query"].strip(),
        "groups": tuple(st.session_state["filter_groups"]),
        "min_price": int(st.session_state["filter_min_price"]),
        "max_price": int(st.session_state["filter_max_price"]),
    }
    errors = validate_filters(candidate)
    st.session_state["filter_errors"] = errors
    if errors:
        return

    rows = filter_products(PRODUCTS, candidate)
    st.session_state["applied_filters"] = candidate
    st.session_state["report_rows"] = rows
    st.session_state["successful_runs"] += 1


def reset_filters():
    st.session_state["filter_query"] = ""
    st.session_state["filter_groups"] = list(GROUPS)
    st.session_state["filter_min_price"] = 0
    st.session_state["filter_max_price"] = 2000
    st.session_state["applied_filters"] = None
    st.session_state["report_rows"] = None
    st.session_state["filter_errors"] = []
    st.session_state["successful_runs"] = 0
    st.session_state["show_product_id"] = False


def make_table_rows(rows, show_id):
    table_rows = []
    for product in rows:
        row = {}
        if show_id:
            row["Mã"] = product["id"]
        row["Tên"] = product["name"]
        row["Nhóm"] = product["group"]
        row["Giá (nghìn đồng)"] = product["price"]
        row["Tồn kho"] = product["stock"]
        table_rows.append(row)
    return table_rows


def render_filters():
    with st.sidebar:
        st.header("Bộ lọc danh mục")
        with st.form("catalog_filter_form", clear_on_submit=False):
            st.text_input("Tên có chứa", key="filter_query")
            st.multiselect("Nhóm hàng", options=GROUPS, key="filter_groups")
            st.number_input("Giá từ (nghìn đồng)", min_value=0, step=50,
                            key="filter_min_price")
            st.number_input("Giá đến (nghìn đồng)", min_value=0, step=50,
                            key="filter_max_price")
            st.form_submit_button("Áp dụng", on_click=apply_filters)
        st.button("Đặt lại", key="reset_filters_button", on_click=reset_filters)


def render_report():
    st.title("Danh mục hàng hóa")
    st.caption(
        "Số lần lọc thành công từ lần đặt lại: "
        f"{st.session_state['successful_runs']}"
    )
    st.checkbox("Hiện mã hàng", key="show_product_id")

    errors = st.session_state["filter_errors"]
    if errors:
        for error in errors:
            st.error(error)
        st.warning("Lần gửi vừa rồi chưa được áp dụng.")

    rows = st.session_state["report_rows"]
    if rows is None:
        st.info("Chọn điều kiện và bấm Áp dụng để tạo báo cáo.")
        return

    st.write("Điều kiện đã tạo ra báo cáo đang hiển thị:")
    st.json(st.session_state["applied_filters"])
    st.metric("Số mặt hàng phù hợp", len(rows))
    if not rows:
        st.info("Đã lọc thành công nhưng không có mặt hàng phù hợp.")
        return

    table_rows = make_table_rows(rows, st.session_state["show_product_id"])
    st.dataframe(table_rows, hide_index=True)


def main():
    init_state()
    render_filters()
    render_report()


if __name__ == "__main__":
    main()
```

### 6.3. Đọc luồng chạy của ví dụ

**Lượt đầu:** `init_state()` tạo các khóa chưa tồn tại. Form có giá trị mặc định, nhưng báo cáo vẫn là `None`; ứng dụng chưa chạy hàm lọc.

**Gửi dữ liệu hợp lệ:** trình duyệt chuyển các trường form đến máy chủ. `apply_filters()` đọc chúng bằng khóa, kiểm tra, tạo bản chụp điều kiện và lưu kết quả. Sau đó `main()` chạy lại; phần báo cáo đọc kết quả mới. `init_state()` không ghi đè vì các khóa đã tồn tại.

**Gửi dữ liệu không hợp lệ:** callback chỉ cập nhật danh sách lỗi rồi kết thúc. Hai khóa `applied_filters` và `report_rows` không đổi. Giao diện nói rõ lần gửi chưa áp dụng, đồng thời ghi điều kiện thật của báo cáo cũ để tránh hiểu nhầm.

**Bật “Hiện mã hàng”:** script chạy lại nhưng không có sự kiện gửi form, nên `apply_filters()` không được gọi. `make_table_rows()` chỉ chuyển dữ liệu đã lưu thành các cột hiển thị.

**Bấm “Đặt lại”:** callback thay đổi các khóa trước lượt dựng trang tiếp theo. Do đó các widget được tạo với giá trị đã đặt lại. Không có dòng nào gán lại giá trị của chính nút `reset_filters_button`.

### 6.4. Phân tích thiết kế và đầu ra nghiệm thu

Ba lựa chọn thiết kế quan trọng:

1. **Tách xử lý khỏi hiển thị:** Hai hàm `validate_filters()` và `filter_products()` không đọc Streamlit, nên có thể gọi từ kiểm thử, CLI hoặc API mà không dựng trang. `apply_filters()` nối widget với nghiệp vụ; `render_filters()` và `render_report()` chịu trách nhiệm hiển thị. Nhờ vậy có thể thay dữ liệu mẫu bằng repository hoặc dịch vụ mà không kéo giao diện vào tầng xử lý.
2. **Chỉ lưu bản chụp đã hợp lệ:** `candidate` được kiểm tra trước khi gán `applied_filters`; nhóm hàng chuyển thành `tuple` để không dùng chung danh sách mutable của widget. Lần gửi lỗi chỉ đổi thông báo, không thay điều kiện đã tạo ra báo cáo cũ.
3. **Lưu kết quả, không lưu sự kiện nút:** `None` thể hiện chưa tạo báo cáo, còn `[]` thể hiện đã lọc nhưng không có dòng. Vì phần hiển thị đọc `report_rows` ngoài callback, đổi checkbox chỉ thay cột và không lọc lại.

Đầu ra kiểm chứng được: từ phiên mới, chọn **Phụ kiện**, giá **300–1000**, từ khóa rỗng rồi gửi; bảng có Chuột không dây và Bàn phím cơ, chỉ số số mặt hàng bằng **2**, bộ đếm bằng **1**. Bật **Hiện mã hàng** bổ sung A01 và A02 nhưng bộ đếm vẫn bằng 1. Gửi tiếp khoảng **1200–500** phải báo lỗi và vẫn giữ hai dòng cùng điều kiện 300–1000.

Trường hợp biên: giá từ bằng giá đến vẫn hợp lệ. Với nhóm **Thiết bị**, khoảng **650–650**, từ khóa rỗng, kết quả là Webcam vì phép so sánh bao gồm hai đầu mút. Ngược lại, bỏ hết nhóm là lỗi đầu vào, không được diễn giải thành một báo cáo rỗng thành công.

## 7. Vòng đời widget và những giá trị cần giữ độc lập

### 7.1. Không sửa khóa widget sau khi đã tạo nó trong cùng lượt chạy

Đây là mẫu cần tránh:

```python
st.text_input("Tên cần tìm", key="query")
# Không được dùng cách này để đặt lại widget vừa được tạo:
# st.session_state["query"] = ""
```

Streamlit không cho phép sửa giá trị qua Session State sau khi widget tương ứng đã được tạo trong lượt chạy hiện tại. Cũng không nên vừa truyền `value=` để quản lý mặc định vừa gán giá trị khởi tạo bằng Session State cho cùng widget. Chọn một nguồn khởi tạo rõ ràng; ví dụ hoàn chỉnh dùng trạng thái được khởi tạo trước widget. [API Session State và các giới hạn](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state).

Để đặt lại, dùng callback như `reset_filters()`, hoặc xử lý yêu cầu đặt lại ở đầu lượt chạy trước khi dựng widget. Không dùng `try/except` để che ngoại lệ rồi để widget và dữ liệu nghiệp vụ lệch nhau.

### 7.2. Widget biến mất có thể mất cả khóa của nó

Nếu một widget không được gọi trong một lượt chạy, mặc định Streamlit dọn trạng thái gắn với widget đó. Vì vậy, khóa của một ô nhập có điều kiện không nên đồng thời là nơi duy nhất giữ dữ liệu nghiệp vụ cần tồn tại khi ô nhập bị ẩn. [Vòng đời và dọn dẹp widget](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior).

Mẫu tách khóa tạm của widget và khóa lưu giá trị:

```python
import streamlit as st

if "saved_note" not in st.session_state:
    st.session_state["saved_note"] = ""


def save_note():
    st.session_state["saved_note"] = st.session_state["_note_input"]


st.checkbox("Mở phần ghi chú", key="show_note_editor")

if st.session_state["show_note_editor"]:
    if "_note_input" not in st.session_state:
        st.session_state["_note_input"] = st.session_state["saved_note"]
    st.text_input("Ghi chú", key="_note_input", on_change=save_note)

st.write("Ghi chú đã nhận:", st.session_state["saved_note"])
```

`_note_input` có thể bị dọn khi phần nhập bị ẩn, nhưng `saved_note` không gắn với widget nào. Khi mở lại, ứng dụng khởi tạo ô nhập từ giá trị đã nhận trước đó. Dấu gạch dưới chỉ là quy ước minh họa; nó không tạo khả năng lưu bền vững đặc biệt.

Đừng thay khóa widget ngẫu nhiên ở mỗi lượt chạy để “làm mới” giao diện. Việc thay khóa tạo một danh tính khác và làm mất mối liên hệ với trạng thái cũ. Với danh sách tùy chọn hoặc miền giá trị thay đổi động, cần xác định giá trị hiện tại còn hợp lệ hay không trước khi dựng widget và kiểm tra hành vi theo phiên bản Streamlit dự án đang sử dụng.

## 8. Kiểm soát chạy lại và tác dụng phụ trong ứng dụng thực tế

### 8.1. Khi nào mới cần st.rerun?

`st.rerun()` dừng lượt chạy hiện tại và yêu cầu một lượt chạy mới; những dòng phía sau nó trong lượt chạy hiện tại không tiếp tục được thực thi. Nó hữu ích khi một thay đổi trạng thái xảy ra sau phần giao diện cần đọc thay đổi đó và bạn có lý do không dùng callback hoặc điều chỉnh thứ tự dựng trang. Dùng quá nhiều sẽ khiến luồng điều khiển khó theo dõi. [API `st.rerun`](https://docs.streamlit.io/develop/api-reference/execution-flow/st.rerun).

Trước khi thêm một lệnh chạy lại thủ công, hãy kiểm tra:

- Có thể cập nhật trạng thái trong callback trước khi dựng trang không?
- Có thể đưa phần hiển thị xuống sau phần xử lý không?
- Có phải kết quả đang bị giấu trong nhánh nút bấm thay vì được lưu không?
- Điều kiện yêu cầu chạy lại có được thay đổi trước lượt mới không?

Nếu điều kiện luôn đúng và luôn gọi `st.rerun()`, ứng dụng có thể rơi vào vòng chạy lại liên tục. Ví dụ hoàn chỉnh không cần `st.rerun()` vì thứ tự callback và dựng trang đã đủ.

### 8.2. Gửi form không bảo đảm “đúng một lần” ở hệ thống bên ngoài

Một form gom đầu vào, nhưng không tự cung cấp transaction, phân quyền hay chống yêu cầu trùng. Không gọi hàm như `create_order` hoặc `send_notification` ở đầu script để chúng bị chạy theo mọi tương tác.

Khi kết nối dịch vụ thật, tổ chức luồng xử lý có chủ đích:

```text
Gửi yêu cầu từ giao diện
    → kiểm tra đầu vào
    → gọi dịch vụ với danh tính và quyền thích hợp
    → dịch vụ xử lý giao dịch/chống trùng khi cần
    → nhận mã và trạng thái kết quả
    → lưu thông tin cần hiển thị trong phiên
    → dựng lại màn hình
```

Ví dụ, một yêu cầu tạo báo cáo trả phí có thể cần mã yêu cầu duy nhất do tầng nghiệp vụ quản lý. Việc đặt một cờ `submitted=True` trong Session State không đủ để chống hai yêu cầu đồng thời, tải lại trang hay thử lại sau khi mất mạng. Đây là yêu cầu thiết kế dịch vụ, không phải đặc tính của nút gửi form.

Khi có lỗi API hoặc cơ sở dữ liệu, không cập nhật trạng thái thành “thành công” trước khi có kết quả xác nhận. Cần phân biệt lỗi kiểm tra đầu vào với lỗi thực thi dịch vụ; cả hai đều không nên làm mất báo cáo hợp lệ đang hiển thị nếu nghiệp vụ không yêu cầu xóa nó.

### 8.3. Trạng thái không thay thế bộ nhớ đệm

Nếu chỉ muốn tránh tính lại một hàm tốn thời gian với cùng đầu vào, hãy xem cơ chế caching. Session State trả lời “phiên này đang chọn gì, đã tạo kết quả gì”; cache trả lời “kết quả hay tài nguyên nào có thể tái sử dụng”. Các hàm cache cần khóa và chính sách dữ liệu phù hợp; không mặc định coi dữ liệu cache là riêng tư theo phiên. [Tổng quan caching của Streamlit](https://docs.streamlit.io/develop/concepts/architecture/caching).

Trong ví dụ, bộ lọc rất nhỏ nên không cần cache. Với dữ liệu lớn, tránh giữ nhiều bản sao bảng trong mỗi phiên nếu có thể giữ tham số và mã kết quả rồi tải phần cần thiết. Không đưa kết nối cơ sở dữ liệu hoặc thông tin bí mật vào bảng trạng thái để hiển thị phục vụ gỡ lỗi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bộ đếm luôn bằng 1 | Gán mặc định lại mỗi lượt chạy làm mất số đã tích lũy | Thay gán vô điều kiện bằng `if "counter" not in st.session_state:` rồi mới khởi tạo |
| Kết quả biến mất khi đổi checkbox | Chỉ dựng kết quả trong nhánh nút bấm; lần chạy sau nút trả về `False` | Lưu kết quả vào `report_rows`, rồi dựng bảng bên ngoài nhánh nút bấm khi giá trị khác `None` |
| Callback nhận giá trị cũ | Truyền giá trị đang có bằng `args` lúc khai báo widget nên chuẩn hóa nhầm dữ liệu | Đọc `st.session_state["query_input"]` trong callback; chỉ dùng `args` cho ngữ cảnh cố định như mã bản ghi |
| Gặp lỗi widget trùng hoặc lựa chọn gắn sai hàng | Hai widget dùng chung khóa, hoặc khóa theo số thứ tự trong danh sách đã đổi thứ tự | Dùng khóa riêng theo vai trò và mã bản ghi ổn định, chẳng hạn `open_A01` |
| Không đặt lại được ô nhập, phát sinh ngoại lệ | Gán khóa sau khi tạo widget trong cùng lượt chạy vi phạm vòng đời widget | Chuyển việc gán mặc định vào callback Đặt lại hoặc đầu script trước khi tạo widget |
| Đổi trường form mà trường phụ thuộc chưa cập nhật | Mong form phản ứng tức thì dù thay đổi chưa gửi đến máy chủ | Đưa trường điều khiển ra ngoài form hoặc chia thành các bước; không thêm `on_change` vào trường trong form |
| Ẩn rồi hiện lại bị mất dữ liệu | Dữ liệu nghiệp vụ chỉ nằm ở khóa widget đã bị dọn khi widget vắng mặt | Tách `saved_note` khỏi `_note_input`, sao chép khi nhận đầu vào và khôi phục trước khi dựng lại ô nhập |
| Một lần gửi gọi dịch vụ hai lần | Xử lý cả callback lẫn nhánh `submitted`, có thể tạo hai giao dịch | Chọn đúng một điểm thực thi; với ví dụ dùng callback `apply_filters`, không gọi hàm đó lần nữa sau form |

## Bài thực hành

Mỗi bài độc lập: bắt đầu bằng một phiên mới hoặc một bản sao riêng của ứng dụng, không cộng dồn thay đổi giữa các bài. Giữ đơn vị giá là nghìn đồng.

### Bài 1. Quan sát chuỗi tương tác cơ bản

Dùng ứng dụng danh mục ở phần 6, thực hiện tuần tự và ghi lại:

- Các giá trị đang thấy trong form.
- Điều kiện đã áp dụng được hiển thị trên báo cáo.
- Số mặt hàng và số lần lọc thành công.

Các bước:

1. Mở ứng dụng, chưa bấm nút nào.
2. Chọn riêng nhóm **Phụ kiện**, đặt giá từ **300** đến **1000**, rồi bấm **Áp dụng**.
3. Bật **Hiện mã hàng**.
4. Đặt giá từ **1200** và giá đến **500**, rồi gửi form.
5. Đổi lại khoảng giá thành **0–2000**, nhập từ khóa **Webcam**, chọn riêng nhóm **Thiết bị**, rồi gửi form.
6. Đổi từ khóa thành **không tồn tại**, rồi gửi form.
7. Bấm **Đặt lại**.

Đầu ra cần nộp: bảng bảy dòng tương ứng bảy bước, ghi điều kiện đã áp dụng, kết quả, lỗi nếu có và bộ đếm; giải thích tại sao bước 3 không lọc lại.

### Bài 2. Phân biệt lỗi đầu vào và biên hợp lệ

Với dữ liệu gốc của phần 6, tạo báo cáo **Phụ kiện**, từ khóa rỗng, giá **300–1000**. Sau đó gửi lần lượt:

1. Không chọn nhóm nào, giá **0–2000**, từ khóa rỗng.
2. Chọn **Thiết bị**, giá **650–650**, từ khóa rỗng.

Đầu ra cần nộp: bảng trạng thái sau mỗi lần gửi gồm `filter_errors`, `applied_filters`, mã sản phẩm kết quả và `successful_runs`. Nêu rõ lần nào được phép thay báo cáo cũ và vì sao.

### Bài 3. Sửa luồng giữ kết quả qua tương tác

Đầu vào là chương trình nhỏ sau, độc lập với ứng dụng danh mục:

```python
import streamlit as st

rows = None
if st.button("Tạo báo cáo"):
    rows = [{"Mã": "R01", "Tổng": 120}]
st.checkbox("Hiện ghi chú", key="show_note")
if rows is not None:
    st.dataframe(rows)
```

Yêu cầu: sửa thành ứng dụng hoàn chỉnh có bộ đếm số lần tạo thành công và nút **Xóa báo cáo**. Sau khi tạo một lần rồi bật/tắt checkbox hai lần, báo cáo vẫn còn và bộ đếm vẫn bằng 1; sau khi xóa, báo cáo là chưa có và bộ đếm bằng 0. Khi đang có báo cáo và checkbox bật, hiện thêm dòng “Báo cáo của phiên hiện tại”. Không dùng biến toàn cục để chia sẻ giữa người dùng hoặc gọi `st.rerun()`.

Đầu ra cần nộp: mã đã sửa và mô tả trạng thái sau tạo, sau đổi checkbox, sau xóa.

### Bài 4. Mở rộng bộ lọc tồn kho

Dùng bản sao mới của ứng dụng phần 6. Chỉ đổi tồn kho Webcam thành **0** và thêm checkbox **Chỉ hàng còn tồn kho** vào form, mặc định `False`. Khi áp dụng, sao chép giá trị vào `applied_filters`; nếu bật thì chỉ nhận sản phẩm có `stock > 0`. Việc bật tùy chọn nhưng chưa gửi không được làm thay đổi báo cáo cũ. **Đặt lại** phải đưa tùy chọn về `False`.

Đầu ra cần nộp: các chỉnh sửa cho khởi tạo, dựng form, đọc điều kiện, lọc và đặt lại; kèm bảng mã sản phẩm khi chọn **Thiết bị**, giá **0–2000**, từ khóa rỗng ở ba thời điểm: áp dụng khi checkbox tắt, bật nhưng chưa gửi, rồi gửi khi checkbox bật.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Với dữ liệu gốc, không có thay đổi tồn kho của Bài 4:

| Sau bước | Giá trị trong form: từ khóa; nhóm; giá | Điều kiện đã áp dụng | Kết quả đúng | Số lần lọc thành công |
|---|---|---|---|---:|
| 1 | Rỗng; cả hai nhóm; 0–2000 | `None` | Chưa có báo cáo, hiện hướng dẫn áp dụng | 0 |
| 2 | Rỗng; Phụ kiện; 300–1000 | Rỗng; Phụ kiện; 300–1000 | A01 và A02 | 1 |
| 3 | Rỗng; Phụ kiện; 300–1000 | Không đổi từ bước 2 | Vẫn hai dòng, có thêm cột mã | 1 |
| 4 | Rỗng; Phụ kiện; 1200–500 | Vẫn rỗng; Phụ kiện; 300–1000 | Báo lỗi khoảng giá; vẫn A01 và A02 | 1 |
| 5 | Webcam; Thiết bị; 0–2000 | Webcam; Thiết bị; 0–2000 | D02, Webcam | 2 |
| 6 | Không tồn tại; Thiết bị; 0–2000 | Không tồn tại; Thiết bị; 0–2000 | Báo cáo hợp lệ nhưng không có dòng phù hợp | 3 |
| 7 | Rỗng; cả hai nhóm; 0–2000 | `None` | Trở về chưa có báo cáo, form về mặc định | 0 |

Nếu bước 3 làm tăng bộ đếm, hãy tìm xem hàm nghiệp vụ có đang bị gọi ở thân script thay vì chỉ trong luồng gửi form không. Nếu bước 4 làm đổi điều kiện báo cáo thành khoảng giá lỗi, hãy kiểm tra thứ tự xác thực và gán `applied_filters`.

Ở bước 1 và 7, `applied_filters` là `None`; bước 6 lưu bộ lọc có từ khóa “không tồn tại” và `report_rows=[]`. Chỉ bước 4 có lỗi khoảng giá; những lần áp dụng hợp lệ xóa danh sách lỗi. Bước 3 chỉ dựng lại bảng từ kết quả đã lưu nên không tăng bộ đếm.

**Bài 2.** Kết quả sau từng lần gửi:

| Lần gửi | `filter_errors` | Điều kiện đã áp dụng | Mã kết quả | Bộ đếm |
|---|---|---|---|---:|
| Tạo báo cáo ban đầu | `[]` | Từ khóa rỗng, Phụ kiện, 300–1000 | A01, A02 | 1 |
| Bỏ hết nhóm | Có lỗi “Hãy chọn ít nhất một nhóm hàng.” | Giữ nguyên Phụ kiện, 300–1000, từ khóa rỗng | A01, A02 | 1 |
| Thiết bị, 650–650 | `[]` | Từ khóa rỗng, Thiết bị, 650–650 | D02 | 2 |

Không có nhóm là yêu cầu không hợp lệ nên callback dừng trước khi cập nhật báo cáo. Hai mốc giá bằng nhau hợp lệ vì điều kiện dùng `<=`; lần gửi cuối thay cả điều kiện và kết quả, đồng thời xóa lỗi cũ.

**Bài 3.** Một cách sửa hoàn chỉnh:

```python
import streamlit as st

if "rows" not in st.session_state:
    st.session_state["rows"] = None
if "runs" not in st.session_state:
    st.session_state["runs"] = 0


def create_report():
    st.session_state["rows"] = [{"Mã": "R01", "Tổng": 120}]
    st.session_state["runs"] += 1


def clear_report():
    st.session_state["rows"] = None
    st.session_state["runs"] = 0


st.button("Tạo báo cáo", on_click=create_report)
st.button("Xóa báo cáo", on_click=clear_report)
st.checkbox("Hiện ghi chú", key="show_note")
st.metric("Số lần tạo", st.session_state["runs"])
if st.session_state["rows"] is None:
    st.info("Chưa có báo cáo.")
else:
    st.dataframe(st.session_state["rows"])
    if st.session_state["show_note"]:
        st.caption("Báo cáo của phiên hiện tại")
```

Tạo báo cáo chuyển `rows` từ `None` thành danh sách và `runs` từ 0 thành 1. Đổi checkbox không gọi `create_report`, nên hai giá trị này giữ nguyên; xóa đưa chúng về `None` và 0 trước lượt dựng mới. Khởi tạo có điều kiện tránh ghi đè trạng thái ở mỗi lần chạy.

**Bài 4.** Trong `init_state()`, thêm `"filter_stock_only": False` vào `defaults`. Trong `reset_filters()`, thêm `st.session_state["filter_stock_only"] = False`. Bên trong form, trước nút gửi, thêm:

```python
st.checkbox("Chỉ hàng còn tồn kho", key="filter_stock_only")
```

Trong từ điển `candidate` của `apply_filters()`, thêm mục `"stock_only": st.session_state["filter_stock_only"]`. Thay hàm lọc bằng:

```python
def filter_products(products, filters):
    query = filters["query"].casefold()
    return [
        dict(product)
        for product in products
        if query in product["name"].casefold()
        and product["group"] in filters["groups"]
        and filters["min_price"] <= product["price"] <= filters["max_price"]
        and (not filters["stock_only"] or product["stock"] > 0)
    ]
```

| Thời điểm | Giá trị đã áp dụng của `stock_only` | Mã kết quả |
|---|---|---|
| Áp dụng khi tắt | `False` | D01, D02 |
| Bật nhưng chưa gửi | Vẫn `False` | Vẫn D01, D02 |
| Gửi khi bật | `True` | D01 |

Checkbox trong form chỉ có hiệu lực nghiệp vụ khi gửi. Bản chụp `candidate` chứa giá trị đã nhận giúp báo cáo tiếp tục ghi đúng điều kiện cũ trong lúc người dùng đang chỉnh. Sau Đặt lại, checkbox tắt và báo cáo trở về `None`, không tự tạo bảng mới.

</details>

## Câu hỏi tự kiểm tra

1. Với widget ngoài form có callback, thứ tự cập nhật Session State, chạy callback và chạy lại script là gì? Callback có phải tác vụ nền không?
2. Vì sao `args=(query,)` có thể làm callback đọc giá trị cũ, còn đọc khóa widget trong callback lại lấy được giá trị mới?
3. `clear_on_submit=True` có bảo đảm lần gửi hợp lệ hoặc giao dịch được lưu đúng một lần không? Vì sao?
4. Vì sao cần tách danh sách nhóm đang nhập khỏi bản chụp `applied_filters`, thay vì dùng chung rồi sửa tại chỗ?
5. Phân biệt ba mục đích: giữ lựa chọn của một phiên, tái sử dụng kết quả tính toán, lưu giao dịch qua lần đóng trình duyệt. Nên dùng cơ chế nào cho từng mục đích?
6. Nếu `report_rows` bằng `[]`, tại sao kiểm tra `if report_rows:` không đủ để quyết định có báo cáo hay chưa?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Giá trị widget được cập nhật trong Session State, callback chạy, rồi script chạy lại từ trên xuống dưới. Callback nằm trong luồng xử lý tương tác, không tự chạy nền; callback lâu vẫn khiến người dùng phải chờ.
2. `args` được chốt khi widget được khai báo ở lượt dựng trước. Streamlit cập nhật khóa widget trước khi gọi callback, nên đọc khóa bên trong hàm lấy dữ liệu vừa tương tác; `args` vẫn phù hợp cho mã bản ghi cố định.
3. Không. Tùy chọn này chỉ đặt lại widget của form về mặc định sau gửi, không thay xác thực hay giao dịch. Chống xử lý trùng phải có ở tầng dịch vụ khi nghiệp vụ cần, vì trạng thái phiên không kiểm soát được yêu cầu đồng thời hoặc thử lại sau mất mạng.
4. Dùng chung danh sách mutable rồi sửa tại chỗ có thể làm điều kiện đã áp dụng đổi dù chưa tạo báo cáo mới. Tạo bản chụp sau xác thực và dùng `tuple` cho nhóm hàng giúp điều kiện báo cáo độc lập với đầu vào đang sửa.
5. Dùng Session State cho lựa chọn theo phiên; cơ chế cache cho kết quả hoặc tài nguyên có thể tái sử dụng; cơ sở dữ liệu hoặc dịch vụ lưu trữ cho giao dịch cần bền vững. Ba cơ chế có vòng đời và phạm vi chia sẻ khác nhau; cache không mặc định riêng tư theo phiên, còn Session State có thể mất khi kết nối phiên bị đặt lại.
6. Cả `None` và `[]` đều có giá trị logic sai, nhưng chỉ `None` mang nghĩa chưa xử lý trong thiết kế này. Kiểm tra `rows is None` trước; sau đó nếu danh sách rỗng, hiển thị “Đã lọc thành công nhưng không có mặt hàng phù hợp” để không yêu cầu người dùng gửi lại vô ích.

</details>

## Checklist trước khi xuất bản

- [ ] Từ phiên mới, widget có mặc định xác định, báo cáo là `None` và bộ đếm bằng 0.
- [ ] Mọi khóa được đọc đều đã được khởi tạo; khởi tạo chỉ xảy ra khi thiếu khóa, không ghi đè mỗi lượt chạy.
- [ ] Không có hai widget cùng khóa; widget theo bản ghi dùng mã ổn định, không dùng số thứ tự dễ đổi.
- [ ] Callback được truyền dưới dạng hàm; giá trị vừa nhập được đọc từ khóa widget, không lấy nhầm từ `args` cũ.
- [ ] Form có nút gửi, không lồng form và không gắn callback thay đổi lên trường bên trong form.
- [ ] Gửi Phụ kiện, 300–1000 cho đúng A01/A02; bật Hiện mã hàng không làm tăng số lần lọc.
- [ ] Gửi nhóm rỗng hoặc khoảng giá đảo chiều hiện lỗi và giữ báo cáo hợp lệ trước đó cùng điều kiện cũ.
- [ ] Giá 650–650 có thể khớp D02; kết quả `[]` được phân biệt rõ với chưa có báo cáo `None`.
- [ ] Đặt lại chạy trước khi dựng lại widget, đưa form, báo cáo, lỗi, bộ đếm và tùy chọn trình bày về mặc định.
- [ ] Không gọi nghiệp vụ cả trong callback lẫn nhánh gửi form; tác dụng phụ không nằm ở đầu script chạy vô điều kiện.
- [ ] Dữ liệu phải sống khi widget bị ẩn có khóa riêng; dữ liệu phải sống qua phiên được lưu ngoài Session State.
- [ ] Phiên bản Streamlit đã kiểm thử được ghi trong cấu hình phụ thuộc; không hiển thị thông tin bí mật hoặc kết nối dịch vụ khi gỡ lỗi trạng thái.

## Tổng kết

Điểm cốt lõi là giữ đúng hướng phụ thuộc: **widget nhận đầu vào, hành động hợp lệ cập nhật trạng thái, rồi giao diện đọc trạng thái để hiển thị**. Khi phân biệt rõ đầu vào đang chỉnh, điều kiện đã áp dụng và kết quả đã lưu, cơ chế chạy lại của Streamlit trở thành một quy tắc có thể dự đoán thay vì một nguồn lỗi khó hiểu.

## Tài liệu tham khảo

1. [Streamlit — Understanding widget behavior](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior): Tra cứu định danh widget, thứ tự cập nhật giá trị, callback và vòng đời dọn trạng thái widget.
2. [Streamlit — Using forms](https://docs.streamlit.io/develop/concepts/architecture/forms): Tra cứu cách gom đầu vào, thời điểm gửi form và cách đọc giá trị trong callback nút gửi.
3. [Streamlit — st.session_state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state): Tra cứu khởi tạo, đọc/ghi trạng thái, giới hạn vòng đời phiên và hạn chế sửa widget sau khi tạo.
4. [Streamlit — Button behavior and examples](https://docs.streamlit.io/develop/concepts/design/buttons): Tra cứu trạng thái tạm thời của nút và các mẫu giữ kết quả qua nhiều lượt chạy.
5. [Streamlit — st.rerun](https://docs.streamlit.io/develop/api-reference/execution-flow/st.rerun): Tra cứu tác động dừng lượt chạy hiện tại và các lưu ý khi yêu cầu chạy lại thủ công.
6. [Streamlit — Caching overview](https://docs.streamlit.io/develop/concepts/architecture/caching): Tra cứu khác biệt giữa tái sử dụng dữ liệu/tài nguyên và trạng thái riêng của một phiên.
