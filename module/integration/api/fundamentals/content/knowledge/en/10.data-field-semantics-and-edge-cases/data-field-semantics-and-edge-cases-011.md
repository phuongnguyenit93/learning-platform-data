# Thiết kế tham chiếu, dữ liệu nhúng và ảnh chụp dữ liệu theo thời điểm

Khi thiết kế API tích hợp, không phải mọi thông tin xuất hiện trong một response đều có cùng vòng đời. Đơn hàng có thể **tham chiếu** đến khách hàng hiện tại, **nhúng** một số thông tin khách hàng cho màn hình xem nhanh và **lưu ảnh chụp** tên sản phẩm, giá bán tại lúc đặt hàng để phục vụ đối soát về sau. Nếu không mô tả rõ ba ý nghĩa này, client dễ hiểu nhầm một trường là dữ liệu hiện hành, cập nhật nhầm dữ liệu lịch sử hoặc dựa vào một bản sao đã lỗi thời.

Bài học thuộc chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên** của module nền tảng thiết kế API. Mục tiêu là biết chọn đúng dạng biểu diễn giữa các hệ thống, xác định nguồn sự thật của từng trường, diễn đạt rõ mốc thời gian và đưa các ràng buộc đó vào hợp đồng API.

## 1. Ba cách biểu diễn phục vụ ba mục đích khác nhau

Giả sử một hệ thống bán hàng cung cấp đơn hàng cho hệ thống kế toán. Đơn hàng có khách hàng, sản phẩm và đơn giá khi giao dịch được xác nhận.

| Cách biểu diễn | Ví dụ trong đơn hàng | Client có thể hiểu gì? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Tham chiếu (reference)** | **customer_id: "cus_42"**, **product_id: "prd_17"** | Chỉ định danh một tài nguyên khác | Muốn lấy trạng thái hiện hành có thể cần truy vấn tài nguyên nguồn |
| **Dữ liệu nhúng (embedded data)** | **customer: {"id": "cus_42", "display_name": "An"}** | Có dữ liệu liên quan ngay trong response | Cần biết dữ liệu có đầy đủ, mới và có được phép dùng để cập nhật hay không |
| **Ảnh chụp (snapshot)** | **product_snapshot: {"name": "Bình giữ nhiệt", "unit_price": ...}** | Giá trị được lưu cho một sự kiện hoặc thời điểm đã xác định | Phải nêu rõ thời điểm chụp, nguồn dữ liệu và quy tắc bất biến |

Ba cách trên **không loại trừ nhau**. Một trường tham chiếu giữ quan hệ lâu dài; một object nhúng cung cấp dữ liệu để đọc nhanh; một ảnh chụp giữ lại thông tin có giá trị lịch sử. Cùng một sản phẩm có thể xuất hiện qua cả ba cách, nhưng chúng **không đồng nghĩa**.

Câu hỏi thiết kế quan trọng nhất là: **giá trị này thể hiện thực thể hiện tại hay sự thật đã được ghi nhận tại một thời điểm?**

## 2. Thiết kế tham chiếu: định danh và quan hệ

Tham chiếu là cách diễn đạt rằng tài nguyên A có quan hệ với tài nguyên B mà không cần sao chép toàn bộ B.

~~~json
{
  "id": "ord_901",
  "customer_id": "cus_42",
  "sales_channel_id": "web_vn",
  "items": [
    {
      "product_id": "prd_17",
      "quantity": 2
    }
  ]
}
~~~

Đối với dữ liệu trên, **customer_id** là định danh khách hàng, **product_id** là định danh sản phẩm; **quantity** thuộc dòng hàng của đơn hàng, không phải thuộc tính của sản phẩm.

### 2.1. ID, URI và liên kết có vai trò khác nhau

Có hai kiểu tham chiếu thường gặp:

- **ID ổn định** trong miền dữ liệu, chẳng hạn **"cus_42"**, dùng để liên kết tài nguyên theo hợp đồng.
- **Liên kết URI** chỉ cách tìm hoặc thao tác với tài nguyên, chẳng hạn **"/v1/customers/cus_42"**.

