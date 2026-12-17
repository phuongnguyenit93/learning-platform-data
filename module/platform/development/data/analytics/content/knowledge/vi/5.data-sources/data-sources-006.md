# Đọc JSON lồng nhau và xác định mỗi dòng sau khi tách mảng đại diện cho điều gì

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **object**, **array**, giá trị đơn (*scalar*), **null** và trường không tồn tại trong JSON; đọc được quan hệ giữa phần tử cha và con.
2. Xác định **grain (độ hạt)** của dữ liệu trước và sau các phép tách mảng (*explode*, *unnest*, *flatten*), đồng thời chọn khóa phù hợp cho từng mức.
3. Giải thích vì sao một đối tượng cha có thể sinh nhiều dòng, biến mất khỏi bảng con hoặc bị nhân bản khi tách nhiều mảng độc lập.
4. Dùng Python với pandas để tạo bảng cha và bảng con riêng, kiểm tra quan hệ một–nhiều và đối soát số bản ghi, số tiền.
5. Thiết kế bảng phân tích phục vụ KPI, phân khúc và kiểm định giả thuyết mà không đếm trùng đơn hàng, khách hàng hoặc doanh thu.

Trong module **DATA_ANALYTICS**, câu hỏi kinh doanh thường được trả lời từ nhiều nguồn: API, sự kiện ứng dụng, dữ liệu giao dịch, tệp xuất từ nền tảng thương mại điện tử hoặc dịch vụ bên thứ ba. Không ít nguồn trả về **JSON lồng nhau**. Trước khi khám phá bằng Python hoặc R, làm thống kê, thử nghiệm hay dự báo, người phân tích phải hiểu **mỗi dòng dữ liệu thực sự biểu diễn điều gì**. Bài thuộc phần **Nguồn dữ liệu** tập trung vào bước diễn giải cấu trúc đó.

## 1. JSON lồng nhau có những thành phần nào?

JSON biểu diễn dữ liệu bằng một số loại giá trị cơ bản:

| Thành phần | Cú pháp ví dụ | Ý nghĩa khi phân tích |
| --- | --- | --- |
| **Object** | {"id": "O101", "status": "paid"} | Tập thuộc tính của một đối tượng; trường con có thể tiếp tục là object hoặc array. |
| **Array** | [{"sku": "A"}, {"sku": "B"}] | Danh sách phần tử có thứ tự; số phần tử có thể bằng 0, 1 hoặc nhiều hơn. |
| **Scalar** | "paid", 180000, true | Một giá trị văn bản, số hoặc boolean. |
| **null** | "customer": null | Trường tồn tại nhưng giá trị là null; ý nghĩa nghiệp vụ cần được làm rõ. |
| **Trường vắng mặt** | Object không có khóa customer | Không có trường được cung cấp; không tự suy ra bằng null hay danh sách rỗng. |

Ví dụ, trong object đơn hàng:

~~~json
{
  "order_id": "O101",
  "customer": {"customer_id": "C01", "segment": "returning"},
  "items": [
    {"line_no": 1, "sku": "A", "quantity": 2},
    {"line_no": 2, "sku": "B", "quantity": 1}
  ]
}
~~~

- **order_id** là thuộc tính cấp **đơn hàng**.
- **customer** là object lồng; việc lấy **customer.customer_id** ra một cột **không** tạo thêm dòng vì đây là thuộc tính của đơn hàng.
- **items** là mảng hai object; nếu tách thành bảng dòng hàng, **một đơn O101 sinh hai dòng**.
- **sku**, **quantity** và **line_no** thuộc **dòng hàng**, không phải toàn bộ đơn hàng.

JSON không tự cam kết một mảng chứa những phần tử duy nhất. Ví dụ, hai phần tử có cùng **sku** có thể vẫn là hai dòng hàng hợp lệ. Khóa phân biệt chúng phải dựa vào hợp đồng dữ liệu, thường là **(order_id, line_no)** hoặc một định danh dòng hàng rõ ràng.

## 2. Đọc cấu trúc theo đường đi từ cha đến con

Xét một phản hồi API **giả định** gồm ba đơn hàng. Thời gian sử dụng múi giờ +07:00; số tiền là VND. Để tập trung vào grain, ví dụ giả định giá trị đơn bằng tổng giá trị dòng hàng, đồng thời bằng tổng các giao dịch thanh toán thành công của cùng đơn; không xét thuế, giảm giá và hoàn tiền.

~~~json
{
  "orders": [
    {
      "order_id": "O101",
      "created_at": "2026-11-01T09:00:00+07:00",
      "status": "paid",
      "order_total_vnd": 180000,
      "customer": {"customer_id": "C01", "segment": "returning"},
      "items": [
        {"line_no": 1, "sku": "A", "quantity": 2, "unit_price_vnd": 50000},
        {"line_no": 2, "sku": "B", "quantity": 1, "unit_price_vnd": 80000}
      ],
      "payments": [
        {"payment_id": "P01", "amount_vnd": 120000},
        {"payment_id": "P02", "amount_vnd": 60000}
      ]
    },
    {
      "order_id": "O102",
      "created_at": "2026-11-01T10:00:00+07:00",
      "status": "paid",
      "order_total_vnd": 75000,
      "customer": {"customer_id": "C02", "segment": "new"},
      "items": [
        {"line_no": 1, "sku": "C", "quantity": 3, "unit_price_vnd": 25000}
      ],
      "payments": [
        {"payment_id": "P03", "amount_vnd": 75000}
      ]
    },
    {
      "order_id": "O103",
      "created_at": "2026-11-02T11:00:00+07:00",
      "status": "cancelled",
      "order_total_vnd": 0,
      "customer": null,
      "items": [],
      "payments": []
    }
  ]
}
~~~

