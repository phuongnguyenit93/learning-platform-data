# Kiểm tra chuỗi thao tác trên đối tượng có trạng thái

Nhiều đối tượng trong phần mềm không xử lý mỗi yêu cầu như một phép tính độc lập. Kết quả của thao tác hiện tại phụ thuộc vào những gì đã xảy ra trước đó. Một giỏ hàng có thể được thêm sản phẩm, thay đổi số lượng, áp dụng ưu đãi, xóa mặt hàng rồi thanh toán. Một phiên làm việc có thể được khởi tạo, xác thực, gia hạn và kết thúc. Một quy trình phê duyệt có thể chuyển qua nhiều trạng thái và chỉ cho phép một số hành động tại từng thời điểm.

Kiểm thử một thao tác riêng lẻ không đủ để chứng minh đối tượng hoạt động đúng qua nhiều bước. Lỗi có thể chỉ xuất hiện sau chuỗi thao tác dài: dữ liệu cũ còn sót sau khi đặt lại, một thao tác bị từ chối nhưng vẫn làm thay đổi trạng thái, một lệnh lặp tạo bản ghi trùng hoặc một chuyển tiếp sai khiến các thao tác tiếp theo hoạt động không đúng.

**Kiểm thử dựa thuộc tính cho đối tượng có trạng thái** (stateful property-based testing) tạo và thực thi chuỗi lệnh trên một đối tượng, đồng thời so sánh hành vi thực tế với các thuộc tính hoặc mô hình tham chiếu. Thay vì chỉ viết từng ví dụ cố định, nhóm xác định các quy tắc luôn phải đúng, các lệnh có thể thực hiện và điều kiện áp dụng của từng lệnh. Công cụ sau đó sinh nhiều chuỗi thao tác và dữ liệu để tìm vi phạm.

Sau bài học, người học có thể:

- Phân biệt kiểm thử thuộc tính cho hàm thuần với kiểm thử chuỗi thao tác có trạng thái.
- Xây dựng mô hình tham chiếu đơn giản cho đối tượng và vòng đời của nó.
- Xác định lệnh, tiền điều kiện, hậu điều kiện và bất biến.
- Sinh chuỗi lệnh hợp lệ theo trạng thái hiện tại và kiểm tra các lệnh không hợp lệ riêng biệt.
- So sánh trạng thái thực tế với mô hình sau từng thao tác.
- Sử dụng shrinking để rút gọn chuỗi gây lỗi và tái hiện lỗi bằng seed cùng dữ liệu xác định.
- Thiết kế độ bao phủ cho trạng thái, chuyển tiếp, chuỗi chuyển tiếp và rủi ro.
- Nhận biết giới hạn của mô hình, tính bất định, dữ liệu dùng chung và kiểm thử đồng thời.

## 1. Vì sao cần kiểm thử chuỗi thao tác?

Một đối tượng có trạng thái giữ dữ liệu hoặc ngữ cảnh giữa các lần gọi. Vì vậy, hành vi không chỉ phụ thuộc vào tham số hiện tại mà còn phụ thuộc trạng thái đã được tạo bởi các thao tác trước.

Ví dụ với giỏ hàng:

1. Tạo giỏ hàng mới.
2. Thêm sản phẩm A với số lượng 2.
3. Thay số lượng A thành 4.
4. Xóa sản phẩm A.
5. Thêm sản phẩm B.
6. Thanh toán.

Kết quả thanh toán phụ thuộc vào toàn bộ chuỗi, không chỉ lệnh `checkout`. Nếu thao tác xóa không loại bỏ dữ liệu dòng hàng, hoặc tổng tiền chưa được tính lại, lỗi chỉ xuất hiện sau một số bước nhất định.

### 1.1. Kiểm thử một thao tác và kiểm thử chuỗi

| Cách kiểm thử | Phạm vi | Ví dụ | Rủi ro dễ bỏ sót |
|---|---|---|---|
| Một thao tác độc lập | Một lời gọi với trạng thái thiết lập cố định | Thêm A vào giỏ rỗng | Lỗi chỉ xuất hiện sau khi thêm, sửa, xóa liên tiếp |
| Chuỗi thao tác cố định | Một trình tự đã chọn trước | Thêm A → đổi số lượng → xóa A | Các chuỗi khác hoặc thứ tự khác |
| Stateful property-based | Nhiều chuỗi và tham số được sinh tự động | Sinh add/remove/change/clear/checkout theo trạng thái | Phụ thuộc chất lượng mô hình, generator và thuộc tính |

Kiểm thử chuỗi cố định vẫn cần thiết cho kịch bản quan trọng đã biết. Stateful property-based testing bổ sung khả năng khám phá nhiều tổ hợp trình tự và dữ liệu mà người viết test khó liệt kê hết.

### 1.2. Các lỗi thường phụ thuộc lịch sử

- Một thao tác cập nhật nhưng không làm mới tổng hoặc trạng thái dẫn xuất.
- Lệnh bị từ chối nhưng vẫn thay đổi một phần dữ liệu.
- Lệnh lặp tạo bản ghi hoặc giao dịch trùng.
- Reset không xóa dữ liệu của chu kỳ trước.
- Một đối tượng đã kết thúc vẫn nhận lệnh mới.
- Một lần thử thất bại làm tài nguyên hoặc cờ trạng thái bị giữ lại.
- Callback cũ ghi đè dữ liệu mới.
- Một tổ hợp lệnh hợp lệ riêng lẻ tạo ra trạng thái không thể phục hồi.

## 2. Phân biệt kiểm thử thuộc tính tĩnh và kiểm thử có trạng thái

Kiểm thử dựa thuộc tính (property-based testing, PBT) sinh nhiều đầu vào và kiểm tra một thuộc tính tổng quát. Với hàm thuần, mỗi lần gọi thường độc lập:

```text
input -> function -> output -> check property
```

Ví dụ, với hàm sắp xếp, thuộc tính có thể là kết quả được sắp tăng dần và chứa đúng các phần tử đầu vào.