Một response có thể cung cấp cả hai:

~~~json
{
  "customer_id": "cus_42",
  "links": {
    "customer": "/v1/customers/cus_42"
  }
}
~~~

ID không nhất thiết là URI, URI có thể thay đổi khi tuyến API hoặc phiên bản thay đổi. Nếu thiết kế coi URI là định danh chuẩn, cần công bố rõ tính ổn định của URI đó. Đặc biệt khi tích hợp nhiều hệ thống, không nên giả định rằng ID **"42"** có cùng nghĩa trong hệ thống CRM và ERP. Hợp đồng có thể dùng định danh kèm hệ nguồn hoặc một định danh ánh xạ:

~~~json
{
  "customer_ref": {
    "system": "crm",
    "id": "cus_42"
  }
}
~~~

Object **customer_ref** hữu ích khi một ID chỉ duy nhất trong phạm vi **system**. Tuy nhiên, không nên bổ sung nhiều lớp object khi toàn bộ API đã có quy ước ID thống nhất và không có nhu cầu phân biệt hệ nguồn.

### 2.2. Quy định ý nghĩa tồn tại của tham chiếu

Hợp đồng cần trả lời:

1. Client có được phép gửi một ID bất kỳ hay chỉ ID thuộc tenant/phạm vi mà caller được truy cập?
2. Khi tham chiếu được tạo, server có xác thực đối tượng tồn tại và đủ điều kiện sử dụng không?
3. Khi đối tượng bị ngừng hoạt động, đổi tên hoặc xóa, tham chiếu cũ có còn hợp lệ không?
4. Client có được phép đổi tham chiếu trong thao tác cập nhật hay quan hệ này bất biến sau khi xác nhận?

**Phân quyền phải được kiểm tra khi server giải tham chiếu**, kể cả khi định danh có dạng khó đoán. Tham chiếu thuộc tenant khác không được xem là hợp lệ chỉ vì ID tồn tại trong cơ sở dữ liệu. Tùy chính sách công bố tài nguyên, API có thể trả **403 Forbidden** hoặc **404 Not Found**; cần thống nhất thông điệp lỗi để không làm rò rỉ thông tin.

Không nên dựa vào tên hay email để làm khóa tham chiếu: các giá trị này có thể đổi, trùng hoặc được tái sử dụng. Dùng một định danh ổn định và mô tả rõ liệu nó có thể tái cấp cho đối tượng khác hay không.

### 2.3. Xóa tài nguyên được tham chiếu

Đơn hàng đã phát sinh không nên mất lịch sử khi một sản phẩm bị ngừng kinh doanh. Các lựa chọn gồm:

- Giữ tham chiếu đến bản ghi đã ngừng hoạt động hoặc đã lưu trữ.
- Cho phép tham chiếu trở thành không thể giải trực tiếp nhưng vẫn giữ ID lịch sử.
- Lưu thêm ảnh chụp dữ liệu quan trọng từ thời điểm giao dịch.

Không nên tự động chuyển tham chiếu sang sản phẩm “thay thế” chỉ vì tên giống nhau. Nếu có quan hệ thay thế, cần biểu diễn đó thành quan hệ riêng có ý nghĩa nghiệp vụ.

## 3. Dữ liệu nhúng: tiện đọc nhưng phải có phạm vi

Trong một số màn hình hoặc hệ thống tích hợp, client cần biết tên khách hàng cùng đơn hàng mà không muốn gọi thêm API khách hàng.

~~~json
{
  "id": "ord_901",
  "customer_id": "cus_42",
  "customer": {
    "id": "cus_42",
    "display_name": "An Nguyễn",
    "tier": "gold"
  }
}
~~~

**customer** ở đây là một biểu diễn nhúng tại thời điểm server dựng response. Nó có thể chỉ gồm một **tập con** thuộc tính khách hàng. Client không được mặc định rằng object nhúng là bản ghi khách hàng đầy đủ hoặc có thể gửi lại để cập nhật khách hàng.