Phân tích cấu trúc:

~~~text
Phản hồi API (một object)
└── orders (array: 3 object)
    └── mỗi order (grain: một đơn hàng)
        ├── order_id, status, order_total_vnd (scalar)
        ├── customer (object hoặc null)
        │   ├── customer_id
        │   └── segment
        ├── items (array: 0..N dòng hàng)
        │   └── line_no, sku, quantity, unit_price_vnd
        └── payments (array: 0..M giao dịch thanh toán)
            └── payment_id, amount_vnd
~~~

Phải tách hai tầng:

1. **orders** của phản hồi là mảng các **đơn hàng**. Tách mảng này tạo **ba dòng cấp đơn**.
2. **items** và **payments** là hai mảng con **khác loại** của mỗi đơn. Tách từng mảng sẽ tạo các bảng có grain khác nhau.

Không thể nhìn thấy ba dòng trong một bảng rồi mặc nhiên coi đó là ba đơn: khi đã tách mảng **items**, ba dòng có thể chỉ tương ứng **ba dòng hàng của hai đơn**. Muốn biết grain phải xem đường đi từ phần tử gốc đến phần tử đang biểu diễn và khóa nhận diện ở mức đó.

## 3. Mỗi dòng sau khi tách mảng đại diện cho điều gì?

### 3.1. Bảng cha: một dòng trên một đơn hàng

Tách duy nhất mảng **orders**, đồng thời trải phẳng object **customer** thành thuộc tính:

| order_id | status | customer_id | segment | order_total_vnd | Số items | Số payments |
| --- | --- | --- | --- | ---: | ---: | ---: |
| O101 | paid | C01 | returning | 180.000 | 2 | 2 |
| O102 | paid | C02 | new | 75.000 | 1 | 1 |
| O103 | cancelled | null | không xác định | 0 | 0 | 0 |

**Grain: một dòng = một order_id**, với giả định mỗi order_id duy nhất trong phản hồi. Các cột số lượng mảng ở đây là thông tin đếm; việc đếm các phần tử con **chưa** làm bảng cha có thêm dòng.

Ở mức này, **COUNT(order_id) = 3**, số đơn đã thanh toán là **2**, và tổng giá trị đơn đã thanh toán là **255.000 VND**. Người ta cũng có thể tính số khách mua hàng duy nhất (**C01, C02**) từ hai đơn đã thanh toán; không tính **customer_id = null** như một khách có định danh.

### 3.2. Bảng items: một dòng trên một dòng hàng trong đơn

Khi tách **items** của từng đơn và giữ lại **order_id** làm khóa cha:

| order_id | line_no | sku | quantity | unit_price_vnd | line_amount_vnd |
| --- | ---: | --- | ---: | ---: | ---: |
| O101 | 1 | A | 2 | 50.000 | 100.000 |
| O101 | 2 | B | 1 | 80.000 | 80.000 |
| O102 | 1 | C | 3 | 25.000 | 75.000 |

**Grain: một dòng = (order_id, line_no)**. Có **3 dòng hàng**, nhưng chỉ liên quan **2 đơn**. O103 không xuất hiện vì mảng **items** của nó rỗng.

Tổng giá trị dòng hàng:

\[
2\times50.000+1\times80.000+3\times25.000=255.000\ \text{VND}.
\]

Như vậy, **COUNT(*) = 3** ở bảng này đếm **dòng hàng**; **COUNT(DISTINCT order_id) = 2** đếm **đơn có ít nhất một dòng hàng** trong phạm vi bảng; không được kết luận nguồn chỉ có hai đơn vì bảng con không chứa O103.

### 3.3. Bảng payments: một dòng trên một giao dịch thanh toán

Tách **payments** riêng:

| order_id | payment_id | amount_vnd |
| --- | --- | ---: |
| O101 | P01 | 120.000 |
| O101 | P02 | 60.000 |
| O102 | P03 | 75.000 |

**Grain: một dòng = một payment_id**, trong ví dụ giả định các payment_id là duy nhất toàn nguồn. Có **3 giao dịch thanh toán** thuộc **2 đơn**. Đơn O101 có hai lần thanh toán, không phải hai đơn hàng.

Tổng các khoản thanh toán **thành công** được ghi trong ví dụ là **255.000 VND**. Trong nguồn thực, nếu mảng payments còn chứa thanh toán lỗi, ủy quyền (*authorization*) hoặc giao dịch hoàn tiền, phải kiểm tra **payment_status**, loại giao dịch, tiền tệ và thời điểm trước khi dùng **SUM(amount_vnd)** làm tiền thu thực tế.

### 3.4. Bảng khác grain có thể cùng số dòng một cách tình cờ