Với đối tượng có trạng thái, đầu vào không chỉ là một giá trị mà là **một chuỗi lệnh**. Mỗi lệnh thay đổi trạng thái, và lệnh tiếp theo được chọn dựa trên trạng thái hiện tại:

```text
initial state
  -> command 1 -> state 1
  -> command 2 -> state 2
  -> command 3 -> state 3
  -> ...
  -> check invariants and properties
```

### 2.1. Những thành phần cần có

| Thành phần | Ý nghĩa | Ví dụ giỏ hàng |
|---|---|---|
| System Under Test (SUT) | Đối tượng hoặc dịch vụ thực được kiểm thử | `ShoppingCart` |
| Model (mô hình tham chiếu) | Biểu diễn đơn giản để dự đoán trạng thái/kết quả | Map sản phẩm → số lượng và giá |
| Command (lệnh) | Một thao tác có thể thực hiện trên SUT | `AddItem`, `RemoveItem`, `Checkout` |
| Precondition | Điều kiện để lệnh được sinh hoặc được phép thực hiện | Giỏ chưa thanh toán và sản phẩm còn bán |
| Postcondition | Điều phải đúng sau lệnh | Số lượng sản phẩm tăng đúng |
| Invariant | Quy tắc luôn đúng ở mọi trạng thái hợp lệ | Số lượng trong giỏ luôn dương |
| Generator | Cách sinh lệnh và tham số | Sinh mã sản phẩm, số lượng, giá |
| Shrinking | Rút gọn dữ liệu/chuỗi gây lỗi | Bỏ bớt lệnh không cần thiết |

Mô hình không nên sao chép nguyên xi mã triển khai. Nó cần đủ đơn giản và độc lập để làm oracle; nếu mô hình dùng cùng thuật toán sai với SUT, cả hai có thể cùng cho kết quả sai.

## 3. Xây dựng mô hình trạng thái cho đối tượng

Trước khi sinh lệnh, cần xác định đối tượng có những trạng thái nào và dữ liệu nào được giữ trong từng trạng thái.

### 3.1. Ví dụ giỏ hàng

Giả sử giỏ hàng có hai trạng thái:

- `OPEN`: có thể thêm, sửa, xóa mặt hàng hoặc thanh toán.
- `CHECKED_OUT`: đã thanh toán; không cho phép thay đổi giỏ hàng.

Trạng thái mô hình gồm:

```text
CartModel = {
  status: OPEN | CHECKED_OUT,
  items: Map<productId, { quantity, unitPrice }>,
  orderId: optional identifier,
  finalTotal: optional amount
}
```

Giả định nghiệp vụ của ví dụ:

1. Giỏ mới bắt đầu ở `OPEN` và không có mặt hàng.
2. Mỗi sản phẩm có mã, giá và số lượng tồn đã được fixture xác định.
3. Số lượng trong giỏ phải là số nguyên từ 1 đến lượng tồn.
4. Thêm một sản phẩm đã có trong giỏ sẽ cộng số lượng nếu tổng mới không vượt tồn kho.
5. Xóa sản phẩm chỉ hợp lệ khi sản phẩm đang có trong giỏ.
6. Giỏ rỗng không thể thanh toán.
7. Thanh toán thành công tạo đúng một đơn hàng và chuyển giỏ sang `CHECKED_OUT`.
8. Sau khi thanh toán, mọi lệnh thay đổi giỏ đều bị từ chối và không làm thay đổi đơn hàng.

Đây là mô hình minh họa. Sản phẩm thực tế có thể cho phép giỏ hàng chứa sản phẩm hết hàng, giữ giá tại thời điểm thêm, thay đổi tồn kho, áp dụng ưu đãi hoặc mở lại giỏ. Các quy tắc đó phải được xác nhận và đưa vào model trước khi dùng test làm tiêu chí nghiệm thu.

### 3.2. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> OPEN: add / remove / change quantity / clear
    OPEN --> CHECKED_OUT: checkout khi giỏ không rỗng
    OPEN --> OPEN: checkout giỏ rỗng bị từ chối
    CHECKED_OUT --> CHECKED_OUT: lệnh thay đổi bị từ chối
    CHECKED_OUT --> [*]