### 3.1. Chọn nhúng khi nào?

Nhúng phù hợp khi thông tin được truy cập thường xuyên cùng tài nguyên chính, kích thước nhỏ và dễ mô tả trách nhiệm cập nhật. Chẳng hạn, nhúng mã và tên của phương thức giao hàng giúp hệ thống báo cáo hiển thị đơn hàng mà không phải truy vấn từng phương thức.

Nếu nhúng quá sâu, response có thể lớn và phát sinh vòng lặp: đơn hàng nhúng khách hàng, khách hàng lại nhúng toàn bộ đơn hàng. Vì thế API cần giới hạn độ sâu, số lượng và trường dữ liệu nhúng.

Một cách cho client lựa chọn là tham số **include**:

~~~http
GET /v1/orders/ord_901?include=customer HTTP/1.1
Accept: application/json
~~~

Khi không có **include**, response chỉ trả **customer_id**; khi yêu cầu **include=customer** và có quyền, server trả thêm **customer**. Đây là một **quy ước tùy chọn của API**, không phải tính năng tự có của HTTP. Hợp đồng phải định nghĩa các giá trị include hợp lệ, giới hạn số lần mở rộng, schema tương ứng và cách xử lý khi không thể lấy dữ liệu liên quan.

### 3.2. Tránh nhập nhằng giữa bản sao và nguồn sự thật

Nếu hệ thống CRM sở hữu tên khách hàng, một object khách hàng được nhúng trong response đơn hàng là bản biểu diễn **đọc** của thông tin CRM, trừ khi hợp đồng có quy định khác. Client gửi thao tác cập nhật đơn hàng không nên mặc nhiên được sửa tên khách hàng bằng cách thay nội dung object nhúng.

Hợp đồng có thể công bố:

| Trường | Chủ sở hữu/ngữ nghĩa | Có thể sửa qua endpoint đơn hàng? |
| --- | --- | --- |
| **customer_id** | Quan hệ đơn hàng → khách hàng | Chỉ khi nghiệp vụ cho phép đổi khách hàng |
| **customer.display_name** | Tên hiện hành lấy từ CRM | Không |
| **customer.tier** | Phân hạng do CRM tính | Không |
| **shipping_note** | Ghi chú giao hàng của đơn hàng | Có, theo quyền và trạng thái đơn hàng |

Nếu client có thể đọc bản nhúng nhưng không thể sửa, mô tả trường là **read-only** trong hợp đồng, chẳng hạn qua OpenAPI. Đối với JSON Schema thuần, thuộc tính **readOnly** là chú thích; không nên xem riêng thuộc tính này là cơ chế kiểm soát quyền trên server.

### 3.3. Độ mới và tính nhất quán của dữ liệu nhúng

Dữ liệu nhúng có thể được lấy từ cùng cơ sở dữ liệu, bộ nhớ đệm hoặc hệ thống khác. Response không tự bảo đảm rằng tất cả trường cùng mô tả **chính xác một thời điểm**.

Ví dụ, đơn hàng được đọc lúc 10:00:00 nhưng tên khách hàng lấy từ cache lúc 09:58:00. Nếu API yêu cầu tính nhất quán chặt, cần xây dựng cơ chế thực sự đáp ứng được điều đó; thêm một trường thời gian vào body không biến dữ liệu thành ảnh chụp nhất quán.

Có thể trả **embedded_as_of** hoặc **source_updated_at** khi thông tin về độ mới có giá trị thực tế, nhưng cần định nghĩa rõ:

- **embedded_as_of**: thời điểm lấy/ghi nhận biểu diễn nhúng theo quy ước API.
- **source_updated_at**: thời điểm nguồn cập nhật bản ghi theo nguồn dữ liệu, nếu biết.
- **fetched_at**: thời điểm hệ thống tích hợp tải dữ liệu.

Ba thời điểm này có thể khác nhau; không nên dùng chung tên **timestamp** cho mọi trường.

## 4. Ảnh chụp dữ liệu: giữ lại sự thật tại một mốc nghiệp vụ