Trong ví dụ, bảng items và payments đều có ba dòng. Nhưng **một dòng hàng và một thanh toán là hai sự kiện kinh doanh khác nhau**. Hai số đếm bằng nhau không làm hai bảng có cùng grain hoặc cho phép nối tương ứng theo thứ tự dòng.

| Bảng | Khóa nhận diện | Ý nghĩa một dòng | Đơn vị để SUM |
| --- | --- | --- | --- |
| orders | order_id | Một đơn hàng | order_total_vnd, nếu mỗi đơn chỉ góp một lần và bộ lọc hợp lệ |
| items | (order_id, line_no) | Một dòng hàng thuộc đơn | quantity và quantity × unit_price_vnd |
| payments | payment_id (hoặc khóa theo hợp đồng nguồn) | Một giao dịch thanh toán | amount_vnd của đúng loại giao dịch |

**Câu hỏi phải hỏi trước mỗi phép tách:** “Sau thao tác này, một dòng mới là một đơn, một dòng hàng, một lần thanh toán hay một tổ hợp của nhiều phần tử?”

## 4. Rủi ro nhân bản khi tách hai mảng độc lập

Giả sử ta tách **items** và **payments** vào **cùng một bảng** bằng cách ghép mỗi dòng hàng với mỗi giao dịch thanh toán thuộc cùng order_id.

Với O101, có **2 items** và **2 payments**. Ghép theo order_id tạo **2 × 2 = 4** tổ hợp:

| order_id | line_no | line_amount_vnd | payment_id | amount_vnd |
| --- | ---: | ---: | --- | ---: |
| O101 | 1 | 100.000 | P01 | 120.000 |
| O101 | 1 | 100.000 | P02 | 60.000 |
| O101 | 2 | 80.000 | P01 | 120.000 |
| O101 | 2 | 80.000 | P02 | 60.000 |

Ở bảng này, **mỗi dòng = một cặp (dòng hàng, giao dịch thanh toán) cùng đơn**, **không** phải một dòng hàng duy nhất hay một giao dịch thanh toán duy nhất. Không có thông tin nào trong JSON giả định cho biết P01 thanh toán riêng SKU A hay SKU B; phép JOIN chỉ tạo mọi tổ hợp có thể, **không suy ra quan hệ phân bổ thanh toán với sản phẩm**.

Nếu tiếp tục thêm O102 (1 item × 1 payment), có **5 dòng** trong kết quả JOIN giữa hai bảng con. Nếu trực tiếp cộng **line_amount_vnd** từ bảng này:

\[
(100.000+100.000+80.000+80.000)+75.000
=435.000\ \text{VND}.
\]

Kết quả **435.000 VND là sai** so với **255.000 VND**: các dòng hàng của O101 bị lặp hai lần. Cộng **amount_vnd** sau JOIN cũng sai tương tự vì mỗi khoản thanh toán của O101 xuất hiện hai lần.

**Mẫu số dòng sau khi tách đồng thời các mảng:**

- Với một cha có \(n\) phần tử trong mảng A và \(m\) phần tử trong mảng B, **INNER JOIN** hai bảng con theo khóa cha tạo \(n\times m\) dòng nếu không có điều kiện ghép cụ thể khác.
- Nếu một mảng rỗng, phép INNER JOIN trên các bảng con tạo **0 dòng** cho cha đó.
- Nếu dùng **LEFT JOIN**, có thể giữ một dòng với các cột con **null** cho cha không có phần tử; dòng giữ chỗ đó **không đại diện cho một item hay payment có thật**.

**Không** sửa lỗi bằng **SUM(DISTINCT line_amount_vnd)**: hai dòng hàng khác nhau có thể có cùng số tiền, khiến DISTINCT xóa nhầm một khoản hợp lệ. Cũng không dựa vào **COUNT(DISTINCT order_id)** để sửa mọi phép SUM; đếm distinct đơn và cộng tiền ở mức đơn là hai bài toán khác nhau.

Giải pháp bền vững là **giữ từng bảng con ở grain riêng**; chỉ kết hợp sau khi tổng hợp mỗi bảng về **một dòng trên một order_id**, hoặc khi có **khóa nghiệp vụ nối trực tiếp** giữa hai loại phần tử.

~~~text
                   orders: 1 dòng / order_id
                     /                 \
                    /                   \
 items: 1 dòng / dòng hàng       payments: 1 dòng / payment_id
                    \                   /
                     \  GROUP BY order_id
                      \                 /
               item_total/order   payment_total/order
                      \                 /
                       JOIN 1:1 theo order_id
                        -> vẫn 1 dòng / đơn
~~~

## 5. Phân biệt mảng rỗng, null và trường không tồn tại

Khi đọc JSON thực tế, không nên đồng nhất ba trường hợp:

~~~json
{
  "A": {"items": []},
  "B": {"items": null},
  "C": {}
}
~~~