```

Sơ đồ này mô tả trạng thái nghiệp vụ của giỏ. Mỗi lệnh còn có các điều kiện dữ liệu riêng; ví dụ `add` chỉ thành công nếu sản phẩm tồn tại, đang bán và còn đủ hàng.

### 3.3. Xác định dữ liệu mô hình và dữ liệu SUT

Mô hình có thể lưu một Map đơn giản để tính số lượng và tổng tiền. SUT có thể dùng cơ sở dữ liệu, cache, event hoặc nhiều lớp dịch vụ. Không cần làm model phức tạp giống triển khai; điều quan trọng là hai bên có thể được so sánh qua giao diện quan sát được.

| Thuộc tính | Mô hình | SUT |
|---|---|---|
| Trạng thái | Enum trong bộ nhớ | Trạng thái đối tượng hoặc bản ghi |
| Mặt hàng | Map đơn giản | Bảng dòng hàng hoặc aggregate |
| Tổng tiền | Tính từ giá và số lượng | Giá trị tính toán/lưu trữ của ứng dụng |
| Đơn hàng | Cờ và ID giả lập | Bản ghi đơn hàng thật trong môi trường test |
| Lịch sử lệnh | Có thể lưu danh sách nhỏ | Log hoặc lịch sử sự kiện nếu cần |

## 4. Mô tả lệnh bằng tiền điều kiện và hậu điều kiện

Mỗi lệnh cần định nghĩa rõ khi nào có thể thực hiện, tác động nào xảy ra và cách xác minh kết quả.

### 4.1. Bảng lệnh mẫu

| Lệnh | Tiền điều kiện | Hành vi mong đợi | Hậu điều kiện chính |
|---|---|---|---|
| `AddItem(product, qty)` | Giỏ `OPEN`; sản phẩm tồn tại; `qty > 0`; tổng số lượng không vượt tồn | Thêm hoặc tăng số lượng | Số lượng mới bằng số cũ cộng `qty`; tổng được tính lại |
| `RemoveItem(product)` | Giỏ `OPEN`; sản phẩm có trong giỏ | Xóa dòng hàng | Sản phẩm không còn trong giỏ; tổng được tính lại |
| `SetQuantity(product, qty)` | Giỏ `OPEN`; sản phẩm có trong giỏ; `1 <= qty <= stock` | Đặt số lượng mới | Số lượng bằng `qty`; tổng được tính lại |
| `Clear()` | Giỏ `OPEN` | Xóa toàn bộ mặt hàng | Giỏ rỗng; tổng bằng 0 |
| `Checkout()` | Giỏ `OPEN`; có ít nhất một mặt hàng; tồn kho còn đủ | Tạo đơn hàng | Đúng một đơn được tạo; giỏ chuyển `CHECKED_OUT`; tổng đơn đúng |

### 4.2. Tiền điều kiện điều khiển việc sinh lệnh

Trong kiểm thử chuỗi hợp lệ, generator chỉ chọn lệnh khi tiền điều kiện của lệnh đó đúng theo model. Ví dụ:

- `RemoveItem` chỉ được sinh nếu model có ít nhất một sản phẩm.
- `SetQuantity` chỉ được sinh với sản phẩm đã có trong model.
- `Checkout` chỉ được sinh khi giỏ `OPEN` và không rỗng.
- Sau `CHECKED_OUT`, generator không sinh lệnh thay đổi giỏ hợp lệ nữa.

Tiền điều kiện giúp sinh chuỗi có ý nghĩa và tránh phần lớn lần chạy bị dừng ngay vì lệnh không áp dụng. Tuy nhiên, chúng không thay thế kiểm thử lệnh không hợp lệ. Các lệnh như xóa sản phẩm không tồn tại hoặc thêm số lượng vượt tồn cần được kiểm tra riêng để xác minh hệ thống từ chối an toàn.

### 4.3. Hậu điều kiện phải kiểm tra trên SUT

Sau khi thực thi một lệnh, không chỉ cập nhật model. Hãy đọc trạng thái SUT và so sánh:

- Trạng thái giỏ.
- Danh sách sản phẩm và số lượng.
- Giá hoặc giá snapshot theo hợp đồng.
- Tổng tiền.
- Đơn hàng và định danh giao dịch nếu đã thanh toán.
- Tác động phụ như bản ghi, sự kiện hoặc thay đổi tồn kho.

Nếu chỉ so sánh ở cuối chuỗi, một lệnh sai có thể bị lệnh sau che khuất. Nên kiểm tra bất biến và các thuộc tính quan trọng sau từng lệnh.

## 5. Xác định bất biến và thuộc tính

Bất biến (invariant) là quy tắc phải đúng trong mọi trạng thái hợp lệ. Thuộc tính theo lệnh mô tả điều phải đúng sau một thao tác cụ thể. Cả hai là oracle để kiểm tra chuỗi.

### 5.1. Bất biến của giỏ hàng

Với mô hình minh họa:

1. Mọi số lượng mặt hàng trong giỏ đều là số nguyên dương.
2. Số lượng mỗi sản phẩm không vượt tồn kho cho phép theo fixture.
3. Tổng tiền bằng tổng `quantity × unitPrice` của các dòng hàng.
4. Giỏ `OPEN` không có đơn hàng đã thanh toán.
5. Giỏ `CHECKED_OUT` có đúng một đơn hàng liên kết.
6. Giỏ `CHECKED_OUT` không thay đổi mặt hàng hoặc tổng tiền sau đó.
7. Không có mã sản phẩm trùng dòng nếu model quy định mỗi sản phẩm chỉ có một dòng.
8. Thao tác bị từ chối không làm thay đổi trạng thái hoặc dữ liệu nghiệp vụ.

### 5.2. Thuộc tính theo lệnh

| Lệnh | Thuộc tính cần kiểm tra |
|---|---|
| AddItem | Tổng số lượng tăng đúng; không vượt tồn; tổng tiền cập nhật đúng |
| RemoveItem | Dòng hàng bị loại; các dòng còn lại không thay đổi; tổng tiền giảm đúng |
| SetQuantity | Chỉ số lượng của sản phẩm mục tiêu thay đổi; tổng được tính lại |
| Clear | Không còn dòng hàng; tổng bằng 0; trạng thái vẫn `OPEN` |
| Checkout | Đơn hàng chứa đúng snapshot mặt hàng; tổng đúng; chỉ tạo một đơn |

### 5.3. Thuộc tính về tính bất biến khi bị từ chối

Đối với lệnh không hợp lệ, một thuộc tính quan trọng là **từ chối không gây thay đổi**:

```text
state_before = observe(SUT)
result = execute(invalid_command)
state_after = observe(SUT)

assert result is rejected
assert state_after == state_before
```

Trong hệ thống có log hoặc bộ đếm bảo mật, có thể cho phép một số dữ liệu kiểm toán thay đổi. Khi đó, xác định rõ phần trạng thái nghiệp vụ nào phải giữ nguyên và phần quan sát nào được phép thay đổi.

## 6. Sinh chuỗi lệnh theo trạng thái

Generator của stateful PBT không chỉ sinh tham số độc lập. Nó cần phối hợp trạng thái model, tiền điều kiện và tập lệnh khả dụng để tạo chuỗi có thể thực thi.

### 6.1. Quy trình sinh và chạy

```mermaid
flowchart TD
    A[Khởi tạo SUT và model] --> B[Sinh một lệnh cùng tham số]
    B --> C{Tiền điều kiện đúng?}
    C -->|Không| B
    C -->|Có| D[Thực thi lệnh trên SUT]
    D --> E[Cập nhật model theo quy tắc độc lập]
    E --> F[So sánh hậu điều kiện và bất biến]
    F --> G{Còn bước trong chuỗi?}
    G -->|Có| B
    G -->|Không| H[Hoàn tất lần chạy]