Giả sử sản phẩm **prd_17** hôm nay có tên “Bình giữ nhiệt 500 ml”, giá niêm yết 120.000 VND; một tháng sau tên hoặc giá được thay đổi. Hóa đơn và tổng tiền của đơn hàng cũ vẫn phải phản ánh thỏa thuận **khi giao dịch được xác nhận**.

Vì vậy, dòng hàng của đơn hàng lưu cả ID sản phẩm lẫn ảnh chụp thông tin cần thiết:

~~~json
{
  "product_id": "prd_17",
  "quantity": 2,
  "product_snapshot": {
    "sku": "BT-500",
    "name": "Bình giữ nhiệt 500 ml",
    "unit_price": {
      "amount": 120000,
      "currency": "VND"
    },
    "captured_at": "2026-11-25T08:30:00Z"
  }
}
~~~

**product_id** tiếp tục chỉ tới sản phẩm hiện hành, còn **product_snapshot** ghi nhận thông tin liên quan đến giao dịch theo thời điểm **captured_at**. Đổi tên hoặc giá sản phẩm trong catalog **không được âm thầm viết lại ảnh chụp của đơn hàng đã xác nhận**.

### 4.1. Snapshot không nhất thiết là toàn bộ bản ghi

Chỉ lưu các trường cần để tái hiện nghiệp vụ: mã SKU, tên hiển thị khi bán, đơn giá thỏa thuận, thuế/phí hoặc khuyến mại thực tế áp dụng. Không cần sao chép mọi trường của sản phẩm, đặc biệt dữ liệu có thể nhạy cảm hoặc không liên quan như cấu hình nội bộ, lịch sử nhập kho, thông tin vận hành.

Snapshot là một **hợp đồng dữ liệu có chủ đích**, không phải một lần sao chép database tùy ý.

Ví dụ, để tái tạo tổng thanh toán, đơn hàng cần có quy tắc xác định tiền tệ, giảm giá, thuế, làm tròn và số tiền cuối cùng. Nếu chỉ lưu giá niêm yết của sản phẩm mà bỏ qua chiết khấu đã dùng thì ảnh chụp vẫn thiếu dữ liệu để đối soát.

### 4.2. Thời điểm nào phải được ghi nhận?

Một hệ thống có thể sử dụng nhiều mốc thời gian khác nhau:

| Trường thời gian | Ý nghĩa cần định nghĩa |
| --- | --- |
| **occurred_at** | Thời điểm sự kiện nghiệp vụ xảy ra, ví dụ đặt hàng |
| **captured_at** | Thời điểm hệ thống ghi lại giá trị vào ảnh chụp |
| **effective_at** | Thời điểm một chính sách, giá hoặc thỏa thuận bắt đầu có hiệu lực |
| **source_updated_at** | Thời điểm bản ghi ở hệ thống nguồn được cập nhật |
| **as_of** | Mốc mà một truy vấn lịch sử yêu cầu dữ liệu phản ánh, nếu hệ thống hỗ trợ |

Không thể suy ra các mốc này luôn bằng nhau. Ví dụ một đơn hàng được ghi nhận muộn sau khi mất kết nối: **occurred_at** có thể trước **captured_at**. Một bảng giá có hiệu lực từ ngày 01/12 dù được nhập vào hệ thống ngày 27/11: **effective_at** khác **source_updated_at**.

Nên dùng timestamp có múi giờ rõ ràng theo RFC 3339, ví dụ **2026-11-25T08:30:00Z**. Nếu nghiệp vụ dựa trên **ngày địa phương** như ngày xuất hóa đơn hoặc kỳ tính giá, hãy định nghĩa riêng ngày và múi giờ áp dụng, tránh suy diễn bằng cách cắt chuỗi UTC.

### 4.3. Ảnh chụp giao dịch và truy vấn lịch sử khác nhau

Có hai nhu cầu thường bị gọi chung là “snapshot”:

1. **Snapshot nghiệp vụ được lưu lại** khi sự kiện xảy ra. Ví dụ sản phẩm/giá trong đơn hàng đã xác nhận. Dữ liệu này phục vụ tái hiện giao dịch và thường không thay đổi tùy ý.
2. **Truy vấn trạng thái tại một thời điểm (point-in-time query)**. Ví dụ tìm hồ sơ sản phẩm theo trạng thái ngày 25/11. Tính năng này chỉ thực hiện được nếu nguồn có lịch sử phiên bản, bảng dữ liệu theo thời gian hoặc cơ chế tương đương.

Một API có thể hỗ trợ:

~~~http
GET /v1/products/prd_17?as_of=2026-11-25T08%3A30%3A00Z HTTP/1.1
~~~

Nhưng tham số **as_of** ở đây chỉ là ví dụ về hợp đồng tùy chọn. Không thể mặc định rằng mọi API đều truy vấn lịch sử được, rằng thời điểm nào cũng có dữ liệu, hoặc rằng một timestamp trong response bảo đảm ảnh chụp nhất quán giữa nhiều hệ thống.

Nếu API công bố hỗ trợ truy vấn lịch sử, cần giải thích độ phân giải thời gian, cách chọn phiên bản tại mốc yêu cầu, phạm vi dữ liệu được giữ, chính sách khi không còn lịch sử và ý nghĩa của các bản sửa hồi tố.

## 5. Kết hợp tham chiếu, nhúng và snapshot trong một response

Ví dụ dưới đây là một response đơn hàng. Trường **customer** phục vụ hiển thị thông tin khách hàng hiện hành gần thời điểm đọc, trong khi **product_snapshot** phục vụ tái hiện giao dịch:

~~~http
GET /v1/orders/ord_901?include=customer HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "confirmed_at": "2026-11-25T08:30:00Z",
    "customer_id": "cus_42",
    "customer": {
      "id": "cus_42",
      "display_name": "An Nguyễn"
    },
    "items": [
      {
        "product_id": "prd_17",
        "quantity": 2,
        "product_snapshot": {
          "sku": "BT-500",
          "name": "Bình giữ nhiệt 500 ml",
          "unit_price": {
            "amount": 120000,
            "currency": "VND"
          },
          "captured_at": "2026-11-25T08:30:00Z"
        }
      }
    ],
    "total": {
      "amount": 240000,
      "currency": "VND"
    }
  }
}
~~~

Ví dụ giả định chưa áp dụng thuế và giảm giá; **total.amount** bằng **quantity × unit_price.amount**. Trong hệ thống thực, tổng tiền phải được xác định theo quy tắc tính giá của giao dịch, không luôn suy ra từ giá catalog hiện tại hoặc chỉ bằng phép nhân đơn giản.

**Đọc hợp đồng theo từng tầng:**

- **data.id**, **status**, **confirmed_at**, **items.quantity** và **total** thuộc đơn hàng.
- **customer_id** tham chiếu một khách hàng; **customer** là bản dữ liệu nhúng chọn lọc.
- **items[].product_id** tham chiếu sản phẩm hiện hành.
- **items[].product_snapshot** chứa bản ghi giá trị giao dịch được chụp tại thời điểm xác nhận.

**Một thay đổi trong hệ thống nguồn có thể tác động khác nhau:** đổi **customer.display_name** có thể phản ánh trên response đơn hàng kế tiếp; đổi **product.name** hoặc giá niêm yết không làm thay đổi **product_snapshot** đã lưu; việc sản phẩm bị ẩn hoặc ngừng bán cũng không làm mất tên và giá giao dịch cũ.

## 6. Thiết kế schema diễn đạt đúng ngữ nghĩa