| Trường hợp | Dữ liệu trực tiếp nói gì? | Cần lưu ý |
| --- | --- | --- |
| **items: []** | Trường items là một mảng hiện có nhưng không có phần tử. | Có thể hiểu “không có item” **nếu** hợp đồng API xác nhận danh sách được cung cấp đầy đủ. |
| **items: null** | Trường hiện diện nhưng giá trị null, không phải mảng. | Có thể nghĩa là chưa biết, không áp dụng hoặc chưa tải; không tự coi là 0 item. |
| **Không có items** | JSON không cung cấp trường. | Có thể do API dùng phiên bản khác, quyền truy cập, tùy chọn phân trang hoặc trường bị bỏ qua. |

Các thư viện có thể xử lý ba trường hợp khác nhau hoặc chuyển chúng thành cùng một giá trị thiếu khi chuẩn hóa. Khi dữ liệu bị mất ngữ nghĩa đó, rất khó phân biệt **số lượng thực sự bằng 0** với **không biết số lượng**.

Nên lưu cờ nguồn, ví dụ:

- **items_field_state = array_nonempty** khi mảng có phần tử.
- **items_field_state = array_empty** khi mảng rỗng.
- **items_field_state = null** khi giá trị JSON null.
- **items_field_state = missing** khi trường không tồn tại.
- **items_field_state = invalid_type** khi trường có kiểu ngoài hợp đồng như chuỗi hoặc object.

Với phân trang API, đôi khi **items: []** chỉ là trang hiện tại không có phần tử; không thể kết luận đơn hàng không có dòng hàng nếu chưa kiểm tra cursor, offset hoặc cờ **has_more** của toàn bộ bộ sưu tập.

### Tách mảng có thể làm cha biến mất hoặc tạo dòng giữ chỗ

Một phép tách mảng theo kiểu **chỉ trả về các phần tử** sẽ tạo 0 dòng cho mảng rỗng. Ngược lại, thao tác kiểu **giữ mọi cha** thường tạo một dòng với giá trị con thiếu khi mảng rỗng, để cha không biến mất.

Do đó, phải phân biệt:

- **Số dòng sau khi giữ cha**: có thể bao gồm dòng không có item.
- **Số phần tử item thực sự**: chỉ đếm các phần tử con hợp lệ.
- **Số đơn từ nguồn cha**: phải đếm ở bảng cha, nhất là khi có đơn không có item.

Ví dụ pandas **explode** trên danh sách rỗng có thể giữ một dòng với giá trị **NaN**; pandas **json_normalize(record_path="items")** chỉ tạo dòng từ phần tử thật của mảng. Không nên lấy **len()** của bảng đã explode và mặc định đó là số item thật khi có dòng giữ chỗ.

## 6. Thực hành Python: tách bảng cha và bảng con với pandas

Đoạn mã dưới đây chạy độc lập với thư viện pandas. Nó dựng lại **đúng ba đơn hàng giả định** đã nêu, giữ bảng đơn ở grain riêng và tạo hai bảng con độc lập. Mục đích là **hiểu cấu trúc và kiểm tra tính đúng**, không phải suy luận rằng mọi API đều có các trường giống ví dụ.

~~~python
import pandas as pd

orders = [
    {
        "order_id": "O101",
        "created_at": "2026-11-01T09:00:00+07:00",
        "status": "paid",
        "order_total_vnd": 180000,
        "customer": {"customer_id": "C01", "segment": "returning"},
        "items": [
            {"line_no": 1, "sku": "A", "quantity": 2, "unit_price_vnd": 50000},
            {"line_no": 2, "sku": "B", "quantity": 1, "unit_price_vnd": 80000},
        ],
        "payments": [
            {"payment_id": "P01", "amount_vnd": 120000},
            {"payment_id": "P02", "amount_vnd": 60000},
        ],
    },
    {
        "order_id": "O102",
        "created_at": "2026-11-01T10:00:00+07:00",
        "status": "paid",
        "order_total_vnd": 75000,
        "customer": {"customer_id": "C02", "segment": "new"},
        "items": [
            {"line_no": 1, "sku": "C", "quantity": 3, "unit_price_vnd": 25000},
        ],
        "payments": [{"payment_id": "P03", "amount_vnd": 75000}],
    },
    {
        "order_id": "O103",
        "created_at": "2026-11-02T11:00:00+07:00",
        "status": "cancelled",
        "order_total_vnd": 0,
        "customer": None,
        "items": [],
        "payments": [],
    },
]

# 1. Grain cha: một dòng cho mỗi đơn.
# json_normalize trải phẳng object customer thành các cột thuộc tính.
orders_flat = pd.json_normalize(orders, sep="__")
parents = orders_flat[
    ["order_id", "created_at", "status",
     "order_total_vnd", "customer__customer_id"]
].copy()
assert parents["order_id"].notna().all()
assert parents["order_id"].is_unique
assert len(parents) == 3

# 2. Grain item: một dòng (order_id, line_no).
items = pd.json_normalize(
    orders, record_path="items", meta=["order_id"]
)
items["line_amount_vnd"] = (
    items["quantity"] * items["unit_price_vnd"]
)
assert not items.duplicated(["order_id", "line_no"]).any()
assert items["order_id"].isin(parents["order_id"]).all()
assert len(items) == 3  # O103 có items=[] -> không sinh item.

# 3. Grain thanh toán: một dòng trên payment_id.
payments = pd.json_normalize(
    orders, record_path="payments", meta=["order_id"]
)
assert payments["payment_id"].is_unique
assert payments["order_id"].isin(parents["order_id"]).all()
assert len(payments) == 3