```

Một số framework sinh trực tiếp từ các lệnh có tiền điều kiện; một số framework sinh danh sách command rồi lọc hoặc thực thi theo model. Dù dùng công cụ nào, cần bảo đảm lệnh được đánh giá theo trạng thái hiện tại và model được cập nhật đúng thứ tự.

### 6.2. Độ dài chuỗi

Chuỗi quá ngắn chỉ kiểm tra thao tác cơ bản; chuỗi quá dài có thể làm thời gian chạy tăng và lỗi khó đọc. Có thể dùng nhiều mức:

- Chuỗi ngắn: 1–5 lệnh để tìm lỗi chuyển tiếp cơ bản.
- Chuỗi vừa: 6–20 lệnh để khám phá cập nhật, xóa, thêm lại và thanh toán.
- Chuỗi dài: nhiều lệnh để tìm lỗi tích lũy, rò rỉ trạng thái hoặc sai lệch sau lặp.

Đây là gợi ý khởi đầu, không phải ngưỡng bắt buộc. Chọn độ dài theo số trạng thái, độ phức tạp, chi phí reset và rủi ro.

### 6.3. Phân phối lệnh

Nếu generator chọn lệnh đồng đều, một số trạng thái hoặc lệnh hiếm có thể ít xuất hiện. Hãy cân nhắc:

- Tăng xác suất cho `Clear`, `Checkout` hoặc thao tác kết thúc để kiểm tra chuyển trạng thái.
- Sinh nhiều lần thêm/xóa cùng một sản phẩm.
- Ưu tiên số lượng gần tồn kho hoặc biên tối đa.
- Sinh chuỗi có nhiều lần thay đổi cùng một trường.
- Bảo đảm có chuỗi đi tới trạng thái cuối và có chuỗi không đi tới trạng thái cuối.

Không chỉ dựa vào phân phối ngẫu nhiên; hãy đo xem generator thực sự tạo ra những trạng thái và chuyển tiếp nào.

## 7. Ví dụ chuỗi thao tác và trạng thái kỳ vọng

Giả sử danh mục test có:

| Sản phẩm | Giá đơn vị | Tồn kho |
|---|---:|---:|
| A | 100.000 | 5 |
| B | 50.000 | 3 |

Chuỗi sau được sinh hoặc viết làm ví dụ minh họa:

| Bước | Lệnh | Trạng thái model sau lệnh | Tổng tiền |
|---:|---|---|---:|
| 0 | Khởi tạo | `OPEN`, rỗng | 0 |
| 1 | `AddItem(A, 2)` | A: 2 | 200.000 |
| 2 | `AddItem(B, 1)` | A: 2, B: 1 | 250.000 |
| 3 | `SetQuantity(A, 3)` | A: 3, B: 1 | 350.000 |
| 4 | `RemoveItem(B)` | A: 3 | 300.000 |
| 5 | `Checkout()` | `CHECKED_OUT`, đơn gồm A: 3 | 300.000 |

Sau mỗi bước, kiểm tra trạng thái SUT so với model. Sau bước 5, thử thêm một lệnh thay đổi như `AddItem(B, 1)` trong bộ test âm tính: hệ thống phải từ chối và đơn hàng đã tạo vẫn giữ nguyên.

### 7.1. Một số chuỗi ngắn quan trọng

| Chuỗi | Mục tiêu |
|---|---|
| Add A → Remove A | Xác minh thêm rồi xóa trả giỏ về rỗng |
| Add A → Set A quantity → Remove A | Xác minh các definition/use của số lượng và xóa |
| Add A → Clear | Xác minh clear xóa toàn bộ dòng hàng và tổng |
| Clear → Add A | Xác minh giỏ vẫn có thể sử dụng sau khi xóa sạch |
| Add A → Checkout → Add B | Xác minh lệnh sau thanh toán bị từ chối |
| Add A → Checkout → Checkout | Xác minh không tạo đơn trùng khi thanh toán lặp |
| Add A vượt tồn | Xác minh từ chối và giữ nguyên trạng thái |

Các chuỗi cố định này nên được giữ làm regression tests nếu từng phát hiện lỗi. Stateful PBT có thể tiếp tục tìm các chuỗi dài hơn hoặc kết hợp tham số khác.

## 8. Mô hình tham chiếu và cách tránh lỗi chung

Model là oracle để dự đoán hành vi. Nếu model quá giống SUT, hai bên có thể cùng chứa một lỗi và test không phát hiện được.

### 8.1. Giữ model đơn giản và độc lập

Ví dụ, SUT có thể lưu giỏ trong cơ sở dữ liệu và cập nhật tổng qua nhiều service. Model chỉ cần:

```text
model.items[productId].quantity
model.items[productId].unitPrice
model.status
model.order
```

Tổng tiền được tính trực tiếp bằng phép cộng các dòng hàng trong model, không gọi hàm tính tổng của SUT để tạo expected result.

### 8.2. Dựa trên hợp đồng đã xác nhận

Model phải phản ánh yêu cầu và quy tắc được xác nhận. Không dùng hành vi hiện tại của SUT làm định nghĩa cho expected result. Nếu quy tắc chưa rõ, ghi giả định và yêu cầu xác nhận trước khi dùng model làm oracle nghiệm thu.

### 8.3. So sánh qua giao diện quan sát được

Không cần truy cập trực tiếp mọi biến nội bộ của SUT. Hãy kiểm tra qua API, public methods, trạng thái trả về, dữ liệu test có thể đọc và các sự kiện được công bố. Nếu cần kiểm tra DB, dùng nguồn quan sát được phép trong môi trường test.

### 8.4. Kiểm tra model bằng ví dụ cố định

Trước khi dùng generator lớn, hãy viết vài test xác định cho model và đối chiếu với quy tắc đã hiểu. Một model sai sẽ tạo ra rất nhiều kết luận sai một cách nhất quán.

## 9. Kiểm thử lệnh không hợp lệ riêng với chuỗi hợp lệ

Generator chuỗi hợp lệ thường chỉ chọn lệnh khi precondition đúng. Điều này giúp đi sâu vào các trạng thái có ý nghĩa, nhưng có thể bỏ qua cách hệ thống xử lý yêu cầu sai.

Hãy thiết kế thêm các test âm tính:

- Xóa sản phẩm không có trong giỏ.
- Đặt số lượng bằng 0 hoặc số âm.
- Thêm số lượng vượt tồn.
- Thanh toán giỏ rỗng.
- Thanh toán lần thứ hai.
- Thay đổi giỏ sau khi đã thanh toán.
- Gọi lệnh khi đối tượng đã bị đóng hoặc không còn hợp lệ.

Với mỗi lệnh không hợp lệ, kiểm tra:

1. Kết quả bị từ chối theo hợp đồng.
2. Trạng thái và dữ liệu nghiệp vụ giữ nguyên.
3. Không có tác động phụ như tạo đơn, trừ tiền hoặc thay đổi tồn kho.
4. Lý do từ chối đủ rõ và không làm lộ thông tin nội bộ.

Nếu một lệnh được thiết kế idempotent, chẳng hạn gửi lại cùng yêu cầu checkout với cùng idempotency key, expected result có thể là trả lại kết quả cũ mà không tạo đơn mới. Hãy mô hình hóa quy tắc này riêng; không nhầm với việc cho phép checkout lần hai bằng một yêu cầu mới.

## 10. Shrinking: rút gọn chuỗi gây lỗi

Một lợi ích lớn của PBT là công cụ có thể rút gọn đầu vào thất bại. Với kiểm thử có trạng thái, đầu vào thất bại là chuỗi lệnh cùng tham số, nên shrinking cần tìm một chuỗi ngắn hơn vẫn tái hiện lỗi.

Ví dụ generator tìm thấy lỗi sau chuỗi:

```text
AddItem(A, 1)
SetQuantity(A, 4)
AddItem(B, 2)
RemoveItem(B)
SetQuantity(A, 5)
Clear()
AddItem(A, 3)
Checkout()
Checkout()
```

Sau shrinking, lỗi có thể được rút gọn thành:

```text
AddItem(A, 1)
Checkout()
Checkout()
```

Chuỗi ngắn cho thấy vấn đề có thể nằm ở checkout lặp. Đây chỉ là ví dụ minh họa; công cụ có thể không tìm được chuỗi tối thiểu tuyệt đối và việc rút gọn phải giữ các điều kiện cần thiết để lệnh còn hợp lệ.

### 10.1. Shrinking có thể rút gọn điều gì?

- Số lượng lệnh trong chuỗi.
- Giá trị tham số như số lượng, giá, ID hoặc chuỗi.
- Số phần tử trong dữ liệu khởi tạo.
- Độ dài chuỗi văn bản hoặc kích thước payload.
- Các lựa chọn cấu hình không cần thiết.

### 10.2. Vì sao chuỗi rút gọn hữu ích?

- Dễ đọc và hiểu nguyên nhân hơn.
- Dễ tái tạo thủ công.
- Dễ chuyển thành regression test cố định.
- Giúp xác định tiền điều kiện tối thiểu để lỗi xảy ra.
- Giảm nhiễu từ các lệnh không liên quan.

### 10.3. Không coi chuỗi rút gọn là lời giải thích nguyên nhân

Shrinking chỉ tìm đầu vào nhỏ hơn vẫn làm test thất bại. Nó không chứng minh lệnh cuối cùng là nguyên nhân duy nhất. Cần phân tích trạng thái sau từng bước và thử các biến thể để xác định nguyên nhân.

## 11. Tái lập lỗi bằng seed, dữ liệu và môi trường

Một lỗi do sinh ngẫu nhiên chỉ hữu ích nếu nhóm có thể chạy lại.

Khi test thất bại, lưu:

- Seed hoặc thông tin replay do framework cung cấp.
- Phiên bản framework và cấu hình generator.
- Chuỗi lệnh đã rút gọn, gồm tham số từng lệnh.
- Trạng thái dữ liệu ban đầu và fixture.
- Phiên bản SUT, build/commit và môi trường.
- Thời gian, múi giờ hoặc clock giả lập nếu có liên quan.
- ID dữ liệu, request, transaction hoặc correlation ID cần thiết.
- Kết quả mong đợi, kết quả thực tế và bước đầu tiên sai lệch.

Không chỉ lưu seed nếu generator phụ thuộc vào thứ tự dữ liệu, phiên bản thư viện hoặc nguồn ngẫu nhiên khác. Một bản replay rõ ràng nên có cả chuỗi lệnh cụ thể để tái tạo ngay cả khi thuật toán sinh thay đổi.

### 11.1. Phân biệt lỗi không ổn định và lỗi không tái lập

Nếu cùng seed nhưng kết quả khác nhau, kiểm tra các nguồn bất định:

- Thời gian thực hoặc timeout.
- Thứ tự thực thi bất đồng bộ.
- Dữ liệu dùng chung giữa các test.
- Dịch vụ ngoài thay đổi.
- ID hoặc dữ liệu phụ thuộc trạng thái môi trường.
- Test chạy song song và tranh chấp tài nguyên.

Đừng kết luận lỗi đã biến mất chỉ vì một lần replay không tái hiện. Ghi lại điều kiện chạy và mức độ lặp lại.

## 12. Ví dụ mã với stateful property-based testing

Ví dụ dưới đây dùng Python và Hypothesis RuleBasedStateMachine để minh họa cấu trúc. API cụ thể có thể thay đổi theo phiên bản thư viện; khi áp dụng, đối chiếu tài liệu phiên bản dự án đang dùng.

```python
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    rule,
    precondition,
    invariant,
)


class CartMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.sut = ShoppingCart()  # đối tượng thực trong môi trường test
        self.model_items = {}      # product_id -> (quantity, unit_price)
        self.status = "OPEN"

    @precondition(lambda self: self.status == "OPEN")
    @rule(product_id=st.sampled_from(["A", "B"]),
          quantity=st.integers(min_value=1, max_value=3))
    def add_item(self, product_id, quantity):
        old_quantity = self.model_items.get(product_id, (0, PRICE[product_id]))[0]
        self.sut.add_item(product_id, quantity)
        self.model_items[product_id] = (
            old_quantity + quantity,
            PRICE[product_id],
        )

    @precondition(lambda self: self.status == "OPEN" and bool(self.model_items))
    @rule()
    def clear(self):
        self.sut.clear()
        self.model_items.clear()

    @precondition(lambda self: self.status == "OPEN" and bool(self.model_items))
    @rule()
    def checkout(self):
        expected_total = sum(
            quantity * unit_price
            for quantity, unit_price in self.model_items.values()
        )
        result = self.sut.checkout()
        assert result.total == expected_total
        self.status = "CHECKED_OUT"

    @invariant()
    def sut_matches_model(self):
        actual = self.sut.snapshot()
        assert actual.status == self.status
        assert actual.items == self.model_items
        assert actual.total == sum(
            quantity * unit_price
            for quantity, unit_price in self.model_items.values()
        )


