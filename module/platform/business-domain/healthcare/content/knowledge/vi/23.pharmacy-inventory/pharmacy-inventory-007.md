# Giải phóng lượng giữ chỗ khi đơn không còn được thực hiện

> **Trọng tâm bài học:** Đối chiếu một lần giải phóng trên sổ giữ chỗ hành chính với đúng bản ghi, lượng còn giữ và căn cứ cho phép đã được xác nhận. **Nguyên tắc cốt lõi:** Mỗi quyền giải phóng hợp lệ chỉ tạo một tác động lượng; lịch sử phải nối được từ thông điệp đến biến động, còn hủy lịch và xử lý viện phí không tự thay thế căn cứ đó.

## Mục tiêu học tập

- Phân biệt trạng thái phiếu yêu cầu, bản ghi giữ chỗ và lần xử lý thông điệp bằng các trường dữ liệu quan sát được.
- Xác định bản ghi, phạm vi, lượng và phiên bản được bao phủ bởi tham chiếu ủy quyền opaque.
- Tính toán và đối chiếu `T`, `R`, `A` trước, sau một biến động trong sổ giả lập.
- Kiểm chứng nhật ký gửi lại, xung đột phiên bản và lỗi liên thông mà không đếm thêm tác động lượng.
- Lập tiêu chí nghiệm thu tách biệt quyền đọc, dấu vết và phần tiền từng bên khỏi kết quả giải phóng sổ.

## 1. Phạm vi: xử lý một quyền giữ chỗ đã được hủy hợp lệ

Trong chương Kho thuốc, bài này chỉ mô hình hóa **sổ giữ chỗ hành chính** của hệ thống thông tin. “Đơn” được hiểu là phiếu yêu cầu nghiệp vụ có mã tham chiếu; bài không xem xét nội dung chuyên môn bên trong phiếu. Đầu vào duy nhất làm phát sinh giải phóng là **thông điệp hủy giữ chỗ đã được chủ thể có thẩm quyền cho phép**, được kiểm tra qua ranh giới tin cậy của hệ thống.

Mọi số lượng đều dùng **đơn vị trừu tượng `đv-sổ`**, không quy đổi sang sản phẩm hay hoạt động ngoài đời. Không có thao tác vật lý, cấp phát, mua sắm, liều dùng, tên thuốc hoặc quyết định chẩn đoán, điều trị trong mô hình này. Giải phóng sổ giữ chỗ không phải là yêu cầu ngừng hay trì hoãn việc chăm sóc người bệnh.

Các phong bì, biến động và kết quả trong bài là **hồ sơ lịch sử giả lập để phân tích trên giấy**. Người học chỉ phân loại và đối soát ảnh chụp dữ liệu đã cho; không tạo ủy quyền, không phát thông điệp, không gọi hệ thống thật và không thực hiện giao dịch bên ngoài.

Vấn đề nghiệp vụ cần giải quyết là: một phiếu từng chiếm một phần hạn mức của sổ; sau khi nhận thông điệp hủy hợp lệ, hệ thống phải trả đúng phần hạn mức đó về trạng thái chưa bị giữ, đúng một lần và có thể truy vết. Chỉ đổi nhãn phiếu thành “đã hủy” mà bỏ quên sổ giữ chỗ sẽ làm hạn mức khả dụng tiếp tục bị giảm. Ngược lại, cộng lại nhiều lần khi thông điệp được gửi lại sẽ tạo ra lượng khả dụng không có căn cứ.

Các tên trạng thái, mã lỗi và quy tắc dưới đây là **quy ước thiết kế của tình huống học tập**, không phải tiêu chuẩn nghiệp vụ bắt buộc của mọi cơ sở y tế.

## 2. Các đối tượng cần phân biệt

| Đối tượng | Vai trò trong phạm vi bài | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh tham chiếu, có thể được ánh xạ lại sau quy trình hợp nhất được phê duyệt riêng | Hai hồ sơ trùng không đồng nghĩa có hai quyền giữ chỗ được phép xóa |
| Lịch hẹn | Thông tin kế hoạch, do phân hệ đặt lịch quản lý | Hủy lịch, đặt trùng lịch hoặc không đến hẹn không tự tạo quyền giải phóng |
| Lượt khám | Bối cảnh giao dịch trong cơ sở y tế | Đóng lượt không tự hủy mọi bản ghi liên quan |
| Chỉ định dịch vụ | Đối tượng nghiệp vụ có vòng đời riêng tại phân hệ nguồn | Sổ giữ chỗ không tự đánh giá hoặc thay đổi chỉ định |
| Kết quả | Đối tượng có định danh, phiên bản và lịch sử riêng | Điều chỉnh kết quả không phải thông điệp giải phóng |
| Phiếu yêu cầu hành chính | Tham chiếu nguồn gắn với một hoặc nhiều bản ghi giữ chỗ | Nhãn “đã hủy” trên màn hình không thay thế bằng chứng cho phép xử lý |
| Bản ghi giữ chỗ | Ghi nhận phần hạn mức đang gắn với một yêu cầu cụ thể | Không phải sổ thu tiền, chứng từ hoàn tiền hoặc xác nhận hoạt động thực tế |
| Lần giải phóng | Biến động giảm lượng đang giữ, có mã và bằng chứng riêng | Không được xóa lịch sử giữ chỗ ban đầu |

Một phiếu có thể có nhiều dòng và nhiều bản ghi giữ chỗ. Vì vậy, câu lệnh “hủy phiếu Q-701” chưa đủ chính xác nếu không xác định những bản ghi nào nằm trong thông điệp được cho phép. Bài thực hành chọn trường hợp đơn giản: **mỗi thông điệp giải phóng toàn bộ một bản ghi giữ chỗ còn hoạt động**. Giải phóng một phần hoặc giải phóng hàng loạt cần hợp đồng nghiệp vụ riêng, không được tự mở rộng từ ví dụ này.

## 3. Sổ lượng và các bất biến

### 3.1 Ba đại lượng trong một phạm vi sổ

Đặt:

- `T`: tổng hạn mức lượng của phạm vi sổ trong tình huống.
- `R`: tổng lượng đang được các bản ghi `ACTIVE` giữ.
- `A`: phần hạn mức chưa bị giữ, với `A = T - R`.

Phạm vi sổ được xác định bằng bộ khóa gồm đơn vị quản lý, cơ sở và nhóm sổ trừu tượng. Không cộng bù số của hai phạm vi khác nhau. Trong bài, `T` được giữ cố định; mọi biến động khác của hạn mức nằm ngoài phạm vi.

Nếu bản ghi đang giữ `q` được giải phóng hợp lệ thì:

```text
R_sau = R_trước - q
A_sau = A_trước + q
T_sau = T_trước
```

“Khả dụng” trong các công thức chỉ có nghĩa **chưa bị giữ trong sổ mô phỏng**, không xác nhận tính sẵn sàng hoặc tính phù hợp cho bất kỳ hoạt động thực tế nào.