print("Parents:", len(parents))  # 3 đơn.
print("Items:", len(items))      # 3 dòng hàng.
print("Payments:", len(payments))  # 3 giao dịch thanh toán.

# 4. Chứng minh bẫy: JOIN hai bảng con theo order_id.
wrong_join = items.merge(payments, on="order_id", how="inner")
assert len(wrong_join) == 5       # O101: 2x2, O102: 1x1.
assert wrong_join["line_amount_vnd"].sum() == 435000  # SAI.

# 5. Tổng hợp mỗi bảng con về 1 dòng / order_id rồi mới JOIN.
item_totals = (
    items.groupby("order_id", as_index=False)["line_amount_vnd"].sum()
)
payment_totals = (
    payments.groupby("order_id", as_index=False)["amount_vnd"].sum()
)
checked = (
    parents.merge(item_totals, on="order_id",
                  how="left", validate="one_to_one")
           .merge(payment_totals, on="order_id",
                  how="left", validate="one_to_one")
)

# Chỉ an toàn thay missing bằng 0 vì dữ liệu mẫu có items/payments
# là các mảng đầy đủ và O103 thực sự chứa mảng rỗng.
checked[["line_amount_vnd", "amount_vnd"]] = checked[
    ["line_amount_vnd", "amount_vnd"]
].fillna(0)

paid = checked["status"].eq("paid")
assert (checked.loc[paid, "order_total_vnd"]
        == checked.loc[paid, "line_amount_vnd"]).all()
assert (checked.loc[paid, "order_total_vnd"]
        == checked.loc[paid, "amount_vnd"]).all()
assert len(checked) == len(parents)  # Vẫn 3 dòng cấp đơn.
print(checked)
print("Paid revenue:", checked.loc[paid, "order_total_vnd"].sum())
# Paid revenue = 255000 VND.
~~~

**Vì sao dùng các phép kiểm tra trên?**

- **is_unique** trên bảng cha xác nhận không có hai dòng cùng order_id trong dữ liệu ví dụ.
- **duplicated(["order_id", "line_no"])** bảo đảm khóa logic cấp dòng hàng.
- **isin** xác nhận mỗi phần tử con có cha tương ứng.
- **validate="one_to_one"** sau khi GROUP BY yêu cầu kết quả ghép không vượt một dòng trên mỗi order_id ở mỗi phía.
- Đối soát **order_total_vnd = tổng dòng hàng = tổng thanh toán** chỉ có ý nghĩa vì ví dụ đã nêu rõ các giả định kế toán và loại giao dịch.

Trong dữ liệu thật, số tiền có thể khác vì thuế, vận chuyển, giảm giá, tiền tệ, hoàn tiền, thanh toán tách nhiều đợt hoặc thời điểm chốt. Lúc đó, phải định nghĩa rõ số đo được so sánh thay vì ép các tổng bằng nhau.

### 6.1. Đọc JSON trực tiếp từ chuỗi hoặc tệp

Nếu có một **chuỗi JSON hợp lệ** đúng dạng ví dụ ở mục 2, Python có thể đọc như sau:

~~~python
import json

# json_text là chuỗi chứa toàn bộ JSON ở mục 2.
payload = json.loads(json_text)
orders = payload["orders"]

assert isinstance(orders, list)
assert all(isinstance(row, dict) for row in orders)
~~~

Nếu lưu phản hồi JSON trong tệp UTF-8 (ví dụ **orders.json**), có thể thay hai dòng đầu bằng:

~~~python
import json

with open("orders.json", "r", encoding="utf-8") as file:
    payload = json.load(file)
orders = payload["orders"]
~~~

**Lưu ý nguồn:** một tệp JSON chứa **một object có mảng orders** khác với tệp **JSON Lines/NDJSON** có **mỗi dòng văn bản là một object JSON độc lập**. Với NDJSON, cần đọc theo từng dòng hoặc dùng chế độ **lines=True** phù hợp của pandas; không thể mặc định gọi json.load để nhận một object duy nhất.

### 6.2. Nhận diện null, mảng rỗng và trường thiếu trước khi chuẩn hóa

~~~python
def array_state(obj, field):
    if field not in obj:
        return "missing"
    value = obj[field]
    if value is None:
        return "null"
    if not isinstance(value, list):
        return "invalid_type"
    return "array_empty" if len(value) == 0 else "array_nonempty"

for order in orders:
    print(order["order_id"], array_state(order, "items"))
# O101 array_nonempty; O102 array_nonempty; O103 array_empty.
~~~

Chỉ chuẩn hóa theo **record_path** sau khi đã kiểm tra rằng các bản ghi cần xử lý có mảng đúng kiểu. Với trường thiếu hoặc null ngoài hợp đồng, nên ghi nhận chất lượng dữ liệu và xử lý theo chính sách được thống nhất; không tự động chuyển mọi giá trị đó thành danh sách rỗng.

## 7. Hiểu rõ hai cách tách mảng trong pandas

Hai thao tác hay gặp có hành vi khác nhau:

**Cách A — tạo bảng con bằng record_path.** Trong ví dụ ở mục 6, **pd.json_normalize(orders, record_path="items", meta=["order_id"])** tạo **chỉ các phần tử item thật**, kèm khóa cha. Với O103, mảng rỗng không sinh dòng con.

**Cách B — explode một cột danh sách.** Nếu mỗi dòng của DataFrame ban đầu là một đơn và cột items chứa một danh sách:

~~~python
raw = pd.DataFrame([
    {"order_id": "O101", "items": [{"sku": "A"}, {"sku": "B"}]},
    {"order_id": "O102", "items": [{"sku": "C"}]},
    {"order_id": "O103", "items": []},
])

exploded = raw.explode("items", ignore_index=True)
print(exploded)
# O101 có 2 dòng, O102 có 1 dòng,
# O103 giữ 1 dòng với items = NaN.

real_item_rows = exploded["items"].notna().sum()
assert real_item_rows == 3
assert len(exploded) == 4  # Có một dòng giữ chỗ cho O103.
~~~

Vì vậy **len(exploded) = 4** đếm số dòng của kết quả đã giữ cha, **không phải 4 item**. Trong các bảng như vậy, hãy tách **dòng có phần tử con hợp lệ** khỏi **dòng giữ chỗ** trước khi tính chỉ số ở grain item.

Ngoài ra, các thư viện có thể xử lý mảng rỗng, null và kiểu hỗn hợp khác nhau qua phiên bản. Với dữ liệu sản xuất, cần chạy một kiểm tra nhỏ trên các trường hợp biên và khóa chặt hợp đồng dữ liệu.

## 8. Nếu JSON có nhiều tầng mảng lồng nhau?

Giả sử trong một đơn còn có mảng **shipments**, và mỗi shipment có mảng **tracking_events**:

~~~json
{
  "order_id": "O201",
  "shipments": [
    {
      "shipment_id": "S1",
      "tracking_events": [
        {"event_id": "E1", "status": "picked_up"},
        {"event_id": "E2", "status": "in_transit"}
      ]
    },
    {
      "shipment_id": "S2",
      "tracking_events": [
        {"event_id": "E3", "status": "delivered"}
      ]
    }
  ]
}
~~~

Nếu tách **shipments**, có 2 dòng với grain **một shipment**. Nếu tách tiếp **tracking_events** bên trong từng shipment, có 3 dòng với grain **một sự kiện theo dõi của shipment**, không phải 3 shipment hay 3 đơn hàng.

| order_id | shipment_id | event_id | status |
| --- | --- | --- | --- |
| O201 | S1 | E1 | picked_up |
| O201 | S1 | E2 | in_transit |
| O201 | S2 | E3 | delivered |

Khóa logic có thể là **(order_id, shipment_id, event_id)** nếu event_id chỉ duy nhất trong phạm vi shipment. Trong một hệ thống khác, **event_id** có thể duy nhất toàn nguồn; phải đọc hợp đồng dữ liệu trước khi lựa chọn.

Với pandas, có thể đi từng tầng bằng cách lấy shipment và sự kiện:

~~~python
order = {
    "order_id": "O201",
    "shipments": [
        {"shipment_id": "S1", "tracking_events": [
            {"event_id": "E1", "status": "picked_up"},
            {"event_id": "E2", "status": "in_transit"}]},
        {"shipment_id": "S2", "tracking_events": [
            {"event_id": "E3", "status": "delivered"}]},
    ],
}

rows = []
for shipment in order["shipments"]:
    for event in shipment["tracking_events"]:
        rows.append({
            "order_id": order["order_id"],
            "shipment_id": shipment["shipment_id"],
            "event_id": event["event_id"],
            "status": event["status"],
        })

tracking = pd.DataFrame(rows)
assert len(tracking) == 3
assert not tracking.duplicated(
    ["order_id", "shipment_id", "event_id"]
).any()
~~~

Ý nghĩa của mỗi phép tách quyết định khóa phải mang theo. Nếu mất **shipment_id**, người phân tích không còn biết sự kiện thuộc chuyến giao nào; nếu mất **order_id**, không thể nhóm chính xác về đơn hàng khi mã shipment chỉ duy nhất trong một phạm vi.

## 9. Ví dụ tương đương bằng SQL khi nguồn lưu JSON

Trong PostgreSQL, một bảng có thể lưu mỗi đơn ở một dòng với cột **payload** kiểu **jsonb**. Giả sử bảng **raw_orders** có **một dòng trên mỗi đơn** và payload chứa object đơn như các phần tử bên trong mảng orders ở ví dụ mục 2.

Để tạo bảng **item**, dùng toán tử lấy trường JSON và hàm mở mảng:

~~~sql
-- PostgreSQL: một dòng kết quả cho mỗi phần tử của mảng items.
-- Không bao gồm đơn không có item.
SELECT
    r.payload ->> 'order_id' AS order_id,
    (i.item ->> 'line_no')::integer AS line_no,
    i.item ->> 'sku' AS sku,
    (i.item ->> 'quantity')::integer AS quantity,
    (i.item ->> 'unit_price_vnd')::numeric AS unit_price_vnd
FROM raw_orders AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.payload -> 'items') = 'array'
        THEN r.payload -> 'items'
        ELSE '[]'::jsonb
    END
) AS i(item);
~~~