Schema không chỉ quy định “object hay string” mà còn cần mô tả **trường nào bắt buộc**, **trường nào tùy chọn**, **tính bất biến**, **đơn vị đo** và **mốc thời gian**. Ví dụ một phần JSON Schema Draft 2020-12 cho một dòng hàng:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderItem",
  "type": "object",
  "required": ["product_id", "quantity", "product_snapshot"],
  "properties": {
    "product_id": {
      "type": "string",
      "minLength": 1,
      "description": "ID sản phẩm hiện hành được tham chiếu"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "product_snapshot": {
      "type": "object",
      "description": "Giá trị được ghi nhận khi xác nhận đơn hàng",
      "required": ["sku", "name", "unit_price", "captured_at"],
      "properties": {
        "sku": {"type": "string"},
        "name": {"type": "string"},
        "unit_price": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {"type": "integer", "minimum": 0},
            "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}
          }
        },
        "captured_at": {"type": "string", "format": "date-time"}
      }
    }
  }
}
~~~

Schema này bảo đảm **product_id** là chuỗi, **quantity** là số nguyên dương, **product_snapshot** là object có các trường cần thiết. Trong ví dụ, **amount** là số nguyên theo đơn vị tiền tệ được hợp đồng quy định; nếu hỗ trợ tiền tệ có đơn vị nhỏ hơn hoặc các mức độ chính xác khác, cần quy định cách biểu diễn cụ thể. Thuộc tính **format: date-time** thể hiện cú pháp thời gian, nhưng một số bộ kiểm tra JSON Schema chỉ xác thực **format** khi đã bật chế độ assertion tương ứng.

Một số quy tắc phải được kiểm tra bằng nghiệp vụ hoặc cơ chế lưu trữ:

- **product_id** phải hợp lệ trong phạm vi được phép, hoặc được chấp nhận theo chính sách tham chiếu lịch sử đã công bố.
- **product_snapshot** phải được hình thành từ dữ liệu/thỏa thuận thực tế tại sự kiện xác nhận, không đơn giản lấy giá niêm yết mới nhất sau đó.
- Sau khi xác nhận, snapshot chỉ được thay đổi theo quy trình điều chỉnh được kiểm soát; nếu phải sửa, nên có dấu vết hoặc phiên bản điều chỉnh thay vì ghi đè im lặng.
- Các giá trị tiền phải khớp quy tắc tính tổng, thuế, chiết khấu và làm tròn của giao dịch.

Trong OpenAPI, có thể mô tả thêm **readOnly**, ví dụ trường **customer** hoặc **product_snapshot** không được client sửa qua endpoint cập nhật đơn hàng. Server vẫn phải thực thi quyền và quy tắc nghiệp vụ; các chú thích schema không thay thế kiểm soát cập nhật.

## 7. Các tình huống biên khi dữ liệu thay đổi

| Tình huống | Tham chiếu | Dữ liệu nhúng | Ảnh chụp lịch sử |
| --- | --- | --- | --- |
| Sản phẩm đổi tên | **product_id** giữ nguyên | Tên nhúng có thể cập nhật ở lần đọc tiếp theo | Tên tại lúc giao dịch giữ nguyên |
| Sản phẩm đổi giá | Quan hệ tới sản phẩm giữ nguyên | Giá niêm yết nhúng có thể đổi | Giá thực tế của dòng hàng cũ giữ nguyên |
| Khách hàng bị ngừng hoạt động | ID vẫn có thể được giữ cho lịch sử | Thông tin khách hàng có thể không còn được trả | Nếu nghiệp vụ cần, ảnh chụp hợp lệ vẫn theo chính sách lưu trữ |
| Quyền truy cập của client bị thu hẹp | Server phải kiểm tra khi giải tham chiếu | Không trả thêm trường ngoài quyền hiện có | Snapshot cũng phải kiểm soát quyền, không mặc nhiên được công khai |
| Dữ liệu nguồn chưa đồng bộ | ID có thể đã có nhưng phía nhận chưa giải được | Bản nhúng có thể cũ/thiếu | Ảnh chụp phải gắn với quy trình chụp xác định |
| Đơn hàng đã xác nhận được hoàn tiền | Tham chiếu vẫn chỉ tới tài nguyên gốc | Thông tin hiện hành có thể đổi | Nên ghi nhận sự kiện điều chỉnh/hoàn tiền, không tự sửa giá gốc |