### 3.2 Điều kiện luôn phải đúng

1. `T >= 0`, `R >= 0`, `A >= 0` và `T = R + A` trong phạm vi tình huống.
2. `R` bằng tổng `activeQuantity` của các bản ghi giữ chỗ còn hoạt động cùng phạm vi.
3. Lượng giải phóng bằng đúng lượng đang giữ của bản ghi được chỉ định; không dùng lượng ban đầu của phiếu nếu khác lượng đang giữ hiện tại.
4. Bản ghi `RELEASED` có `activeQuantity = 0` và tham chiếu tới lần giải phóng đã áp dụng.
5. Một bản ghi chỉ có tối đa một lần chuyển từ `ACTIVE` sang `RELEASED` trong mô hình giải phóng toàn bộ này.
6. Một lần gửi lại không làm thay đổi thêm `R`, `A` hay phiên bản bản ghi.
7. Cùng một thay đổi không được vừa ghi vào sổ chi tiết, vừa cộng thủ công thêm vào số tổng hợp.

Nếu hệ thống lưu cả `R` tổng hợp lẫn sổ chi tiết, phải có cơ chế đảm bảo hai cách biểu diễn đồng nhất. Nếu `A` được tính trực tiếp từ `T - R`, không tồn tại thêm một bước “cộng A” độc lập. Khi mô tả yêu cầu, cần ghi rõ đâu là dữ liệu gốc, đâu là số tính ra hoặc bản chiếu để tránh nhân đôi tác động.

## 4. Ranh giới cho phép xử lý và quyền truy cập

Sổ giữ chỗ **không tự xác định vì sao một đơn không còn được thực hiện**. Một quy trình nguồn ngoài phạm vi bài chịu trách nhiệm đưa ra quyết định hợp lệ. Sổ chỉ nhận một phong bì thông tin hành chính, gồm phạm vi, bản ghi đích, lượng được cho phép, phiên bản mong đợi và tham chiếu ủy quyền dạng opaque.

“Opaque” nghĩa là thành phần giữ sổ không diễn giải nội dung chuyên môn hay tự suy đoán lý do bên trong. Tuy vậy, opaque không có nghĩa là tin mọi chuỗi mã: hệ thống vẫn phải xác thực nguồn gửi và kiểm tra tham chiếu ủy quyền qua cơ chế tin cậy đã thống nhất, bảo đảm nó cho phép **đúng hành động, đúng phạm vi và đúng bản ghi**.

| Vai trò trong mô hình | Được làm | Không được làm |
|---|---|---|
| Chủ thể cho phép ở phân hệ nguồn | Phát hành thông điệp hủy giữ chỗ theo thẩm quyền được cấu hình | Ghi trực tiếp số lượng tổng hợp của sổ |
| Dịch vụ xử lý sổ | Kiểm tra quyền kỹ thuật, áp dụng thông điệp hợp lệ và lưu dấu vết | Tự tạo căn cứ hủy hoặc đánh giá nội dung chuyên môn |
| Nhân viên theo dõi hành chính | Xem trạng thái trong cơ sở được phân quyền, tra cứu mã đối soát | Sửa trực tiếp số lượng hoặc bỏ qua kiểm tra phiên bản |
| Bộ phận viện phí | Xem tham chiếu cần thiết và xử lý quy trình tài chính riêng khi được cho phép | Coi giải phóng lượng là bằng chứng đã hoàn tiền |
| Người kiểm tra | Đọc lịch sử trước, sau và đối chiếu bằng chứng trong phạm vi được cấp | Sửa hoặc xóa lịch sử đã ghi |

Một người có quyền đọc phiếu không mặc nhiên có quyền phát hành thông điệp hủy. Một dịch vụ có quyền ở cơ sở A không được giải phóng bản ghi ở cơ sở B dù đoán đúng mã. Không cho phép giao diện nhập tùy ý một số lượng rồi yêu cầu sổ “cộng lại”.

Phần xử lý lượng chỉ cần mã tham chiếu giả định, không cần tên người bệnh, nội dung kết quả hoặc nội dung chuyên môn của chỉ định. Màn hình vận hành và nhật ký cũng áp dụng tối thiểu hóa dữ liệu. Tham chiếu ủy quyền có thể được lưu dưới dạng mã tra cứu được bảo vệ; không ghi nguyên liệu xác thực bí mật vào log.

## 5. Trạng thái của giữ chỗ và trạng thái xử lý thông điệp

### 5.1 Vòng đời bản ghi giữ chỗ

| Trạng thái | Lượng đang giữ | Cách phản ứng với thông điệp giải phóng |
|---|---:|---|
| `ACTIVE` | Lớn hơn 0 | Có thể xử lý nếu đúng quyền, phạm vi, lượng và phiên bản |
| `RELEASED` | 0 | Không tạo thêm biến động; tra cứu lần đã áp dụng |
| `CLOSED_OTHER` | 0 | Không giải phóng; chuyển luồng đối soát thích hợp |

`CLOSED_OTHER` chỉ biểu thị bản ghi đã kết thúc bằng một luồng hành chính khác ngoài bài. Trạng thái này không mô tả hoạt động thực tế nào và không cung cấp căn cứ để cộng lượng trở lại.

Sơ đồ mô tả hai nhánh hành chính và mối nối lịch sử; hộp kiểm tra không phải trạng thái mới của bản ghi.

```mermaid
flowchart TD
    A["Bản ghi ACTIVE đã tồn tại"] --> B["Thông điệp có ủy quyền opaque hợp lệ"]
    B -->|Đủ các điều kiện đối chiếu| C["Bản ghi RELEASED, lượng giữ bằng 0"]
    A --> D["Luồng hành chính khác ngoài phạm vi"]
    D --> E["Bản ghi CLOSED_OTHER, lượng giữ bằng 0"]
    C --> F["Lịch sử kết thúc giữ chỗ được bảo toàn"]
    E --> F
```

Không mở lại bản ghi `RELEASED` chỉ vì phiếu nguồn được mở lại. Nếu sau đó có một nhu cầu giữ chỗ mới được cho phép, nó thuộc quy trình tạo giữ chỗ riêng với định danh mới và liên kết lịch sử, không xóa lần giải phóng cũ.

### 5.2 Đừng trộn trạng thái tiếp nhận với kết quả nghiệp vụ

Một hệ thống tích hợp có thể tiếp nhận thông điệp thành công nhưng chưa cập nhật sổ. Vì vậy nên phân biệt:

- `RECEIVED`: đã nhận vào luồng xử lý, chưa khẳng định đã giải phóng.
- `APPLIED`: đã ghi đầy đủ thay đổi lượng và dấu vết trong một giao dịch.
- `REPLAYED`: cùng yêu cầu đã áp dụng trước đó, trả lại kết quả cũ, không đổi lượng.
- `REJECTED`: không đáp ứng điều kiện, không thay đổi lượng.
- `REVIEW_REQUIRED`: cần đối soát, chưa có căn cứ để thay đổi lượng.