**Grain của kết quả:** một **phần tử item của một order**. Ở ví dụ, truy vấn tạo 3 dòng; O103 không xuất hiện. Điều kiện CASE ở đây chỉ ngăn lỗi kỹ thuật nếu items không phải mảng; trong hệ thống thật cần **ghi nhận riêng** các trường null, thiếu hoặc sai kiểu thay vì im lặng coi tất cả là không có item.

Nếu cần **giữ mọi đơn** khi danh sách rỗng, có thể dùng **LEFT JOIN LATERAL**:

~~~sql
SELECT
    r.payload ->> 'order_id' AS order_id,
    i.item ->> 'sku' AS sku
FROM raw_orders AS r
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.payload -> 'items') = 'array'
        THEN r.payload -> 'items'
        ELSE '[]'::jsonb
    END
) AS i(item) ON TRUE;
~~~

Với O103, truy vấn LEFT JOIN trả một dòng có **sku = NULL** để giữ cha. Vì thế **COUNT(*)** sẽ tính cả dòng giữ chỗ, còn **COUNT(i.item)** chỉ tính phần tử item thực tế. Hành vi này khác với việc tách riêng mảng item và chỉ giữ các phần tử có thật.

Khi cần cả items và payments, không nên CROSS JOIN LATERAL cả hai mảng rồi **SUM** tiền trong cùng một kết quả chi tiết. Hãy tổng hợp từng mảng về **một dòng trên mỗi order_id** trước, hoặc giữ thành hai tập con độc lập để tránh hiệu ứng nhân \(n\times m\).

## 10. Từ JSON đến KPI và kế hoạch phân tích

Cùng một phản hồi JSON có thể phục vụ các câu hỏi kinh doanh khác nhau, nhưng **mẫu số và đơn vị quan sát phải được định nghĩa lại cho đúng**:

| Câu hỏi | Grain cần thiết | Cách tính hoặc lưu ý |
| --- | --- | --- |
| Có bao nhiêu đơn đã thanh toán? | Đơn hàng | Đếm order_id duy nhất có trạng thái hợp lệ; không đếm dòng item/payment. |
| Giá trị đơn trung bình (AOV)? | Đơn hàng | Tổng giá trị đơn hợp lệ / số đơn hợp lệ; không AVG giá trị trên dòng đã JOIN nhiều–nhiều. |
| Số lượng bán theo SKU? | Dòng hàng | SUM(quantity) theo sku, sau khi xác định đơn/hoàn trả nào được tính. |
| Bao nhiêu lần thanh toán? | Giao dịch thanh toán | Đếm payment_id thỏa tiêu chí; một đơn có thể có nhiều lần thử và nhiều lần thanh toán. |
| Tỷ lệ thanh toán thành công? | Lần thử thanh toán hoặc đơn (phải chọn một) | Nếu theo lần thử: số lần thử thành công / tổng lần thử. Nếu theo đơn: số đơn có thanh toán thành công / số đơn đủ điều kiện. Hai KPI không giống nhau. |
| Có bao nhiêu khách đã mua? | Khách hàng | COUNT DISTINCT customer_id của các đơn hợp lệ; xử lý khách null theo quy tắc được thống nhất. |
| Tỷ lệ đơn có nhiều dòng hàng? | Đơn hàng | Số đơn có COUNT(items) > 1 / số đơn trong phạm vi; đơn có mảng rỗng phải được giữ ở mẫu số nếu phù hợp. |

Một bảng dữ liệu **đẹp, phẳng** nhưng không có **khóa cha**, không có **khóa con** hoặc không ghi rõ **grain** có thể làm sai toàn bộ câu trả lời. Đặc biệt khi phân khúc khách, lập mô hình dự báo hoặc thử nghiệm, việc một khách/đơn có nhiều dòng sẽ tạo **trọng số ngầm**: khách có nhiều item có thể đóng góp nhiều lần vào tập dữ liệu, khiến các chỉ số trung bình và phép kiểm định không còn tương ứng với đơn vị nghiên cứu dự kiến.

Nếu đơn vị phân nhóm trong thử nghiệm là **người dùng** nhưng bảng sau tách là **dòng hàng**, việc coi từng dòng hàng là quan sát độc lập có thể làm sai sai số chuẩn và mức ý nghĩa thống kê. Cần tổng hợp hoặc dùng mô hình/ước lượng tính đến cấu trúc cụm theo đúng thiết kế nghiên cứu.

### Checklist trước khi phân tích JSON