### 7.1. Không tìm thấy tham chiếu khi đọc

Nếu **customer_id** tồn tại trong đơn hàng nhưng bản ghi khách hàng đã bị xóa hoặc tạm thời không truy cập được, API cần quy định hành vi. Có thể trả đơn hàng cùng **customer_id** và bỏ trường nhúng, trả **customer: null** theo schema, hoặc báo lỗi nếu dữ liệu liên quan là bắt buộc. Lựa chọn phải nhất quán và không gây rò rỉ dữ liệu. **null**, trường vắng mặt và object rỗng **{}** không mặc nhiên cùng ý nghĩa.

### 7.2. Tài nguyên liên quan chỉ có một phần dữ liệu

Một object nhúng chỉ chứa tên và ID không có nghĩa là các trường khác của tài nguyên gốc bằng null. Đặc biệt, client không nên dùng một **object nhúng thiếu trường** làm body thay thế toàn bộ tài nguyên gốc, vì có thể vô tình làm mất dữ liệu.

### 7.3. Dữ liệu tại nhiều thời điểm trong một response

Response có thể chứa **customer** gần thời điểm đọc và **product_snapshot** từ nhiều tháng trước. Điều này là hợp lệ nếu được tài liệu hóa rõ. Không nên gắn một timestamp cấp response rồi tuyên bố mọi trường đều nhất quán tại timestamp đó.

Nếu nghiệp vụ yêu cầu **ảnh chụp đồng bộ giữa nhiều tài nguyên**, hệ thống cần có ranh giới giao dịch, phiên bản đọc hoặc cơ chế nhất quán cụ thể. Với các hệ thống phân tán, lấy lần lượt dữ liệu từ nhiều service thông thường **không bảo đảm** tất cả giá trị có cùng thời điểm logic.

### 7.4. Quyền riêng tư và lưu trữ lịch sử

Snapshot giúp đối soát nhưng cũng có thể giữ thông tin cá nhân lâu hơn dự kiến. Chỉ ghi các thuộc tính thực sự cần theo nghiệp vụ, định nghĩa quyền đọc, thời hạn lưu và xử lý xóa/ẩn danh theo chính sách áp dụng. Tính “bất biến” phục vụ kế toán hay kiểm toán không đồng nghĩa với việc có thể bỏ qua nghĩa vụ bảo vệ hoặc hạn chế dữ liệu nhạy cảm.

## 8. Tác động đến độ tin cậy, hiệu năng và tiến hóa hợp đồng

### 8.1. Hiệu năng và độ tin cậy

Một response đơn hàng nhúng đầy đủ 100 sản phẩm sẽ tăng kích thước dữ liệu và có thể phát sinh nhiều truy vấn sang service sản phẩm. Thiết kế API cần cân bằng chi phí lấy dữ liệu với sự tiện lợi của client:

- **Chỉ tham chiếu:** payload nhỏ, dễ giữ nguồn sự thật; client có thể cần thêm các request và phải đối phó lỗi khi service liên quan không khả dụng.
- **Nhúng có chọn lọc:** giảm số request từ client, nhưng server chịu chi phí lấy dữ liệu và cần có chính sách cache, giới hạn mở rộng.
- **Snapshot lưu sẵn:** có thể đọc lại thông tin giao dịch mà không gọi catalog; đổi lại phát sinh chi phí lưu trữ và yêu cầu quản lý phiên bản, độ chính xác khi chụp.

Nếu cache dùng cho object nhúng, cần quy định ý nghĩa độ mới. **ETag** hoặc **Last-Modified** có thể hỗ trợ HTTP cache và truy vấn có điều kiện, nhưng không chứng minh tính đồng bộ tuyệt đối giữa các service nguồn.

### 8.2. Tiến hóa API

Chuyển một trường từ ID string sang object, hoặc từ object hiện hành sang snapshot, là **thay đổi ngữ nghĩa và cấu trúc** có thể phá vỡ client. Ví dụ:

~~~json
{"product": "prd_17"}
~~~

và