Đây là trạng thái của **lần xử lý thông điệp**, không phải trạng thái mới thay thế `ACTIVE` của bản ghi giữ chỗ. Ví dụ, một thông điệp bị từ chối do sai cơ sở không khiến bản ghi đích đổi trạng thái.

## 6. Hợp đồng thông tin của một lần giải phóng

Ví dụ phong bì dữ liệu giả lập, không chứa nội dung chuyên môn:

```json
{
  "requestId": "REL-701",
  "producerId": "ADMIN-SOURCE-A",
  "organizationId": "ORG-DEMO",
  "siteId": "SITE-A",
  "poolId": "POOL-X",
  "reservationId": "RSV-701",
  "sourceRequestRef": "Q-701",
  "expectedReservationVersion": 7,
  "releaseQuantity": 6,
  "unit": "dv-so",
  "authorizationRef": "AUTH-OPAQUE-701",
  "correlationId": "CASE-701"
}
```

Các điều kiện phải được kiểm tra cùng nhau:

| Nhóm kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Nguồn và quyền | Nguồn gửi đã được xác thực chưa? Quyền có bao phủ hành động giải phóng bản ghi này không? |
| Phạm vi | Đơn vị, cơ sở, nhóm sổ của thông điệp có trùng bản ghi đích không? |
| Liên kết | Bản ghi đích có thuộc đúng phiếu tham chiếu trong phong bì không? |
| Đơn vị và lượng | Đơn vị có đúng `dv-so` không? Lượng có dương, đúng độ chính xác và bằng lượng còn giữ không? |
| Phiên bản | Bản ghi có còn ở phiên bản mà thông điệp được cho phép xử lý không? |
| Vòng đời | Bản ghi còn `ACTIVE` không? |
| Tính duy nhất | Yêu cầu đã được áp dụng chưa? Cùng mã nhưng nội dung có bị thay đổi không? |

Không âm thầm làm tròn thông điệp 6,4 thành 6 để vượt qua kiểm tra. Tình huống này chỉ nhận số nguyên `đv-sổ`; dữ liệu không đúng hợp đồng bị từ chối để nguồn gửi sửa qua luồng hợp lệ. Không dùng `min(lượng yêu cầu, lượng đang giữ)` để tự sửa một thông điệp vượt lượng.

## 7. Luồng xử lý từ tiếp nhận tới thông báo kết quả

```mermaid
flowchart TD
    A["Nhận thông điệp hành chính"] --> B{"Nguồn, quyền và phạm vi hợp lệ?"}
    B -->|Không| X["Ghi kết quả từ chối, không đổi lượng"]
    B -->|Có| C{"Khóa yêu cầu đã áp dụng?"}
    C -->|Cùng nội dung| D["Trả kết quả cũ, không đổi lượng"]
    C -->|Khác nội dung| X
    C -->|Chưa có| E{"Bản ghi, lượng và phiên bản khớp?"}
    E -->|Không| Y["Từ chối hoặc chờ đối soát, không đổi lượng"]
    E -->|Có| F["Giao dịch sổ: đổi trạng thái, ghi biến động và dấu vết"]
    F --> G{"Ghi giao dịch thành công?"}
    G -->|Không| H["Không ghi dở dang, chưa báo đã giải phóng"]
    G -->|Có| I["Trả APPLIED kèm mã giải phóng"]
    I --> J["Chuyển thông báo liên phân hệ từ bản ghi bền vững"]
```

### 7.1 Nhận diện yêu cầu gửi lại

Khóa chống lặp được quy định trong ví dụ là `(organizationId, producerId, requestId)`. Hệ thống lưu thêm dấu vân tay của nội dung nghiệp vụ đã chuẩn hóa. Các thuộc tính ảnh hưởng ý định như phạm vi, bản ghi đích, lượng, đơn vị, phiên bản và tham chiếu ủy quyền phải nằm trong phần so sánh; dữ liệu bao gói vận chuyển không làm thay đổi ý định không được tự tạo một yêu cầu mới.

Một khóa đã áp dụng với nội dung giống nhau trả lại cùng `releaseId` và kết quả trước đó. Nếu vẫn dùng khóa ấy nhưng đổi lượng hoặc bản ghi đích, kết quả là xung đột khóa, không thực hiện nội dung mới. Cách dùng định danh yêu cầu để nhận diện lần thử lại và ghi nhận tác động nguyên tử được thảo luận trong tài liệu chính thức [AWS Builders’ Library: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/). Bộ khóa cụ thể ở đây là lựa chọn của bài học.

Kiểm tra quyền của lần gọi hiện tại trước khi trả chi tiết kết quả cũ; cơ chế chống lặp không được trở thành đường vòng để đọc dữ liệu ngoài phạm vi. Thời hạn lưu khóa phải được thống nhất với cửa sổ gửi lại và cách đối soát. Hết thời hạn lưu khóa không có nghĩa được phép giải phóng lại một bản ghi đã `RELEASED`.

### 7.2 Ghi sổ như một đơn vị không chia cắt

Một lần áp dụng thành công bao gồm:

1. Kiểm tra lại điều kiện trên phiên bản hiện tại có bảo vệ trước cập nhật đồng thời.
2. Chuyển bản ghi đích từ `ACTIVE` sang `RELEASED`, đặt lượng đang giữ về 0 và tăng phiên bản.
3. Ghi biến động giải phóng `q`, liên kết tới bản ghi giữ chỗ và tham chiếu ủy quyền.
4. Cập nhật số tổng hợp nếu mô hình có lưu số tổng hợp, bảo toàn `T = R + A`.
5. Ghi khóa chống lặp, kết quả đã áp dụng và dấu vết trước, sau.
6. Ghi bản tin chờ phát cho các phân hệ liên quan nếu có tích hợp bất đồng bộ.

Các nội dung này phải cùng thành công hoặc không có tác động lượng nào được xác nhận. Không lưu khóa “đã làm” trước rồi để thay đổi lượng thất bại ở bước sau.

Yêu cầu đối với cập nhật đồng thời là không để hai luồng cùng nhìn thấy phiên bản cũ và cùng giảm lượng. Cơ chế cụ thể do đội kỹ thuật lựa chọn, nhưng phải bảo vệ cả bản ghi đích lẫn số tổng hợp có liên quan. Tài liệu [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) giải thích các hiện tượng đọc và cập nhật đồng thời; chỉ đặt nhiều thao tác trong một giao dịch chưa tự chứng minh rằng mọi bất biến liên bản ghi đều được bảo vệ. Bài học không bắt buộc một hệ quản trị hay mức cô lập cụ thể.

### 7.3 Khi thông báo liên phân hệ chưa tới đích

Nếu sổ đã ghi thành công nhưng việc gửi thông báo thất bại, trạng thái đúng là “đã giải phóng, thông báo đang chờ gửi lại”. Không giải phóng thêm và không tự khôi phục lượng giữ chỉ để làm giao diện đồng bộ tức thời.