TestCart = CartMachine.TestCase
```

Đây là ví dụ cấu trúc cần điều chỉnh theo API của SUT và fixture thực tế. `@precondition` đặt phía trên `@rule` để chỉ đăng ký lệnh khi trạng thái hiện tại cho phép. Trong một triển khai hoàn chỉnh, cần thêm lệnh `remove_item` và `set_quantity`, kiểm tra tồn kho bằng model, xác minh đơn hàng sau checkout, và bảo đảm mọi lệnh bị từ chối không làm thay đổi trạng thái. Nếu model chỉ cập nhật sau khi SUT thành công, cần xử lý rõ kết quả lỗi để tránh model và SUT mất đồng bộ. Ví dụ này giả định `add_item` nhận mọi số lượng dương; nếu có giới hạn tồn kho, hãy bổ sung điều kiện và test âm tính tương ứng.

### 12.1. Đọc cấu trúc ví dụ

- `CartMachine` là state machine được framework điều khiển.
- `self.sut` là đối tượng thực.
- `self.model_items` và `self.status` là trạng thái tham chiếu độc lập.
- `@rule` khai báo thao tác và chiến lược sinh tham số.
- `@precondition` giới hạn trạng thái mà lệnh có thể chạy.
- `@invariant` kiểm tra quy tắc sau các bước trong chuỗi.
- Framework tạo nhiều chuỗi, phát hiện lỗi và cố gắng rút gọn chuỗi gây lỗi.

Trong code thực tế, `PRICE`, `STOCK` và `ShoppingCart` là fixture/đối tượng do dự án cung cấp. Cần bảo đảm fixture của SUT và model dùng cùng dữ liệu đầu vào nhưng tính expected result bằng logic độc lập.

## 13. Kiểm soát trạng thái khởi tạo và dọn dẹp

Stateful test dễ bị nhiễm trạng thái từ lần chạy trước. Nếu mỗi chuỗi không bắt đầu từ trạng thái xác định, lỗi có thể phụ thuộc vào thứ tự chạy và khó tái lập.

### 13.1. Khởi tạo độc lập cho mỗi chuỗi

Thông thường, mỗi lần thử chuỗi cần:

1. Tạo đối tượng hoặc phiên mới.
2. Chuẩn bị fixture và dữ liệu tham chiếu.
3. Khởi tạo model về cùng trạng thái ban đầu.
4. Chạy chuỗi lệnh.
5. Thu thập bằng chứng và dọn dữ liệu.

Nếu mục tiêu là kiểm tra khả năng reset hoặc tái sử dụng cùng đối tượng, không tạo đối tượng mới giữa các chu kỳ trong một chuỗi. Hãy thể hiện thao tác reset như một command của state machine.

### 13.2. Dọn dẹp sau khi chuỗi thất bại

Test có thể dừng giữa chừng do assertion hoặc exception. Teardown cần:

- Đóng kết nối và tài nguyên được mở.
- Xóa fixture hoặc đánh dấu dữ liệu test để dọn sau.
- Hủy tác vụ còn chạy nếu hợp đồng cho phép.
- Giữ bằng chứng cần thiết trước khi xóa dữ liệu.
- Không làm ảnh hưởng tài khoản hoặc dữ liệu của test khác.

Không nên xóa bằng chứng ngay khi test thất bại; cần lưu thông tin replay và trạng thái liên quan trước khi dọn.

### 13.3. Tránh chia sẻ trạng thái giữa các worker/test

Không dùng cùng một giỏ hàng, tài khoản hoặc ID cố định cho nhiều chuỗi chạy song song nếu chúng có thể ghi đè nhau. Dùng ID riêng cho từng lần chạy hoặc tuần tự hóa nhóm test có tài nguyên toàn cục.

## 14. Kiểm thử bất đồng bộ và đồng thời

Chuỗi lệnh tuần tự giúp kiểm tra lịch sử thao tác, nhưng không tự bao phủ mọi cách các tác vụ đồng thời xen kẽ.

Ví dụ hai lệnh cùng cập nhật một giỏ hoặc hai yêu cầu checkout cùng lúc có thể tạo race condition. Một generator tuần tự chỉ chạy A rồi B sẽ không nhất thiết phát hiện lỗi khi A và B thực sự chạy đồng thời.

Với hệ thống bất đồng bộ:

- Dùng clock giả lập hoặc điều khiển scheduler nếu có thể.
- Chờ điều kiện hoàn tất quan sát được, tránh delay cố định tùy tiện.
- Ghi thứ tự gửi, nhận, commit và callback.
- Kiểm tra idempotency và xử lý retry.
- Xác minh một tài nguyên không bị cập nhật bởi callback lỗi thời.

Với đồng thời, cần bổ sung test interleaving hoặc concurrency testing riêng. Có thể sinh các lịch xen kẽ thao tác và kiểm tra bất biến như “không có hai đơn hàng thành công cho cùng một yêu cầu thanh toán”. Xác định rõ mô hình nhất quán mà hệ thống cam kết.

## 15. Độ bao phủ cho chuỗi thao tác

Độ bao phủ không chỉ là số lượng chuỗi đã chạy. Cần xem generator đã đi qua những trạng thái, lệnh và tương tác nào.

| Tiêu chí | Câu hỏi | Ví dụ |
|---|---|---|
| State coverage | Mọi trạng thái quan trọng đã đạt tới chưa? | `OPEN`, `CHECKED_OUT` |
| Command coverage | Mọi lệnh có thể áp dụng đã được chạy chưa? | Add, remove, set quantity, clear, checkout |
| Transition coverage | Mọi chuyển tiếp quan trọng đã được thử chưa? | `OPEN → CHECKED_OUT` |
| Transition-pair coverage | Các cặp chuyển tiếp liên tiếp đã được thử chưa? | Add → Remove; Clear → Add |
| Sequence coverage theo rủi ro | Các chuỗi quan trọng đã được giữ lại chưa? | Add → Checkout → Checkout |
| Data coverage | Các giá trị biên và lớp dữ liệu đã xuất hiện chưa? | Số lượng 1, tồn kho tối đa, giỏ rỗng |
| Invalid-command coverage | Lệnh sai trạng thái hoặc sai tham số đã bị từ chối đúng chưa? | Checkout giỏ rỗng; Add sau checkout |

Không thể liệt kê toàn bộ chuỗi khi độ dài không giới hạn. Chọn độ dài, phân phối lệnh và tiêu chí bao phủ theo rủi ro; đồng thời giữ các chuỗi hồi quy cố định cho lỗi đã biết.

### 15.1. Đo chất lượng generator

Theo dõi:

- Tỷ lệ chuỗi đạt tới từng trạng thái.
- Số lần mỗi command được thực thi.
- Số lần từng tiền điều kiện đúng/sai.
- Số lần thử các biên dữ liệu.
- Độ dài chuỗi trung bình và tối đa.
- Tỷ lệ chuỗi bị loại vì tiền điều kiện không phù hợp.
- Các trạng thái hoặc chuyển tiếp chưa được sinh.

Nếu một command gần như không bao giờ xuất hiện, cần điều chỉnh chiến lược sinh hoặc tiền điều kiện. Đừng giả định generator đã bao phủ một lệnh chỉ vì lệnh đó được khai báo.

## 16. Kết hợp kiểm thử chuỗi với kỹ thuật khác

Stateful PBT tập trung vào trình tự và trạng thái. Các kỹ thuật khác giúp kiểm tra dữ liệu, điều kiện và hành vi ở từng bước.

| Kỹ thuật | Cách kết hợp |
|---|---|
| Phân lớp tương đương | Sinh sản phẩm, vai trò hoặc trạng thái đại diện cho từng lớp |
| Giá trị biên | Sinh số lượng 1, tồn kho tối đa và giá trị vượt giới hạn |
| Bảng quyết định | Chọn lệnh theo nhiều điều kiện như vai trò, trạng thái và quyền |
| Kiểm thử chuyển trạng thái | Xác định chuyển tiếp hợp lệ/không hợp lệ cho command preconditions |
| Data-flow testing | Theo dõi giá trị được tạo, cập nhật và dùng trong chuỗi |
| Pairwise/t-wise | Kết hợp cấu hình hoặc tham số có thể ảnh hưởng lệnh |
| Kiểm thử dựa trên rủi ro | Ưu tiên chuỗi có thể gây mất dữ liệu, giao dịch trùng hoặc sai quyền |

Ví dụ, `SetQuantity` có thể được sinh quanh biên tồn kho; `Checkout` được kiểm tra theo bảng quyết định khi giỏ rỗng/không rỗng và trạng thái OPEN/CHECKED_OUT; chuỗi sau reset kiểm tra dữ liệu cũ không còn ảnh hưởng.

## 17. Quy trình triển khai trong dự án

1. **Chọn đối tượng có trạng thái:** xác định aggregate, phiên hoặc quy trình cần kiểm tra.
2. **Đọc quy tắc và trạng thái:** liệt kê trạng thái, chuyển tiếp, hành động, điều kiện và bất biến.
3. **Xây model tham chiếu:** dùng cấu trúc đơn giản, độc lập với thuật toán SUT.
4. **Định nghĩa command:** tham số, precondition, postcondition và cách quan sát kết quả.
5. **Tạo generator:** sinh chuỗi và tham số có phân phối phù hợp; kiểm soát độ dài.
6. **Thực thi và so sánh sau mỗi bước:** kiểm tra kết quả lệnh, trạng thái và bất biến.
7. **Bổ sung test âm tính:** lệnh không hợp lệ, sai trạng thái và tham số vượt miền.
8. **Đo coverage:** trạng thái, command, transition, dữ liệu và rủi ro.
9. **Xử lý lỗi:** replay seed, đọc chuỗi đã shrink, xác định bước đầu tiên sai và tạo regression test.
10. **Duy trì:** cập nhật model và generator khi quy tắc hoặc trạng thái sản phẩm thay đổi.

## 18. Những sai lầm thường gặp

**Model sao chép nguyên logic của SUT.** Nếu cả hai dùng cùng phép tính hoặc cùng lỗi, so sánh sẽ không phát hiện vấn đề. Giữ model đơn giản và độc lập.

**Chỉ sinh chuỗi hợp lệ.** Precondition giúp đi sâu vào hành vi bình thường nhưng có thể bỏ sót xử lý lệnh sai. Bổ sung test âm tính riêng.

**Chỉ kiểm tra trạng thái cuối.** Lệnh sai ở giữa có thể bị thao tác sau che khuất. Kiểm tra hậu điều kiện và invariant sau từng bước.

**Generator không bao giờ đi tới trạng thái hiếm.** Phân phối lệnh hoặc precondition quá chặt có thể bỏ sót checkout, reset hoặc hủy. Đo command và transition coverage.

**Không ghi seed hoặc chuỗi lệnh.** Lỗi ngẫu nhiên khó tái hiện. Lưu seed, dữ liệu, phiên bản framework và chuỗi đã shrink.

**Shrinking làm thay đổi điều kiện lỗi.** Chuỗi rút gọn cần được replay và phân tích; không mặc định nó là nguyên nhân duy nhất.

**Dữ liệu giữa các test bị dùng chung.** Trạng thái còn sót gây kết quả phụ thuộc thứ tự hoặc chạy song song. Cô lập fixture và ID.

**Bỏ qua bất đồng bộ và đồng thời.** Chuỗi tuần tự không chứng minh an toàn trước race condition. Bổ sung kiểm thử lịch xen kẽ và tính idempotent.

**Thuộc tính quá chung.** “Không crash” không đủ nếu quy tắc còn yêu cầu tổng đúng, không tạo đơn trùng và không thay đổi dữ liệu khi từ chối.

## 19. Checklist thiết kế kiểm thử chuỗi thao tác

Trước khi chạy stateful PBT, hãy kiểm tra:

- Đối tượng và phạm vi vòng đời đã được xác định chưa?
- Các trạng thái và chuyển tiếp có nguồn từ quy tắc được xác nhận chưa?
- Model có độc lập và đủ đơn giản để làm oracle không?
- Mỗi command có tham số, precondition và postcondition rõ chưa?
- Có bất biến phải kiểm tra sau mỗi lệnh không?
- Generator có thể đi tới mọi trạng thái và command quan trọng không?
- Độ dài chuỗi và phân phối lệnh có phù hợp rủi ro không?
- Lệnh không hợp lệ có được kiểm tra riêng không?
- Có kiểm tra dữ liệu sau từng bước thay vì chỉ cuối chuỗi không?
- Seed, fixture, phiên bản và chuỗi đã shrink có được lưu không?
- Test có cô lập dữ liệu và dọn tài nguyên khi thất bại không?
- Có kiểm tra callback cũ, retry, idempotency và đồng thời khi phù hợp không?
- Lỗi tìm được có được chuyển thành regression test ổn định không?

## 20. Tự kiểm tra kiến thức

1. Vì sao kiểm thử từng lệnh riêng lẻ chưa đủ với một đối tượng có trạng thái?
2. Model và SUT có vai trò khác nhau như thế nào?
3. Precondition của command dùng để làm gì? Vì sao vẫn cần test lệnh không hợp lệ riêng?
4. Nêu hai invariant phù hợp với giỏ hàng trong ví dụ.
5. Vì sao nên kiểm tra hậu điều kiện sau từng lệnh thay vì chỉ so sánh trạng thái cuối?
6. Shrinking giúp ích gì khi một chuỗi dài gây lỗi?
7. Khi một test thất bại ngẫu nhiên, cần lưu những thông tin nào để replay?
8. Stateful PBT tuần tự có chứng minh được hệ thống an toàn khi hai yêu cầu chạy đồng thời không?

**Gợi ý trả lời:**

1. Vì hành vi phụ thuộc lịch sử; lỗi có thể chỉ xuất hiện sau một chuỗi thêm, sửa, xóa, reset hoặc kết thúc.
2. SUT là triển khai thực; model là mô hình tham chiếu độc lập để dự đoán kết quả và kiểm tra trạng thái.
3. Precondition xác định lệnh có thể áp dụng ở trạng thái hiện tại và giúp generator tạo chuỗi có ý nghĩa. Test âm tính vẫn cần để kiểm tra hệ thống từ chối lệnh sai an toàn.
4. Mọi số lượng trong giỏ là số nguyên dương; tổng tiền bằng tổng số lượng nhân giá đơn vị; hoặc giỏ CHECKED_OUT có đúng một đơn hàng.
5. Vì lỗi trung gian có thể bị lệnh sau che khuất; kiểm tra sau từng lệnh xác định chính xác bước đầu tiên làm model và SUT lệch nhau.
6. Shrinking loại bỏ lệnh hoặc đơn giản hóa tham số để tạo chuỗi ngắn hơn vẫn làm lỗi xảy ra, giúp điều tra và tạo regression test.
7. Seed/replay data, chuỗi lệnh đã shrink, fixture, phiên bản framework và SUT, môi trường, thời gian/clock và bằng chứng liên quan.
8. Không. Cần kiểm thử đồng thời hoặc lịch xen kẽ riêng để khám phá race condition và xác minh bất biến dưới các thứ tự thực thi khác nhau.

## 21. Ghi nhớ khi kiểm tra chuỗi thao tác

- Đối tượng có trạng thái phản ứng theo lịch sử lệnh, không chỉ tham số hiện tại.
- Stateful PBT sinh chuỗi command và dữ liệu, rồi kiểm tra hành vi so với model và các thuộc tính.
- Mỗi command cần precondition, postcondition và cách quan sát kết quả.
- Invariant phải được kiểm tra sau từng bước quan trọng.
- Model cần đơn giản và độc lập; không dùng chính logic SUT để tạo expected result.
- Sinh chuỗi hợp lệ giúp khám phá sâu; test âm tính kiểm tra lệnh sai và từ chối an toàn.
- Shrinking rút gọn chuỗi gây lỗi; seed, fixture và môi trường giúp replay.
- Đo state, command, transition, data và risk coverage để biết generator thực sự khám phá điều gì.
- Chuỗi tuần tự không thay thế kiểm thử đồng thời, bất đồng bộ hoặc tích hợp.
- Chuyển lỗi đã tìm được thành regression test có dữ liệu, expected result và truy vết rõ ràng.