~~~json
{"product": {"id": "prd_17", "name": "Bình giữ nhiệt 500 ml"}}
~~~

không tương thích cho client đang kỳ vọng **product** luôn là string. Một cách tiến hóa rõ ràng hơn là giữ **product_id** và thêm **product_summary** hoặc **product_snapshot** với tên và ý nghĩa riêng, đồng thời làm rõ khả năng client cũ bỏ qua trường mới.

Ngay cả khi hai trường đều là object, đổi **product_snapshot.name** từ tên **tại lúc mua** sang tên **hiện tại** cũng là thay đổi hợp đồng nghiêm trọng dù JSON Schema vẫn hợp lệ. Cần kiểm tra cả **ngữ nghĩa**, không chỉ cú pháp.

## 9. Quy trình quyết định cho từng trường

Khi đề xuất thêm một quan hệ hoặc trường dữ liệu vào API, hãy lần lượt xác định:

1. **Nguồn sự thật:** hệ thống nào sở hữu giá trị; giá trị thuộc tài nguyên chính hay tài nguyên liên quan?
2. **Mục đích sử dụng:** client cần định danh để thao tác, cần thông tin để hiển thị, hay cần chứng cứ của một sự kiện quá khứ?
3. **Thời gian:** trường diễn tả trạng thái hiện tại, gần thời điểm đọc, hay tại một mốc nghiệp vụ cố định?
4. **Khả năng thay đổi:** trường nào được cập nhật, ai được cập nhật, điều gì xảy ra khi tài nguyên nguồn bị đổi/xóa?
5. **Chi phí và quyền:** số request, kích thước response, giới hạn nhúng, quyền truy cập và thời hạn giữ dữ liệu.
6. **Hợp đồng:** tên trường, kiểu dữ liệu, nullability, định dạng thời gian, đơn vị tiền và các quy tắc cần xác thực.
7. **Kiểm thử:** thử đổi tên/giá hiện hành, mất tham chiếu, quyền truy cập thay đổi, cache cũ, chụp muộn và sửa giao dịch.

### Tình huống vận dụng

Hệ thống kế toán nhận đơn hàng từ API bán hàng. Kế toán cần hiển thị **tên khách hàng hiện tại**, đồng thời phải in lại hóa đơn với **tên hàng, đơn giá và địa chỉ lập hóa đơn đúng tại lúc giao dịch** sau nhiều năm. Một số sản phẩm có thể bị xóa khỏi catalog.

Hãy thiết kế các trường cho đơn hàng và trả lời:

- Thông tin nào nên là **tham chiếu**, thông tin nào nên **nhúng để đọc**, thông tin nào phải **lưu snapshot**?
- Khi tên khách hàng hoặc giá catalog thay đổi, trường nào trên hóa đơn cũ được phép thay đổi?
- Snapshot cần gắn với mốc nào? Hệ thống sẽ xử lý ra sao nếu bản ghi catalog bị xóa hoặc không còn cho phép truy cập?
- Bạn sẽ kiểm thử trường hợp biên nào để chứng minh dữ liệu lịch sử không bị thay đổi ngoài ý muốn?

**Gợi ý:** có thể dùng **customer_id** làm tham chiếu, một **customer_summary** nhúng để hiển thị thông tin hiện hành và **billing_snapshot** chứa thông tin lập hóa đơn tại thời điểm xác nhận. Dòng hàng giữ **product_id** để truy vết và **product_snapshot** để lưu tên, giá, thuế hoặc chiết khấu áp dụng. Hợp đồng phải chỉ rõ timestamp và phạm vi bất biến của từng snapshot.

**Điểm cần ghi nhớ:** Tham chiếu trả lời **“đối tượng nào?”**, dữ liệu nhúng trả lời **“cần biết gì cùng lúc khi đọc?”**, còn snapshot trả lời **“giá trị nào đã được ghi nhận tại thời điểm nào?”**. Một API tích hợp đáng tin cậy phải định nghĩa được cả ba, nhất là khi dữ liệu nguồn thay đổi theo thời gian.