Bản tin chờ phát đã lưu cùng giao dịch giúp tiến trình gửi lại tiếp tục từ một căn cứ bền vững. Bên nhận cũng cần xử lý trùng theo định danh sự kiện. Khi sự cố chưa được khắc phục, màn hình phải tách trạng thái sổ khỏi trạng thái đồng bộ, thay vì hiển thị chung “hủy thất bại”.

## 8. Sản phẩm mẫu: hồ sơ đối soát lịch sử RSV-701

### 8.1 Dữ kiện trước khi xử lý

Toàn bộ mã, số lượng và số tiền là giả lập. Phạm vi `ORG-DEMO / SITE-A / POOL-X` có `T = 50 đv-sổ` và ba bản ghi giữ chỗ:

| Bản ghi | Phiếu nguồn | Trạng thái | Phiên bản | Lượng đang giữ |
|---|---|---|---:|---:|
| `RSV-701` | `Q-701` | `ACTIVE` | 7 | 6 |
| `RSV-702` | `Q-702` | `ACTIVE` | 2 | 4 |
| `RSV-703` | `Q-703` | `ACTIVE` | 3 | 5 |
| **Tổng** | | | | **15** |

Suy ra `R = 15`, `A = 50 - 15 = 35`.

Phiếu `Q-701` gắn với một lượt có mã tham chiếu `ENC-DEMO-1`; hồ sơ người bệnh, lịch hẹn, lượt, chỉ định và kết quả vẫn là những đối tượng tách biệt. Sổ lượng không đọc nội dung của chúng. Phân hệ nguồn gửi đúng phong bì `REL-701` ở mục 6; tham chiếu `AUTH-OPAQUE-701` đã được cơ chế tin cậy xác nhận cho phép giải phóng toàn bộ `RSV-701` phiên bản 7, lượng 6.

### 8.2 Kết quả mong đợi của lần áp dụng đầu tiên

Hệ thống tạo một lần giải phóng `RL-9001`:

| Dữ kiện | Trước | Sau |
|---|---:|---:|
| `RSV-701.activeQuantity` | 6 | 0 |
| Phiên bản `RSV-701` | 7 | 8 |
| Tổng `R` | 15 | 9 |
| Phần chưa bị giữ `A` | 35 | 41 |
| Hạn mức `T` | 50 | 50 |

`RSV-701` chuyển sang `RELEASED` và tham chiếu `RL-9001`. Hai bản ghi `RSV-702`, `RSV-703` không đổi. Đối soát được cả hai chiều:

```text
Theo sổ chi tiết: R = 0 + 4 + 5 = 9
Theo biến động:   R = 15 - 6 = 9
Theo hạn mức:    A = 50 - 9 = 41
Kiểm tra:        T = R + A = 9 + 41 = 50
```

Đáp ứng thành công có thể gồm `processingStatus=APPLIED`, `releaseId=RL-9001`, `reservationId=RSV-701`, `reservationVersion=8` và `releasedQuantity=6`. Người theo dõi có thể đi từ `Q-701` tới bản ghi giữ chỗ, lần giải phóng và mã đối soát, không cần truy cập nội dung chuyên môn.

### 8.3 Gửi lại do mất phản hồi

Nguồn không nhận được phản hồi lần đầu và gửi lại `REL-701` với cùng nội dung. Kết quả phải tham chiếu lại `RL-9001`; trạng thái xử lý là `REPLAYED` hoặc cách biểu diễn tương đương đã thống nhất.

Các số vẫn là `T = 50`, `R = 9`, `A = 41`, phiên bản bản ghi vẫn là 8. Không tạo `RL-9002`, không tăng phiên bản lên 9 và không cộng thêm 6 vào `A`.

Nếu nguồn gửi một `requestId` khác để giải phóng lại cùng `RSV-701`, kiểm tra trạng thái `RELEASED` vẫn ngăn tác động thứ hai. Hệ thống có thể trả `ALREADY_RELEASED` cùng tham chiếu lần trước khi người gọi có quyền xem; không báo rằng yêu cầu mới đã tạo một biến động mới.

### 8.4 Phân biệt với viện phí

Giả sử phân hệ viện phí có bảng phân bổ giả lập liên quan `Q-701` như sau:

| Bên chịu theo bảng phân bổ đã cung cấp | Số tiền đã thu giả lập |
|---|---:|
| Người bệnh | 80.000 đồng |
| Bên thanh toán thứ ba | 120.000 đồng |
| **Tổng** | **200.000 đồng** |

Đây chỉ là dữ kiện do phân hệ viện phí cung cấp cho ví dụ, không phải quy tắc xác định quyền lợi bảo hiểm. Sau khi sổ giải phóng 6 `đv-sổ`, các khoản đã thu vẫn là 80.000 và 120.000 đồng cho đến khi có giao dịch tài chính hợp lệ riêng. Sổ lượng không tự hoàn 200.000 đồng, không chuyển phần của bên thứ ba sang người bệnh và không xác nhận khoản nào phải được hoàn.

Hồ sơ theo dõi có thể đồng thời hiển thị:

```text
Sổ giữ chỗ:             RELEASED, RL-9001
Thông báo liên phân hệ: PENDING_DELIVERY hoặc DELIVERED
Xử lý tài chính:        Chờ quy trình được cho phép riêng
```

Nhân viên theo dõi lượng không nhất thiết được xem chi tiết hai bên thanh toán. Trong sản phẩm thực tế, dữ liệu hiển thị phụ thuộc quyền đọc của từng vai trò. Ba trạng thái trên không được gộp thành một nút “hủy xong tất cả”.

### 8.5 Bộ đầu ra hoàn chỉnh và lý do thiết kế

Sản phẩm BA của ca này là bộ hồ sơ dưới đây, đọc cùng bảng trước, sau ở mục 8.2 và tiêu chí AC-01 đến AC-09 ở mục 11. Thứ tự H0–H3 chỉ là thứ tự các mốc lịch sử giả lập, không là thời hạn vận hành.

| Mốc hồ sơ | Kết quả đã ghi nhận | Bản ghi và lượng sau mốc | Bằng chứng đối soát |
|---|---|---|---|
| H0: ảnh chụp đầu vào | Chưa có lần giải phóng | `RSV-701 ACTIVE v7`, giữ 6; `T/R/A=50/15/35` | `Q-701`, phạm vi `ORG-DEMO/SITE-A/POOL-X` |
| H1: giao dịch đã chốt | `REL-701 APPLIED`, `RL-9001` | `RSV-701 RELEASED v8`, giữ 0; `50/9/41` | `AUTH-OPAQUE-701` được xác nhận cho đúng đích và phiên bản; biến động 6; lịch sử v7 → v8 |
| H2: nhật ký nhận lại cùng yêu cầu | `REL-701 REPLAYED`, cùng `RL-9001` | Vẫn `RELEASED v8`, `50/9/41` | Cùng khóa, cùng dấu vân tay nội dung; không có biến động lượng mới |
| H3: bản tin liên phân hệ đã tới đích | `DELIVERED` theo định danh sự kiện liên kết `RL-9001` | Vẫn `RELEASED v8`, `50/9/41` | Trạng thái chuyển tin kết thúc; không được tính là lần giải phóng thứ hai |