1. **Điểm bắt đầu:** Phản hồi là một object có mảng gốc, danh sách object, hay NDJSON nhiều dòng?
2. **Cấu trúc:** Các trường nào là scalar, object, array; mảng nào lồng mảng nào?
3. **Grain:** Trước và sau mỗi phép tách, một dòng biểu diễn đúng đối tượng gì?
4. **Khóa:** Đâu là khóa cha và khóa con, có duy nhất trong phạm vi tương ứng không?
5. **Cardinality:** Mỗi cha có 0, 1 hay N phần tử? Hai mảng con là độc lập hay có khóa nối trực tiếp?
6. **Dữ liệu thiếu:** Phân biệt mảng rỗng, null, trường vắng mặt và phân trang chưa đầy đủ.
7. **Đối soát:** Có bảo toàn số cha, số phần tử, số tiền và phạm vi bộ lọc theo dự kiến không?
8. **KPI:** Tử số/mẫu số tính ở grain đơn, dòng hàng, thanh toán, phiên hay người dùng? Có bị nhân bản do JOIN không?
9. **Thời gian và trạng thái:** Chỉ lấy sự kiện/giao dịch thuộc cửa sổ, trạng thái và đơn vị tiền tệ phù hợp chưa?
10. **Tái lập:** Có lưu phiên bản cấu trúc API, quy tắc tách, khóa và điều kiện lọc để người khác kiểm tra lại không?

## 11. Bài tập thực hành

### Đề bài

Một API trả về hai object đơn hàng **giả định**, trong đó mỗi đơn có danh sách dòng hàng và danh sách thanh toán:

~~~json
[
  {
    "order_id": "O201",
    "items": [{"sku": "A"}, {"sku": "B"}],
    "payments": [{"id": "P1"}, {"id": "P2"}, {"id": "P3"}]
  },
  {
    "order_id": "O202",
    "items": [],
    "payments": [{"id": "P4"}]
  }
]
~~~

Hãy trả lời:

1. JSON gốc có bao nhiêu **đơn hàng**? Nếu tách **items** thành bảng con chỉ có phần tử thực tế, có bao nhiêu dòng và mỗi dòng biểu diễn điều gì?
2. Nếu tách **payments** riêng, có bao nhiêu dòng và khóa tự nhiên là gì trong phạm vi dữ liệu minh họa?
3. Nếu INNER JOIN hai bảng con theo **order_id**, tổng cộng có bao nhiêu dòng? Vì sao O202 không xuất hiện?
4. Nếu xuất phát từ bảng đơn hàng rồi **LEFT JOIN** cả items và payments theo order_id, số dòng là bao nhiêu? Dòng của O202 với item null có phải một mặt hàng thật không?
5. Đề xuất **ba bảng** với grain và khóa rõ ràng để có thể tính số đơn, số item và số giao dịch thanh toán mà không đếm trùng.
6. Nếu API có thêm một bản ghi **items: null**, bạn có nên tự coi đó là 0 item? Nêu phép kiểm tra cần có.

### Tự đối chiếu

<details>
<summary>Gợi ý lời giải</summary>

1. **2 đơn hàng**: O201 và O202. Bảng items chỉ có phần tử thực tế gồm **2 dòng**, mỗi dòng là một phần tử hàng của O201. O202 có danh sách rỗng nên không sinh dòng item.
2. Bảng payments có **4 dòng**: P1, P2, P3 và P4. Nếu id duy nhất toàn bộ nguồn như dữ liệu mẫu, có thể dùng **id**; nếu không, khóa có thể cần **(order_id, payment_id)**.
3. **6 dòng**: O201 có 2 item × 3 payments = 6 cặp; O202 có 0 item nên INNER JOIN với bảng item không giữ O202. Không có cặp nào chứng minh P1 “thuộc” riêng SKU A.
4. **7 dòng** nếu các phép nối giữ cha: O201 sinh 6 tổ hợp, O202 giữ một dòng với **item null** và payment P4. Dòng O202 là dòng giữ chỗ cho cha, **không** phải một item.
5. **orders**: một dòng trên order_id; **items**: một dòng trên (order_id, line_no) hoặc khóa item được xác nhận; **payments**: một dòng trên payment_id hoặc (order_id, payment_id), theo hợp đồng nguồn. Mỗi số đếm được lấy ở bảng có grain tương ứng.
6. **Không.** Cần xác định items có thực sự là mảng đầy đủ hay không, kiểm tra tài liệu nguồn, log API và mẫu những object cùng phiên bản; nên lưu trạng thái trường null riêng với mảng rỗng cho đến khi làm rõ.

</details>

## Ghi nhớ

- **Mảng được tách thành nhiều dòng theo phần tử**: tách items tạo dòng hàng, tách payments tạo giao dịch thanh toán. Thuộc tính object lồng có thể chỉ cần trải phẳng thành cột.
- **Grain thay đổi sau mỗi phép tách**. Hãy nói được “mỗi dòng = một …” và chỉ ra khóa nhận diện, thay vì chỉ nhìn vào số dòng.
- **Tách đồng thời hai mảng con độc lập** có thể tạo tích số lượng phần tử; không cộng trực tiếp các giá trị cấp con/cha từ bảng đã bị nhân bản.
- **Mảng rỗng, null và trường thiếu không đồng nghĩa**. Phân biệt dòng con thực tế với dòng giữ chỗ khi cần bảo toàn cha.
- **Lưu bảng cha và bảng con riêng**, kiểm tra khóa, quan hệ, số dòng và đối soát trước khi tính KPI hoặc diễn giải kết quả phân tích.

Khi nhận một tệp JSON lồng nhau, câu hỏi đầu tiên sau khi tách mảng nên luôn là: **“Một dòng của bảng mới đại diện cho đối tượng nào, và một đối tượng cha có thể xuất hiện bao nhiêu lần?”**