**Nhánh ngoại lệ của H3:** Nếu ảnh chụp ghi `PENDING_DELIVERY` thì hồ sơ vẫn giữ kết quả lượng của H1; chỉ mục thông báo còn mở. Nếu H1 chưa hoàn tất giao dịch thì không có căn cứ ghi `APPLIED`, cũng không dùng số sau H1 làm kết quả đã xác nhận. Hai ngoại lệ này khác nhau ở việc sổ đã chốt hay chưa.

Ba quyết định thiết kế cần giải thích trong hồ sơ:

1. **Ràng buộc đích theo bản ghi, không theo hồ sơ người bệnh:** `RSV-701` cùng phiên bản v7 là đích; việc ánh xạ lại hồ sơ không đổi định danh sổ. Nhờ vậy một thay đổi định danh không bị diễn giải thành quyền xóa thêm giữ chỗ.
2. **Lưu liên kết một tác động với nhiều lần tiếp nhận:** H1 và H2 có thể là hai dòng nhật ký nhưng chỉ tham chiếu một `RL-9001`. Cách đếm này phân biệt lịch sử truyền tin với lịch sử lượng và bảo toàn `R=9`.
3. **Tách ba kết quả nghiệm thu:** Giải phóng sổ, chuyển thông báo và viện phí có bằng chứng riêng. H3 không xác nhận hoàn tiền; phân bổ đã thu 80.000/120.000 đồng vẫn như dữ kiện đầu vào khi chưa có giao dịch tài chính được cho phép riêng.

Dấu vết có thể tham khảo cách mô tả chủ thể, đối tượng, thời điểm và kết quả trong [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Đây là nguồn tham khảo cho nhật ký và giới hạn truy cập, **không phải** chuẩn quy định các trạng thái `ACTIVE/RELEASED`, bộ khóa hoặc phép tính của sổ này; bảng trên cũng không phải một tài nguyên FHIR hoàn chỉnh.

## 9. Ngoại lệ và cách giữ sổ không sai

| Tình huống | Phản ứng nghiệp vụ | Tác động lượng |
|---|---|---|
| Chỉ có lời nhắn hoặc nhãn phiếu “đã hủy”, chưa có thông điệp được cho phép | Chưa áp dụng; yêu cầu đi qua luồng nguồn hợp lệ | Không đổi |
| Sai đơn vị quản lý, cơ sở hoặc nhóm sổ | Từ chối trong ranh giới được phép, không tiết lộ dữ liệu ngoài quyền | Không đổi |
| Tham chiếu ủy quyền không kiểm chứng được | Đưa về trạng thái chưa xử lý hoặc đối soát theo hợp đồng, không đoán là hợp lệ | Không đổi |
| Yêu cầu lượng 8 nhưng bản ghi đang giữ 6 | Từ chối sai lượng, không cắt xuống 6 | Không đổi |
| Phiên bản mong đợi là 7 nhưng hiện tại là 9, chưa có kết quả cùng khóa | Không áp dụng trên giả định cũ; đối soát hoặc xin phong bì mới phù hợp | Không đổi |
| Cùng khóa đã áp dụng nhưng đổi nội dung | Báo xung đột khóa yêu cầu | Không đổi |
| Hai thông điệp khác khóa cùng nhắm một bản ghi `ACTIVE` | Chỉ một giao dịch được chuyển trạng thái; luồng còn lại đọc lại và không tạo giải phóng thứ hai | Tối đa một lần giảm |
| Bản ghi ở `CLOSED_OTHER` | Chuyển đối soát, không tự tính lượng hoàn lại | Không đổi |
| Lỗi khi ghi một phần dữ liệu trong giao dịch | Không xác nhận `APPLIED`; hoàn tác các thay đổi cùng giao dịch | Không đổi sau khi hoàn tác |
| Sổ đã ghi, phản hồi bị mất | Cho phép thử lại cùng khóa và nội dung, trả kết quả cũ | Không đổi thêm |
| Sổ đã ghi, bản chiếu màn hình chưa cập nhật | Hiển thị trạng thái đồng bộ; đối soát bằng mã giải phóng | Không ghi thêm lần giải phóng |

Không lấy thời gian chờ quá lâu làm quyết định hủy. Một tác vụ theo dõi có thể cảnh báo “giữ chỗ lâu chưa được đối soát”, nhưng không được tự tạo thông điệp cho phép giải phóng. Cũng không suy diễn từ việc lịch hẹn bị trùng, hồ sơ người bệnh đã hợp nhất, dịch vụ liên quan đổi trạng thái hoặc kết quả có phiên bản mới.

Khi hợp nhất hồ sơ trùng đã được phê duyệt ở quy trình khác, liên kết định danh có thể thay đổi; định danh bản ghi giữ chỗ và lần giải phóng vẫn giữ ổn định. Khi kết quả được điều chỉnh có lưu vết, sổ lượng không ghi đè lịch sử theo phiên bản kết quả mới. Những sự kiện này chỉ là bối cảnh liên kết, không là quyền giải phóng.

## 10. Dấu vết, đối soát và biểu hiện trên màn hình

### 10.1 Một lần giải phóng cần truy ra được gì?

- Mã đơn vị, cơ sở và nhóm sổ được xử lý.
- Mã bản ghi giữ chỗ, phiếu nguồn và lần giải phóng.
- Định danh nguồn gửi, khóa yêu cầu và mã tương quan.
- Tham chiếu ủy quyền được bảo vệ, kết quả kiểm tra quyền cần thiết.
- Lượng và phiên bản trước, sau; trạng thái trước, sau.
- Thời điểm tiếp nhận và ghi sổ do hệ thống ghi nhận.
- Kết quả xử lý, lý do từ chối chuẩn hóa nếu không áp dụng.
- Trạng thái chuyển thông báo tới phân hệ liên quan.

Không sửa lịch sử đã ghi để “cho giống trạng thái cuối”. Nếu có lỗi cần điều chỉnh sau đó, phải dùng quy trình điều chỉnh được cho phép riêng với bản ghi liên kết tới sai lệch cũ. Người vận hành không được dùng một lần giải phóng mới để bù cho mọi sai lệch số tổng hợp.

### 10.2 Đối soát phát hiện sai lệch, không tự quyết định thay

Một lượt đối soát có thể tìm:

1. Phiếu nguồn có thông điệp hủy đã được xác nhận nhưng bản ghi giữ chỗ vẫn `ACTIVE`.
2. Bản ghi `RELEASED` thiếu lần giải phóng hoặc thiếu bằng chứng liên kết.
3. Tổng lượng đang giữ theo chi tiết khác số tổng hợp.
4. Cùng bản ghi có nhiều lần giải phóng đã áp dụng trong mô hình toàn phần.
5. Lần giải phóng đã ghi nhưng thông báo liên phân hệ còn chờ.

Phát hiện một trong các trường hợp trên tạo một mục đối soát có chủ sở hữu và mã tham chiếu. Không tự “sửa” bằng cách cộng lượng theo trạng thái phiếu hoặc xóa bản ghi lịch sử. Nếu phải phát lại yêu cầu, giữ nguyên khóa và nội dung khi nó thực sự là lần thử lại của cùng yêu cầu; ý định khác phải có thông điệp được cho phép mới.

### 10.3 Chỉ số theo dõi đúng ý nghĩa

- Số yêu cầu được áp dụng, số gửi lại không phát sinh tác động và số bị từ chối là các chỉ số riêng.
- Độ trễ ghi sổ tính từ mốc tiếp nhận hợp lệ tới mốc áp dụng, không trộn với thời gian chờ quyết định từ nguồn.
- Độ trễ chuyển thông báo đo riêng sau khi sổ đã áp dụng.
- Tổng lượng giải phóng chỉ cộng các lần áp dụng thành công, không cộng các lần gửi lại.
- Số sai lệch đối soát chưa xử lý cần kèm phạm vi và chủ sở hữu xử lý.

Không diễn giải các chỉ số này thành đánh giá việc chăm sóc, chỉ định hoặc nội dung chuyên môn.

## 11. Các điểm chấp nhận tối thiểu cho tình huống

| Mã | Dữ kiện đầu vào | Kết quả quan sát được |
|---|---|---|
| AC-01 | `RSV-701 ACTIVE v7`, lượng 6, `REL-701` hợp lệ | Một lần giải phóng; `RELEASED v8`, `R=9`, `A=41`, `T=50` |
| AC-02 | Gửi lại cùng `REL-701` và nội dung sau AC-01 | Cùng `RL-9001`; không thay lượng hoặc phiên bản thêm |
| AC-03 | Giữ khóa `REL-701` nhưng đổi lượng thành 8 | Xung đột khóa; không tạo biến động mới |
| AC-04 | Thông điệp chưa áp dụng, sai phạm vi hoặc không đủ quyền | Không thay đổi bản ghi; không lộ dữ liệu ngoài quyền |
| AC-05 | Hai yêu cầu khác khóa cùng nhắm `RSV-701 v7` | Tổng tác động giải phóng chỉ là 6; có thể truy ra lần duy nhất đã áp dụng |
| AC-06 | Lỗi trước khi giao dịch sổ hoàn tất | Không có trạng thái thành công dở dang hoặc lượng bị cộng thiếu căn cứ |
| AC-07 | Đã ghi sổ nhưng chưa chuyển được thông báo | Sổ giữ đúng số; có trạng thái chờ gửi, không giải phóng lặp |
| AC-08 | Có giải phóng lượng nhưng chưa có giao dịch tài chính riêng | Không tự đổi số tiền đã thu hoặc phần từng bên chịu |
| AC-09 | Chỉ có hủy lịch, hợp nhất hồ sơ hoặc điều chỉnh kết quả | Không tự tạo giải phóng giữ chỗ |

Khi mô tả yêu cầu với đội phát triển, hãy dùng trạng thái và số liệu quan sát được thay cho câu “hủy thì trả lại lượng”. Câu đó thiếu bản ghi đích, quyền, phiên bản, chống lặp và ranh giới tài chính nên có thể dẫn tới nhiều cách triển khai khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể trong hồ sơ yêu cầu |
|---|---|---|
| Coi nhãn lịch hẹn “đã hủy” là đủ để ghi giải phóng | Nhầm vòng đời lịch với quyền xử lý sổ; không truy được căn cứ cho biến động | Sai: hủy lịch → tự giảm `R`. Đúng: chỉ ghi nhận kết quả lượng khi có phong bì và ủy quyền opaque đã được kiểm chứng cho đúng bản ghi |
| Dùng lượng ban đầu của phiếu thay lượng còn giữ | Phiếu có thể đã thay đổi qua luồng riêng; phép tính không khớp sổ hiện tại | Ghi rõ đối chiếu lượng còn giữ, đơn vị và phiên bản; thông điệp không khớp là ngoại lệ, không tự cắt lượng hoặc làm tròn |
| Cộng vào `A` cả khi nhận lại cùng thông điệp | Đếm số lần tiếp nhận thay cho số biến động đã áp dụng; tổng khả dụng bị tăng giả | Liên kết mọi dòng nhận lại với cùng `releaseId`; ở ca mẫu H2 vẫn `R=9, A=41, v8` |
| Xem đổi `requestId` là một quyền giải phóng mới | Khóa chống lặp không thay thế kiểm tra vòng đời; bản ghi đã hết lượng giữ | Tiêu chí phải phủ cả trạng thái bản ghi và một lần chuyển trạng thái; `RELEASED` không phát sinh biến động lần nữa |
| Ghi `APPLIED` dù mới lưu được một phần dữ liệu | Nhầm tiếp nhận với hoàn tất giao dịch; bản ghi, số tổng hợp và lịch sử có thể lệch nhau | Yêu cầu kết quả chốt gồm trạng thái, lượng, phiên bản, biến động và bằng chứng cùng thành công; nếu chưa chốt thì chưa xác nhận lượng sau |
| Hiển thị “hủy thất bại” khi chỉ thông báo đang chờ | Người đọc tưởng sổ chưa đổi và yêu cầu cộng lượng lại | Màn hình hiển thị riêng `RELEASED/RL-9001` và `PENDING_DELIVERY`; đối soát theo lần giải phóng đã chốt |
| Đánh dấu hoàn đủ 200.000 đồng ngay sau giải phóng | Trộn sổ lượng với sổ tiền, làm mất phần từng bên đã trả | Giữ nguyên dữ kiện thu 80.000 và 120.000 đồng; tham chiếu quy trình tài chính riêng, không ghi “đã hoàn” khi chưa có chứng từ |
| Đưa toàn bộ dữ liệu người bệnh hoặc mã bí mật vào nhật ký | Thu thập quá mức và mở rộng người xem ngoài nhiệm vụ | Chỉ lưu mã giả định, tham chiếu ủy quyền được bảo vệ và các trường đối soát cần thiết; phân quyền đọc nhật ký, không ghi bí mật xác thực |

## Bài thực hành

Chỉ lập bảng hoặc văn bản từ dữ liệu lịch sử giả lập đã cho. Mỗi bài là **một ca độc lập**, không cộng dồn với ca RSV-701 hoặc bài khác; không gửi yêu cầu đến hệ thống nào.

### Bài 1. Đối chiếu một biến động đã chốt

Ảnh chụp trước có `T=40`, ba bản ghi đang giữ lần lượt 3, 2, 3 `đv-sổ`. Bản ghi đầu là `RSV-A ACTIVE v2`. Hồ sơ lịch sử xác nhận `REL-A` đã được cho phép giải phóng toàn bộ 3 của `RSV-A` và tạo `RL-A` trong một giao dịch thành công; hai bản ghi còn lại không đổi.

**Đầu ra:** Bảng trước, sau gồm `T/R/A`, trạng thái, phiên bản, lượng giữ của `RSV-A`; ghi hai phép đối chiếu độc lập và mã liên kết cần giữ.

### Bài 2. Nhận diện thiếu căn cứ

Ảnh chụp có `T=30, R=10, A=20`; `RSV-B ACTIVE v4` đang giữ 4. Hồ sơ kèm theo chỉ có lịch hẹn đã hủy và ánh xạ hợp nhất hồ sơ người bệnh đã được phê duyệt. Không có phong bì giải phóng hoặc tham chiếu ủy quyền cho `RSV-B`.

**Đầu ra:** Một dòng kết luận “đủ/chưa đủ bằng chứng giải phóng”, các giá trị sổ có thể xác nhận từ dữ liệu, và danh sách bằng chứng hành chính còn thiếu. Không suy đoán lý do chuyên môn, không tạo quyết định thay cho phân hệ nguồn.

### Bài 3. Phân loại các dòng nhật ký nhận lại

Đầu kỳ đối soát, ảnh chụp đã ghi `T=60, R=12, A=48`; `RSV-C RELEASED v5`, lượng giữ 0. Lần giải phóng lịch sử `RL-C` đã áp dụng lượng 5 từ v4, theo khóa `ORG-C/ADMIN-C/REL-C`. Danh mục hồ sơ hiện có hai dòng tiếp nhận muộn: dòng N1 có đúng khóa, nội dung và quyền hiện tại hợp lệ như lần gốc; dòng N2 cũng khóa đó nhưng trường lượng ghi 6. Không có biến động lượng nào được chốt thêm trong kỳ.

**Đầu ra:** Bảng hai dòng phân loại N1, N2; nêu tham chiếu kết quả được phép trả và `T/R/A`, phiên bản cuối kỳ. Giải thích vì sao số dòng nhật ký không là số lần giải phóng.

### Bài 4. Phát hiện lệch số tổng hợp

Ảnh chụp cùng một phạm vi có `T=25`, số tổng hợp lưu `R=9, A=16`. Chi tiết tại cùng mốc gồm `RSV-D RELEASED` giữ 0, `RSV-E ACTIVE` giữ 2 và `RSV-F ACTIVE` giữ 4. Không có dữ liệu phạm vi khác. Hồ sơ nguồn chưa đủ để xác định bên nào sai.

**Đầu ra:** Phiếu sai lệch gồm hai phép kiểm tra, độ lệch, thông tin cần đối chiếu, vai trò xử lý và điều không được tự sửa. Không lập biến động bù hoặc sửa lịch sử.

### Bài 5. Thiết kế bản xem theo vai trò

Hồ sơ giả lập ghi `RSV-G RELEASED v9`, liên kết `RL-G`, `T=45, R=9, A=36`; thông báo còn `PENDING_DELIVERY`. Phân hệ viện phí cung cấp số đã thu: người bệnh 60.000 đồng, bên thứ ba 90.000 đồng; chưa có giao dịch tài chính điều chỉnh. Vai trò `OPS-G` chỉ được đọc trạng thái sổ trong cơ sở G, không được đọc chi tiết tiền. Vai trò `FIN-G` được đọc phân bổ thanh toán của ca này nhưng không sửa lượng. Cả hai không có quyền tạo ủy quyền hoặc sửa nhật ký.

**Đầu ra:** Hai mẫu bản xem ngắn theo vai trò và ba tiêu chí nghiệm thu dạng Given–When–Then: ranh giới quyền đọc, không đổi lượng khi thông báo chậm, không coi lượng giải phóng là hoàn tiền. Không thêm dữ liệu định danh hoặc nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Trước: `R=3+2+3=8, A=40-8=32`, `RSV-A ACTIVE v2`, giữ 3. Sau: `T=40, R=5, A=35`, `RSV-A RELEASED v3`, giữ 0, tham chiếu `RL-A`. Đối chiếu chi tiết `0+2+3=5` và biến động `8-3=5`; thêm `5+35=40` để kiểm tra hạn mức. Giữ liên kết `REL-A → RSV-A → RL-A` và tham chiếu ủy quyền opaque đã xác nhận; không xóa phiên bản trước vì đó là căn cứ lượng 3.

**Bài 2.** Chưa đủ bằng chứng giải phóng. Dữ liệu xác nhận hiện có vẫn `T/R/A=30/10/20`, `RSV-B ACTIVE v4`, giữ 4; không có căn cứ tính số sau một lần giải phóng giả định. Cần phong bì xác định đúng bản ghi, phạm vi, lượng, đơn vị, phiên bản và tham chiếu ủy quyền đã được xác minh qua nguồn tin cậy. Hủy lịch và hợp nhất hồ sơ thuộc vòng đời khác, nên không thay thế bằng chứng này; kết luận chỉ nói về sổ, không là quyết định chăm sóc.

**Bài 3.** N1 là `REPLAYED`, tham chiếu `RL-C` khi quyền đọc hiện tại hợp lệ. N2 là xung đột khóa do nội dung thay đổi, không là yêu cầu mới đã áp dụng; không có `releaseId` mới và không tiết lộ vượt quyền. Cuối kỳ vẫn `T/R/A=60/12/48`, `RSV-C RELEASED v5`. Lịch sử có nhiều lần tiếp nhận nhưng chỉ một biến động lượng 5 đã chốt ở lần gốc, nên không trừ thêm 5 hay 6 khỏi `R`.

**Bài 4.** Kiểm tra hạn mức theo số lưu: `9+16=25`, có vẻ khớp. Kiểm tra chi tiết: `0+2+4=6`, lệch 3 so với `R=9`. Nếu chỉ tính theo chi tiết, phần chưa bị giữ tương ứng là 19, nhưng chưa đủ căn cứ coi 19 là số đã chốt đúng. Phiếu ghi phạm vi, mốc ảnh chụp, các mã bản ghi, hai kết quả kiểm tra, độ lệch 3; cần đối chiếu phiên bản, biến động đã chốt và độ mới của bản chiếu. Giao người kiểm tra sổ/nhóm đối soát có quyền, không sửa `A` thành 19, không tự cộng 3 hay xóa lịch sử chỉ để làm khớp, vì chưa xác định nguồn sai lệch.

**Bài 5.** Bản xem `OPS-G`: mã `RSV-G`, `RELEASED v9`, `RL-G`, `45/9/36` và thông báo đang chờ; không có hai khoản tiền. Bản xem `FIN-G`: tham chiếu `RL-G`, người bệnh đã trả 60.000, bên thứ ba đã trả 90.000, tổng đã thu 150.000 đồng, chưa có điều chỉnh tài chính; không có nút sửa lượng. Ba tiêu chí phù hợp:

- **Given** `OPS-G` chỉ có quyền đọc sổ, **When** xem hồ sơ, **Then** không thấy chi tiết phân bổ tiền và không thể sửa nhật ký, vì quyền đọc trạng thái không mở rộng sang quyền đọc tài chính.
- **Given** `RL-G` đã chốt nhưng thông báo còn chờ, **When** đối chiếu ảnh chụp, **Then** vẫn `45/9/36` và v9, không có biến động mới; trạng thái chuyển tin không làm đảo tác động sổ.
- **Given** chưa có giao dịch tài chính điều chỉnh, **When** `FIN-G` xem ca đã giải phóng, **Then** số đã thu vẫn 60.000/90.000 đồng và không hiển thị “đã hoàn”, vì giải phóng lượng không chứng minh một khoản hoàn tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tham chiếu ủy quyền “opaque” vẫn cần được kiểm chứng thay vì chỉ kiểm tra có chuỗi mã?
2. Khác biệt quan trọng giữa `RECEIVED` của thông điệp và `RELEASED` của bản ghi là gì?
3. Khi một yêu cầu đã áp dụng được nhận lại, tại sao không đánh giá phiên bản cũ như một yêu cầu mới chưa từng thực hiện?
4. Tại sao chỉ kiểm tra `T=R+A` chưa đủ kết luận sổ đúng?
5. Hết thời hạn lưu khóa chống lặp có làm một bản ghi `RELEASED` được giải phóng thêm không? Vì sao?
6. Vì sao một lần giải phóng có thể tương ứng nhiều dòng nhật ký ở các thành phần mà vẫn chỉ có một tác động lượng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Opaque chỉ có nghĩa thành phần giữ sổ không diễn giải nội dung bên trong. Nguồn, quyền và phạm vi vẫn cần được xác minh để bảo đảm mã đó cho phép đúng hành động, bản ghi và phiên bản; một chuỗi không tự chứng minh thẩm quyền.
2. `RECEIVED` chỉ xác nhận đã tiếp nhận thông điệp, chưa khẳng định có biến động đã chốt. `RELEASED` là trạng thái bản ghi sau khi giữ chỗ kết thúc bằng lần giải phóng hợp lệ; phải đối chiếu được lượng 0 và lần giải phóng liên kết.
3. Sau khi kiểm tra quyền hiện tại, hệ thống nhận ra cùng khóa và nội dung đã áp dụng thì tra kết quả cũ. Phiên bản cũ thuộc ý định đã thực hiện, không phải bằng chứng cần tạo lại biến động; cách phân biệt này giữ kết quả có nghĩa nhất quán khi phản hồi trước bị mất.
4. Hai số tổng hợp cùng sai vẫn có thể cộng thành `T`. Cần so `R` với tổng lượng giữ chi tiết và kiểm tra từng biến động, trạng thái, phiên bản; đẳng thức hạn mức chỉ là một trong các bất biến.
5. Không. Vòng đời bản ghi vẫn cho biết lượng giữ bằng 0 và lần kết thúc đã tồn tại. Hết thời hạn lưu khóa không tạo một quyền hay lượng giữ mới; thiếu khả năng liên kết phải đối soát, không ghi thêm tác động.
6. Nhật ký ghi hoạt động của từng thành phần, lần tiếp nhận hoặc chuyển tin; nó không mặc nhiên là sổ biến động. Cần dùng định danh lần giải phóng và loại sự kiện để đếm tác động, tránh cộng mọi dòng có cùng mã tương quan thành nhiều lần giải phóng.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi `organization/site/pool` của từng dòng sổ khớp thông điệp và quyền được xác nhận, không cộng bù khác cơ sở.
- [ ] Đích xử lý có bản ghi, lượng còn giữ, đơn vị và phiên bản xác định; không thay bằng lượng ban đầu của phiếu.
- [ ] Tham chiếu ủy quyền opaque được xác minh qua nguồn tin cậy, không suy diễn từ nhãn phiếu, lịch hoặc nội dung chuyên môn.
- [ ] Mỗi biến động đã chốt nối được tới đúng một lần chuyển `ACTIVE → RELEASED`; lịch sử trước, sau còn nguyên.
- [ ] Nhật ký cùng khóa, cùng nội dung chỉ tham chiếu lại kết quả cũ; khác nội dung được phân loại xung đột, không có biến động mới.
- [ ] Kiểm tra đồng thời `T=R+A`, `R=Σ lượng giữ ACTIVE` và mức thay đổi theo biến động; ghi rõ nguồn gốc số tổng hợp/bản chiếu.
- [ ] Ca sai quyền, sai lượng, sai phiên bản và trạng thái `CLOSED_OTHER` đều có kết quả không ghi thêm lượng và có đường đối soát.
- [ ] Kết quả `APPLIED` chỉ được xác nhận khi trạng thái, lượng, phiên bản, biến động và bằng chứng cùng chốt, không có thành công dở dang.
- [ ] Trạng thái thông báo được tách khỏi trạng thái sổ; bản tin đang chờ không tạo một lần giải phóng hoặc khôi phục lượng nữa.
- [ ] Màn hình và nhật ký chỉ có trường cần thiết theo vai trò; không lộ chi tiết tiền, nội dung kết quả hoặc bí mật xác thực ngoài quyền.
- [ ] Phần tiền đã thu của từng bên giữ đúng dữ kiện, không có kết luận hoàn tiền hay chuyển nghĩa vụ khi thiếu giao dịch tài chính riêng.
- [ ] Các sản phẩm học tập chỉ đối soát lịch sử giả lập bằng `đv-sổ`, không gọi hệ thống thật, không xử lý sản phẩm hay hoạt động chuyên môn thực tế.

## 12. Tóm tắt

Giải phóng lượng giữ chỗ là một biến động có căn cứ trong sổ hành chính: tìm đúng bản ghi còn hoạt động, kiểm tra thông điệp được cho phép, giảm lượng đang giữ đúng một lần và giữ nguyên lịch sử. Lần gửi lại, sai phiên bản và lỗi thông báo không được tạo thêm lượng khả dụng. Trạng thái hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và viện phí vẫn thuộc các vòng đời riêng; sổ giữ chỗ không tự quyết định thay những quy trình đó.

## Tài liệu tham khảo

- [AWS Builders’ Library: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): định danh yêu cầu, tác động của gửi lại và ghi nhận nguyên tử. Bài áp dụng các ý tưởng này cho sổ giữ chỗ trừu tượng, không coi tài liệu là quy trình nghiệp vụ y tế.
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): cơ sở tham khảo về cập nhật đồng thời và mức cô lập. Các trạng thái, quyền và số liệu trong bài là mô hình minh họa riêng.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cấu trúc nhật ký sự kiện, chủ thể, đối tượng, kết quả và giới hạn truy cập để thiết kế dấu vết giải phóng có kiểm soát. Không dùng tài nguyên này thay cho ủy quyền hoặc sổ biến động lượng.
