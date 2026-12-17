# Nhiều hợp đồng hoặc bên bảo hiểm và thứ tự phối hợp chi trả

> **Trọng tâm bài học:** Theo dõi nhiều bản ghi bảo hiểm trên đúng lượt khám và từng dòng chi phí, tách thứ tự phối hợp đã duyệt khỏi thứ tự nhận bằng chứng và ghi nhận tiền. **Nguyên tắc cốt lõi:** Chỉ kích hoạt phân bổ có căn cứ đúng phiên bản; phần chưa xác định phải được giữ riêng, không tự chuyển sang người bệnh để cân tổng.

## Mục tiêu học tập

- Phân biệt bên bảo hiểm, tham chiếu hợp đồng và bản ghi bảo hiểm, kể cả hai hợp đồng cùng một bên.
- Kiểm chứng phạm vi và phụ thuộc phiên bản của thứ tự phối hợp đã phê duyệt mà không suy diễn chính sách ưu tiên.
- Lập bảng trách nhiệm từng dòng có cột chưa xác định và kiểm tra đẳng thức bảo toàn số tiền.
- Đối chiếu trách nhiệm đã xác nhận với sổ thu hoàn mô phỏng mà không chuyển phần chưa nhận sang người bệnh.
- Thiết kế kiểm soát chống trùng, quyền truy cập và tiêu chí nghiệm thu khi gộp hồ sơ, hủy dịch vụ hoặc thay phiên bản kết quả.

## 1. Bài toán phối hợp trong vận hành cơ sở y tế

Một lượt khám có thể liên quan đến nhiều bản ghi bảo hiểm. Các bản ghi đó có thể thuộc những bên bảo hiểm khác nhau, hoặc thuộc nhiều hợp đồng của cùng một bên. Nếu hệ thống chỉ lưu một ô “bảo hiểm thanh toán”, cơ sở y tế khó trả lời được ba câu hỏi: khoản nào đã có căn cứ xác nhận, khoản nào còn chờ, và cùng một dòng dịch vụ có bị phân bổ hai lần hay không.

Trong bài này, **phối hợp chi trả** là quản lý thứ tự xử lý, căn cứ và phân bổ trách nhiệm trên cùng tập chi phí đã được xác định. Người phân tích nghiệp vụ không tự quyết định hợp đồng nào phải đứng trước. Thứ tự sử dụng trong tình huống là **đầu vào giả lập đã được người có thẩm quyền phê duyệt**, được hệ thống tiếp nhận như một dữ kiện nguyên khối. Không suy diễn thứ tự từ tên doanh nghiệp, loại thẻ, người mua hợp đồng, ngày nhập dữ liệu hoặc mức quyền lợi được quảng bá.

Phạm vi bài học là mô hình vận hành trong `BUSINESS_DOMAIN_HEALTHCARE`: liên kết dữ liệu từ đặt lịch, tiếp nhận, lượt khám, chỉ định dịch vụ, trả kết quả đến viện phí và đối soát. Những kỹ thuật BA cơ bản đã có trong BUSINESS_ANALYSIS không được giảng lại ở đây.

Tất cả mã, tổ chức, chứng từ và số tiền bên dưới đều là giả lập. Đây không phải hướng dẫn xác định điều kiện hưởng, diễn giải hợp đồng, áp dụng pháp luật, lập hồ sơ yêu cầu thực tế, thực hiện thanh toán hay đưa ra tư vấn y khoa, tài chính hoặc pháp lý. Không có thông tin người bệnh thật, nội dung chẩn đoán hoặc hướng dẫn điều trị.

## 2. Phân biệt các đối tượng trước khi phân bổ

### 2.1. Hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Điểm liên kết định danh người bệnh giả lập và các bí danh sau gộp | Có hồ sơ không đồng nghĩa đã phát sinh dịch vụ hay khoản phải thu |
| Lịch hẹn | Giữ chỗ dự kiến tại một thời điểm | Hai lịch hẹn không mặc nhiên tạo hai lượt khám hoặc hai khoản phí |
| Lượt khám | Một lần tiếp nhận thực tế theo phạm vi đã xác nhận | Một người có nhiều lượt khám không có nghĩa được dùng chung phương án phân bổ |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể | Chỉ định chưa thực hiện hoặc đã hủy không mặc nhiên là chi phí cuối cùng |
| Kết quả | Sản phẩm thông tin của một dịch vụ, có thể có nhiều phiên bản | Sửa kết quả không tự tạo một dịch vụ mới hoặc một khoản phí mới |
| Dòng chi phí | Giá trị đang được đối soát cho một dịch vụ, có định danh và phiên bản | Dòng trên hai màn hình hoặc hai bộ bằng chứng chưa chắc là hai nghĩa vụ độc lập |

Dòng chi phí cần truy ngược được tới lượt khám và chỉ định đúng đích. Kết quả chỉ được liên kết ở mức cần thiết để kiểm tra sự đầy đủ và phiên bản bằng chứng. Không sao chép nội dung lâm sàng vào bảng phối hợp để làm ví dụ.

### 2.2. Hợp đồng, bản ghi bảo hiểm và bên chịu trách nhiệm

- **Bên bảo hiểm** là tổ chức giả lập được định danh như `PAY-A` hoặc `PAY-B`.
- **Tham chiếu hợp đồng** như `POL-A1` là mã đầu vào giúp phân biệt các quan hệ bảo hiểm. Bài học không đọc hay diễn giải điều khoản của hợp đồng.
- **Bản ghi bảo hiểm gắn người hưởng** như `COV-A1` liên kết đúng người bệnh giả lập với tham chiếu hợp đồng và bên bảo hiểm. Không dùng tên hiển thị làm khóa.
- **Phương án phối hợp** như `COORD-309/v1` xác định phạm vi lượt khám, các dòng chi phí, các bản ghi bảo hiểm tham gia và thứ tự đã được phê duyệt cho chính phạm vi đó.
- **Bản xác nhận trách nhiệm** là bằng chứng giả lập có định danh, phiên bản, dòng chi phí, bản ghi bảo hiểm, số tiền và trạng thái xác nhận. Tài liệu mới tiếp nhận chưa tự trở thành kết luận hiện hành.
- **Phân bổ trách nhiệm** là kết quả đối soát được duyệt: mỗi bên chịu bao nhiêu trên mỗi dòng tại một phiên bản.
- **Bản ghi thu hoặc hoàn mô phỏng** phản ánh dòng tiền trong bộ dữ liệu học tập. Nó không thay thế bản xác nhận trách nhiệm.

Một bên bảo hiểm có thể xuất hiện qua `COV-A1` và `COV-A2`. Không gộp chúng chỉ vì cùng `PAY-A`; cũng không tự cộng hạn mức hoặc tự coi cả hai đều được sử dụng. Nếu danh sách phối hợp đã duyệt chỉ chứa `COV-A1`, việc phát hiện `COV-A2` chỉ tạo một điểm cần làm rõ, không tự thêm nguồn phân bổ.

## 3. Hợp đồng dữ liệu của thứ tự phối hợp

### 3.1. Thứ tự là đầu vào theo phạm vi, không phải quy tắc do màn hình suy đoán

Trong tình huống học tập, đầu vào đã phê duyệt có dạng:

```text
coordination_ref: COORD-309/v1
scope: lượt khám LK-309; các dòng D1/v1, D2/v1, D3/v1
expense_model: bù đắp cùng chi phí dịch vụ
ordered_coverages: [COV-A1, COV-B1]
approval_ref: APR-ORDER-309/v1
state: APPROVED
```

Danh sách `[COV-A1, COV-B1]` là dữ kiện giả lập được cung cấp sẵn. Bài học không giải thích vì sao A đứng trước B, không biến danh sách này thành chính sách ưu tiên chung và không áp dụng nó sang lượt khám khác.

Trước khi dùng phương án, hệ thống kiểm tra sự nhất quán dữ liệu:

1. Có đủ tham chiếu phê duyệt và phiên bản theo quy trình mô phỏng.
2. Phạm vi người bệnh, lượt khám và các dòng chi phí khớp nhau.
3. Không lặp cùng một bản ghi bảo hiểm trong danh sách.
4. Bằng chứng của bước sau tham chiếu đúng kết quả bước trước mà phương án yêu cầu.
5. Không có phương án mới hơn đã thay thế phương án đang định dùng.

Các kiểm tra này xác minh đầu vào của quy trình, không xác minh điều kiện hưởng bảo hiểm. Nếu đầu vào thiếu, mâu thuẫn hoặc chưa được duyệt, dừng việc chốt phân bổ và chuyển yêu cầu làm rõ đến vai trò được phân công. Không chọn ngẫu nhiên một thứ tự để tiếp tục.

### 3.2. Ba thứ tự khác nhau

| Loại thứ tự | Ví dụ | Cách xử lý |
|---|---|---|
| Thứ tự phối hợp đã duyệt | A trước B trong `COORD-309/v1` | Dùng để kiểm tra quan hệ phụ thuộc giữa các bằng chứng |
| Thứ tự nhận thông điệp | B đến hệ thống trước A do độ trễ mô phỏng | Lưu sự kiện tiếp nhận; B có thể phải chờ bằng chứng đúng phiên bản của A |
| Thứ tự thu tiền mô phỏng | Sổ giả lập ghi tiền của B trước A | Không dùng để đảo thứ tự phối hợp hoặc sửa trách nhiệm đã duyệt |

Thứ tự không đồng nghĩa với số tiền. A đứng trước không có nghĩa A chịu toàn bộ, B chịu toàn bộ phần còn lại, hay người bệnh luôn chịu số dư cuối cùng. Mỗi khoản được xác nhận phải có căn cứ riêng trong dữ liệu giả lập.

### 3.3. Giới hạn của mô hình chống phân bổ trùng

Bài dùng mô hình **bù đắp cùng một chi phí**, với tổng trách nhiệm không vượt giá trị thuần của dòng dịch vụ. Nếu đầu vào nói đến một khoản quyền lợi độc lập không dùng để bù dòng chi phí đó, không tự đưa khoản ấy vào cùng sổ để cộng trừ. Cần phân loại đầu vào đã được thẩm quyền xác nhận hoặc chuyển ra ngoài phạm vi mô hình này. Bài học không kết luận về quyền lợi của sản phẩm bảo hiểm thực tế nào.

## 4. Mô hình dữ liệu tối thiểu để có thể đối soát lại

| Nhóm dữ liệu | Trường cần thể hiện | Mục đích |
|---|---|---|
| Phạm vi hồ sơ | `coordination_id`, người bệnh chuẩn, bí danh, `encounter_id` | Ngăn liên kết nhầm lượt khám hoặc tạo lại hồ sơ phối hợp sau gộp |
| Phạm vi dịch vụ | `charge_line_id`, `service_order_id`, phiên bản, trạng thái, tiền thuần, đơn vị tiền | Đối soát từng dòng thay vì chỉ tổng hóa đơn |
| Các bên tham gia | `coverage_id`, tham chiếu hợp đồng, `payer_id` | Phân biệt hai hợp đồng cùng bên bảo hiểm |
| Phương án | phiên bản, danh sách có thứ tự, phạm vi, tham chiếu phê duyệt | Tái dựng được thứ tự đã sử dụng |
| Bằng chứng | mã nguồn, phiên bản, dòng và bảo hiểm liên quan, trạng thái, thời điểm tiếp nhận | Phân biệt bản mới, bản trùng và bản lỗi thời |
| Phụ thuộc | phiên bản kết quả bước trước, phiên bản dòng, phiên bản kết quả dịch vụ nếu cần | Phát hiện khi kết luận sau đang dựa trên dữ kiện cũ |
| Trách nhiệm | dòng, bản ghi bảo hiểm hoặc người bệnh, số tiền, phiên bản phân bổ | Trả lời rõ mỗi bên chịu phần nào |
| Chưa xác định | số tiền còn chờ, lý do, vai trò xử lý tiếp | Không đẩy phần chưa rõ sang người bệnh |
| Dòng tiền mô phỏng | mã sự kiện, bên nộp/nhận, khoản thu/hoàn, phân bổ liên quan | Tách trách nhiệm khỏi việc đã nhận tiền hay chưa |
| Kiểm soát thay đổi | phiên bản kỳ vọng, sự kiện nguồn, người duyệt, lý do, quan hệ thay thế | Chống ghi đè và cộng trùng |

Không dùng một trường trạng thái cho tất cả các chiều. Ví dụ, dòng dịch vụ đã hoàn thành nhưng bằng chứng trách nhiệm của B vẫn chờ; trách nhiệm của A đã duyệt nhưng tiền của A trong sổ mô phỏng mới nhận một phần. Cả ba thông tin cùng tồn tại mà không mâu thuẫn.

## 5. Bảo toàn số tiền và biểu diễn phần chưa biết

Với một dòng `i` tại phiên bản đang xét `v`, quy ước:

- `N(i,v)`: giá trị thuần của dòng trong phạm vi mô hình.
- `A(i,c,v)`: trách nhiệm đã xác nhận của bản ghi bảo hiểm `c`.
- `P(i,v)`: trách nhiệm người bệnh đã được xác nhận rõ trong dữ liệu giả lập.
- `U(i,v)`: phần chưa xác định bên chịu trách nhiệm.

```text
N(i,v) = tổng A(i,c,v) + P(i,v) + U(i,v)

Trong bản chụp phân bổ hiện hành:
N, A, P, U >= 0
Một dòng chỉ được coi là đã phân bổ đầy đủ khi U = 0
và toàn bộ căn cứ, phụ thuộc, phê duyệt của phiên bản đều hợp lệ.
```

`U = 0` một mình chưa chứng minh phân bổ đúng. Tổng bằng tiền nhưng dùng nhầm lượt khám, hai lần cùng bằng chứng hoặc phương án đã bị thay thế vẫn là sai.

Ví dụ, D1 có giá trị 1.200.000 VND; A mới được xác nhận 900.000 VND; B và người bệnh chưa có xác nhận. Khi đó bảng hiện hành phải thể hiện:

| Giá trị dòng | A đã xác nhận | B đã xác nhận | Người bệnh đã xác nhận | Chưa xác định |
|---:|---:|---:|---:|---:|
| 1.200.000 | 900.000 | 0 | 0 | 300.000 |

Số 0 của B ở đây có nghĩa **chưa có khoản được xác nhận trong bản chụp**, không có nghĩa B đã bị xác nhận không chịu trách nhiệm. Cần thêm trạng thái “đang chờ” để người đọc không hiểu sai.

Phần dư 300.000 VND không tự trở thành nghĩa vụ người bệnh. Khi dữ liệu giả lập tiếp tục xác nhận B chịu 200.000 VND và người bệnh chịu 100.000 VND, phiên bản phân bổ mới mới thể hiện `U = 0`.

Nếu một bằng chứng đưa ra số làm tổng vượt giá trị dòng, ghi nhận xung đột và không kích hoạt bản phân bổ đó. Không tự cắt bớt số tiền của B để làm tổng đẹp, vì làm vậy đã sửa nội dung xác nhận mà không có căn cứ mới. Nếu có giảm giá, điều chỉnh hoặc bên tài trợ khác trong tình huống khác, mô hình phải bổ sung thành phần rõ ràng; không giấu chúng trong phần người bệnh.

Số tiền ví dụ dùng VND nguyên. Không dùng số thực nhị phân để cộng tiền. Nếu bộ dữ liệu khác có quy tắc làm tròn, quy tắc và phiên bản phải được cấp sẵn; không tự đặt cách làm tròn khi còn thiếu đầu vào.

## 6. Luồng phối hợp và các điểm dừng

```mermaid
flowchart TD
    A[Chốt phạm vi lượt khám và dòng chi phí] --> B{Có phương án phối hợp đã duyệt?}
    B -->|Chưa hoặc mâu thuẫn| H[Giữ phần chưa xác định và yêu cầu làm rõ]
    B -->|Có| C[Tiếp nhận bằng chứng có định danh và phiên bản]
    C --> D{Đúng đích và đủ phụ thuộc?}
    D -->|Chưa| H
    D -->|Đủ| E[Đối soát từng dòng và chống lặp]
    E --> F{Tổng bảo toàn và có phê duyệt?}
    F -->|Không| H
    F -->|Có| G[Kích hoạt một phiên bản phân bổ hiện hành]
    G --> I[Đối chiếu riêng với sổ thu hoàn giả lập]
    G --> J{Có thay đổi dòng hoặc bằng chứng?}
    J -->|Có| K[Mở phiên bản mới và đánh dấu phần phụ thuộc cần rà lại]
    K --> C
```

Quy trình vận hành mô phỏng gồm các bước:

1. **Khóa phạm vi đối soát:** xác định đúng người bệnh, lượt khám, chỉ định, dòng chi phí và phiên bản; không lấy lịch hẹn làm nguồn phát sinh phí.
2. **Gắn phương án đã duyệt:** giữ cả tham chiếu và danh sách thứ tự của phương án, không chỉ lưu một con số “ưu tiên”.
3. **Tiếp nhận bằng chứng:** ghi nhận nguyên trạng bản nhận được, vai trò tiếp nhận và phiên bản nguồn. Một sự kiện đến chưa đồng nghĩa nội dung đã được chấp nhận.
4. **Kiểm tra phụ thuộc:** bước của B cần căn cứ nào của A thì phải trỏ đúng bản đó. Nếu bản A thay đổi, B có thể cần được xác nhận lại.
5. **Lập bản đối soát dự thảo:** thể hiện riêng A, B, người bệnh và phần chưa xác định trên từng dòng; kiểm tra mọi dòng trước khi cộng tổng.
6. **Duyệt và kích hoạt phiên bản:** người có quyền duyệt xem chênh lệch và căn cứ; chỉ có một bản hiện hành cho cùng phạm vi. Bản cũ còn đọc được dưới nhãn lịch sử.
7. **Đối chiếu dòng tiền mô phỏng:** so với trách nhiệm đã duyệt, chỉ ra phần còn phải đối soát hoặc hoàn giả lập; không thay phân bổ để khớp số thu.
8. **Theo dõi thay đổi:** hủy dịch vụ, sửa bằng chứng hoặc đổi phương án tạo phiên bản mới, không ghi đè lịch sử.

“Đã phân bổ đầy đủ” mô tả trách nhiệm trong mô hình; “đã đối chiếu tiền đủ” mô tả sổ thu hoàn giả lập. Hai trạng thái không thay thế nhau.

## 7. Sản phẩm mẫu: hai bên bảo hiểm trên một lượt khám

### 7.1. Dữ liệu định danh và phạm vi

Người bệnh giả lập `SIM-NB-309` có hai hồ sơ `HS-309A` và `HS-309B`. Bộ phận quản trị dữ liệu đã kiểm tra và phê duyệt gộp bằng `MERGE-309/v1`; `HS-309B` được giữ làm bí danh có lịch sử, không bị xóa dấu vết. Việc gộp không tạo mới hay nhân đôi dòng chi phí.

Hai lịch hẹn `LH-309A` và `LH-309B` bị trùng khung giờ trong dữ liệu học tập. Sau kiểm tra thủ công, lịch B bị hủy với lý do đặt trùng. Chỉ lịch A đi tới lượt khám `LK-309`. Lịch B không có lượt khám, chỉ định hoặc dòng chi phí, nên không được đưa vào hồ sơ phối hợp để đòi phân bổ lần thứ hai.

Phương án đã phê duyệt `COORD-309/v1` chứa hai bản ghi:

| Thứ tự đầu vào | Bản ghi bảo hiểm | Tham chiếu hợp đồng | Bên bảo hiểm |
|---:|---|---|---|
| 1 | COV-A1 | POL-A1 | PAY-A |
| 2 | COV-B1 | POL-B1 | PAY-B |

Một bản ghi khác `COV-A2` của `PAY-A` xuất hiện trong thông tin tiếp nhận nhưng chưa có trong phương án. Nó ở trạng thái “chờ làm rõ phạm vi”, không có số tiền được phân bổ. Không suy luận từ `POL-A2` rằng người bệnh có thêm một khoản bù đắp.

### 7.2. Bản phân bổ v1 đã có đầy đủ bằng chứng giả lập

Các dịch vụ chỉ được đặt mã, không có chỉ định lâm sàng hoặc nội dung kết quả. Tại v1, D1 và D2 đã hoàn thành; D3 đã phát sinh dòng phí nhưng sau đó sẽ được hủy trong nhánh biến động ở mục 8. Mọi số trong bảng là **số xác nhận đầu vào giả lập**, không được tính từ tỷ lệ hợp đồng thực tế.

Đơn vị: VND.

| Dòng | Chỉ định | Giá trị thuần v1 | PAY-A qua COV-A1 | PAY-B qua COV-B1 | Người bệnh | Chưa xác định |
|---|---|---:|---:|---:|---:|---:|
| D1 | ORD-309-1 | 1.200.000 | 900.000 | 200.000 | 100.000 | 0 |
| D2 | ORD-309-2 | 800.000 | 400.000 | 300.000 | 100.000 | 0 |
| D3 | ORD-309-3 | 400.000 | 100.000 | 200.000 | 100.000 | 0 |
| **Tổng** | | **2.400.000** | **1.400.000** | **700.000** | **300.000** | **0** |

Bằng chứng A là `EV-A-309/v1`, B là `EV-B-309/v1`, và xác nhận phần người bệnh là `EV-P-309/v1`. Các mã này chỉ là tài liệu giả lập của bài tập. `EV-B-309/v1` ghi rõ đã dựa trên `EV-A-309/v1` và tập dòng v1; không chỉ viết chung chung “đã xem kết quả trước”. Bản phân bổ `ALLOC-309/v1` lưu đủ các tham chiếu này cùng `COORD-309/v1` và phê duyệt mô phỏng `APR-ALLOC-309/v1`.

Kiểm tra từng dòng:

```text
D1: 900.000 + 200.000 + 100.000 = 1.200.000
D2: 400.000 + 300.000 + 100.000 =   800.000
D3: 100.000 + 200.000 + 100.000 =   400.000
Tổng: 1.400.000 + 700.000 + 300.000 = 2.400.000
```

Không kiểm tra tổng một mình. Nếu D1 bị phân bổ thừa 100.000 VND và D2 thiếu 100.000 VND, tổng hồ sơ vẫn bằng nhau nhưng trách nhiệm từng dòng đã sai.

### 7.3. Tiền trong sổ mô phỏng tại v1

Bộ dữ liệu có các bản ghi thu giả lập đã được cung cấp sẵn: A là 900.000 VND, B là 500.000 VND và người bệnh là 300.000 VND. Không có thao tác chuyển tiền nào được thực hiện trong bài.

| Bên | Trách nhiệm v1 | Thu mô phỏng | Chênh lệch chưa nhận trong mô phỏng |
|---|---:|---:|---:|
| PAY-A | 1.400.000 | 900.000 | 500.000 |
| PAY-B | 700.000 | 500.000 | 200.000 |
| Người bệnh | 300.000 | 300.000 | 0 |
| **Tổng** | **2.400.000** | **1.700.000** | **700.000** |

Các khoản chênh lệch này không được chuyển sang cột người bệnh chỉ vì tiền bảo hiểm chưa xuất hiện trong sổ mô phỏng. Trách nhiệm vẫn theo bản phân bổ được duyệt, còn việc đối soát tiền có trạng thái riêng.

### 7.4. Ba quyết định thiết kế cần giữ trong sản phẩm

1. **Khóa theo lượt khám, dòng và bản ghi bảo hiểm:** các mã `LK-309`, D1–D3 và `COV-A1`/`COV-B1` giữ nguyên qua các phiên bản. Nhờ đó, gộp hồ sơ chỉ thay quan hệ định danh, không nhân đôi dòng hay làm mất khả năng phân biệt hai hợp đồng cùng bên bảo hiểm.
2. **Tách bản chụp trách nhiệm khỏi sổ thu hoàn:** `ALLOC-309/v1` trả lời ai chịu khoản nào, còn sổ mô phỏng giải thích khoản nào đã ghi nhận. Cách tách này giữ được chênh lệch 700.000 VND ở v1 mà không làm sai phần người bệnh 300.000 VND.
3. **Lưu phụ thuộc theo phiên bản và duyệt tại điểm kích hoạt:** B phải tham chiếu đúng bản của A và tập dòng đã dùng. Vì vậy, một thông điệp đúng về số học nhưng dựa trên bằng chứng cũ vẫn bị giữ lại để rà soát, thay vì âm thầm thay bản hiện hành.

## 8. Hai biến động buộc phải quản lý phiên bản

### 8.1. Hủy D3 sau khi đã có bản ghi thu của người bệnh

Đầu vào mới `CANCEL-D3/v1` xác nhận D3 bị hủy; dữ liệu điều chỉnh đã được phê duyệt để giá trị thuần D3 từ 400.000 VND về 0. Đây là sự kiện nghiệp vụ giả lập, không phải hướng dẫn quyết định một dịch vụ thực tế có được hoàn phí hay không.

Không xóa D3 hay sửa trực tiếp bảng v1. Bản thay đổi của `ALLOC-309/v2` liên kết với bản v1 và đảo phần trách nhiệm D3:

| Thành phần thay đổi so với v1 | PAY-A | PAY-B | Người bệnh | Tổng |
|---|---:|---:|---:|---:|
| Đảo trách nhiệm của D3 | -100.000 | -200.000 | -100.000 | -400.000 |

Dấu âm chỉ nằm trong **nhật ký thay đổi**. Bản chụp phân bổ hiện hành v2 có D3 bằng 0, không có trách nhiệm âm:

| Dòng | Giá trị thuần v2 | PAY-A | PAY-B | Người bệnh | Chưa xác định |
|---|---:|---:|---:|---:|---:|
| D1 | 1.200.000 | 900.000 | 200.000 | 100.000 | 0 |
| D2 | 800.000 | 400.000 | 300.000 | 100.000 | 0 |
| D3 đã hủy | 0 | 0 | 0 | 0 | 0 |
| **Tổng** | **2.000.000** | **1.300.000** | **500.000** | **200.000** | **0** |

Bộ dữ liệu tiếp tục cung cấp bản ghi hoàn giả lập 100.000 VND cho người bệnh, có tham chiếu phần thu D3 và điều chỉnh v2. Sau khi bản ghi giả lập này được đối chiếu, số liệu là:

```text
Thu mô phỏng ban đầu                          1.700.000
Trừ hoàn mô phỏng cho phần D3 của người bệnh     100.000
Thu thuần mô phỏng                            1.600.000
Chênh lệch còn chưa nhận của A                  400.000
Giá trị thuần v2                              2.000.000
```

Trong v2, A có trách nhiệm 1.300.000 VND và đã có bản ghi nhận 900.000 VND; B có trách nhiệm 500.000 VND và bản ghi nhận 500.000 VND; người bệnh chịu 200.000 VND và thu thuần sau hoàn giả lập cũng là 200.000 VND.

Nếu mới có phê duyệt hoàn nhưng chưa có bản ghi hoàn mô phỏng được đối chiếu, phải thể hiện riêng “hoàn đang chờ 100.000 VND”. Không mô tả đã hoàn xong và không tự giảm số đã nhận. Tiếp nhận lại `CANCEL-D3/v1` hoặc cùng mã hoàn không được tạo lần đảo hay lần hoàn thứ hai.

### 8.2. Kết quả D2 có phiên bản điều chỉnh

Sau v2, kết quả của D2 đổi từ `KQ-D2/v1` sang `KQ-D2/v2` do một điều chỉnh thông tin giả lập. Không đưa nội dung lâm sàng vào bài. Sự kiện này không đổi chỉ định `ORD-309-2`, không tạo thêm dịch vụ và không tự thay đổi giá trị 800.000 VND.

Nếu bằng chứng phân bổ D2 có phụ thuộc vào `KQ-D2/v1`, đánh dấu phần liên quan “cần xác nhận lại bằng chứng”. Bản phân bổ v2 vẫn được giữ để giải thích lịch sử, nhưng màn hình hiện hành phải cảnh báo phần phụ thuộc đã thay đổi, không hiển thị nó như kết luận hoàn toàn cập nhật.

Trong nhánh học tập này, bộ bằng chứng mới `EV-A-309/v3`, `EV-B-309/v3`, `EV-P-309/v3` và phê duyệt mới xác nhận số phân bổ không đổi sau khi tham chiếu `KQ-D2/v2`; B tham chiếu đúng bản mới của A. Khi đó kích hoạt `ALLOC-309/v3`, thay thế v2 trong góc nhìn hiện hành. Tổng vẫn là A 1.300.000 VND, B 500.000 VND, người bệnh 200.000 VND, chưa xác định 0. Không ghi thêm khoản thu hoặc hoàn chỉ vì số phiên bản tăng.

Nếu xác nhận mới chưa đến, kết quả đúng là còn điểm chờ rà soát, không phải tự đặt số mới. Việc điều chỉnh kết quả và việc điều chỉnh trách nhiệm là hai chuỗi trạng thái có liên kết, không phải một thao tác ghi đè duy nhất.

### 8.3. Bộ đầu ra nghiệm thu đầu-cuối của sản phẩm mẫu

Sau các sự kiện ở mục 7–8, gói đối soát học tập gồm: quan hệ hồ sơ chuẩn và bí danh đã duyệt; lịch A nối đến `LK-309`, lịch B hủy do trùng; bảng từng dòng v1 và v2; bản v3 giữ nguyên các số của v2 nhưng tham chiếu bằng chứng mới; sổ thu hoàn và nhật ký chuyển phiên bản. Mỗi phần phải tra được mã nguồn, người duyệt mô phỏng và quan hệ thay thế, không chỉ có một tổng cuối.

| Điểm chốt | Giá trị thuần | PAY-A | PAY-B | Người bệnh | Chưa xác định | Thu thuần mô phỏng | Điều kiện hiển thị |
|---|---:|---:|---:|---:|---:|---:|---|
| ALLOC-309/v1 | 2.400.000 | 1.400.000 | 700.000 | 300.000 | 0 | 1.700.000 | Căn cứ v1 đầy đủ; chưa nhận 700.000 |
| ALLOC-309/v2 sau đối chiếu hoàn D3 | 2.000.000 | 1.300.000 | 500.000 | 200.000 | 0 | 1.600.000 | D3 bằng 0; chưa nhận 400.000 của A |
| v2 khi KQ-D2/v2 mới đến, chưa xác nhận lại | 2.000.000 | 1.300.000 | 500.000 | 200.000 | 0 | 1.600.000 | Giữ số để truy vết, cảnh báo D2 cần rà lại; không gọi là đã cập nhật đầy đủ |
| ALLOC-309/v3 sau xác nhận lại | 2.000.000 | 1.300.000 | 500.000 | 200.000 | 0 | 1.600.000 | Bằng chứng v3 và phê duyệt mới hợp lệ; v2 thành lịch sử |

Đơn vị trong bảng là VND. Dòng cảnh báo không khẳng định số phân bổ mới đã được duyệt; nó thể hiện trạng thái của bản đang giữ khi phụ thuộc đổi.

| Mã | Cho trước (Given) | Khi (When) | Kết quả cần đạt (Then) |
|---|---|---|---|
| AC-01 | Gộp HS-309B đã duyệt và lịch B đã hủy | Mở đối soát LK-309 | D1–D3 xuất hiện một lần, truy được bí danh; không sinh tập phí từ lịch B |
| AC-02 | COV-A2 chưa có trong phương án | Tiếp nhận thông tin COV-A2 | Giữ chờ làm rõ, không cộng nguồn phân bổ hoặc tự đổi thứ tự |
| AC-03 | ALLOC-309/v1 có căn cứ hợp lệ | Đối chiếu số trách nhiệm và số thu | Hiển thị riêng tổng 2.400.000 và thu 1.700.000; không cộng 700.000 thiếu vào người bệnh |
| AC-04 | CANCEL-D3/v1 và điều chỉnh đã duyệt | Kích hoạt v2 rồi nhận lại cùng sự kiện | Chỉ một lần đảo 400.000 trong lịch sử; D3 hiện hành bằng 0; không lặp hoàn |
| AC-05 | Hoàn 100.000 mới được duyệt, chưa có bản ghi hoàn đối chiếu | Xem sổ mô phỏng | Hiển thị hoàn chờ 100.000, chưa giảm thu; chỉ sau sự kiện hoàn hợp lệ mới còn thu thuần 1.600.000 |
| AC-06 | B cũ phụ thuộc A/v1 nhưng nhánh mới cần A/v3 | Bằng chứng cũ đến muộn | Lưu dấu tiếp nhận, giữ chờ rà soát và không ghi đè bản hiện hành |
| AC-07 | KQ-D2/v2 thay KQ-D2/v1, sau đó đủ xác nhận mới | Duyệt ALLOC-309/v3 | Tra được liên kết KQ mới và bằng chứng v3; số tiền giữ như v2, không phát sinh thu/hoàn chỉ vì đổi phiên bản |

Nhánh ngoại lệ AC-05 và AC-06 là điểm dừng có đầu ra rõ ràng: trạng thái chờ, nguyên nhân và vai trò xử lý. Không dùng số tiền đã cân hay thứ tự thông điệp đến để vượt điểm dừng.

## 9. Chống trùng, cập nhật đồng thời và bằng chứng đến muộn

### 9.1. Chống trùng đúng cấp độ

| Tình huống | Kiểm soát cần có |
|---|---|
| Hai lịch hẹn nhưng chỉ một lượt khám | Xử lý trùng lịch độc lập; không tạo hai tập chi phí từ hai mã lịch |
| Hai hồ sơ đã gộp cùng trỏ tới D1 | Dùng định danh dòng ổn định và quan hệ bí danh; không sao chép D1 sang hồ sơ chuẩn |
| Một bản bảo hiểm được nhập hai lần | Dò trùng bằng định danh có ngữ cảnh; không tự gộp chỉ theo tên bên bảo hiểm |
| Bằng chứng B được tiếp nhận lại | Nhận diện cùng mã nguồn, phiên bản và nội dung; trả kết quả tiếp nhận cũ thay vì cộng tiền |
| Cùng mã và phiên bản nhưng nội dung khác | Cô lập xung đột, giữ cả dấu vết tiếp nhận, không chọn bản tới sau làm đúng |
| Hai bản phân bổ cùng muốn hiện hành | Kiểm tra phiên bản kỳ vọng khi kích hoạt; bản dựa trên phiên bản cũ phải rà lại |
| Sự kiện hủy hoặc hoàn được gửi lại | Nhận diện sự kiện nguồn đã xử lý và liên kết điều chỉnh đã tồn tại |

Khóa chống lặp của tiếp nhận bằng chứng cần bao gồm ngữ cảnh nguồn, mã sự kiện hoặc tài liệu, phiên bản và hồ sơ liên quan. Khóa này khác với khóa phân bổ hiện hành theo phạm vi, dòng và bản ghi bảo hiểm. Khóa chống lặp không thay thế kiểm tra tổng tiền giữa nhiều bản ghi bảo hiểm khác nhau.

### 9.2. Không lấy thời điểm nhận làm quy tắc thay thế

Giả sử thông điệp B dựa trên A/v1 đến sau khi phương án đang dùng A/v3. Hệ thống lưu được lịch sử tiếp nhận nhưng không dùng B cũ để ghi đè số hiện hành hoặc coi là xác nhận cho A/v3. Nếu thiếu thông tin phiên bản phụ thuộc, đưa vào hàng đợi làm rõ thay vì đoán.

Trường hợp hai nhân viên cùng lập bản mới từ v2: người thứ nhất đã kích hoạt v3; người thứ hai không được kích hoạt bản dự thảo cũ lên trên v3 mà không so lại thay đổi. Cần so phiên bản dữ liệu nguồn và phiên bản phân bổ kỳ vọng tại điểm duyệt, không chỉ kiểm tra ở lúc mở màn hình.

Với sửa đổi A làm thay đổi phần dư của dòng, mọi kết luận B phụ thuộc vào A cũ phải được đánh giá lại. Việc phần dư vẫn đủ về mặt số học không chứng minh B cũ còn áp dụng được.

## 10. Quyền truy cập và trách nhiệm phê duyệt

| Vai trò trong mô hình | Được làm trong phạm vi được giao | Không mặc nhiên được làm |
|---|---|---|
| Tiếp nhận | Ghi tham chiếu người bệnh, lịch, bảo hiểm và trạng thái cần kiểm tra | Quyết định thứ tự hoặc chốt trách nhiệm |
| Chuyên viên phối hợp | Liên kết bằng chứng, lập bản đối soát dự thảo và yêu cầu làm rõ | Tự đổi đầu vào ưu tiên hay sửa bằng chứng nguồn |
| Người duyệt được phân công | Duyệt phương án, chênh lệch và phiên bản trong phạm vi quyền | Duyệt vượt phạm vi hoặc bỏ qua xung đột không có căn cứ |
| Nhân sự đối soát viện phí | Xem trách nhiệm được duyệt và đối chiếu sổ thu hoàn mô phỏng | Sửa trách nhiệm để làm khớp số tiền đã ghi nhận |
| Quản trị định danh | Thực hiện gộp hồ sơ đã được phê duyệt, giữ bí danh và liên kết | Đổi trách nhiệm của các bên chỉ vì gộp hồ sơ |
| Kiểm tra nội bộ | Xem lịch sử phù hợp mục đích và phạm vi kiểm tra | Xem toàn bộ nội dung người bệnh hoặc hợp đồng không liên quan |
| Kênh trao đổi giả lập của từng bên | Tiếp cận đúng tập dữ liệu đã được cho phép cho bên đó | Tự xem toàn bộ bằng chứng của bên khác |

Quyền xem thông tin bảo hiểm không đồng nghĩa quyền xem toàn bộ kết quả dịch vụ. Màn hình phối hợp chỉ cần mã kết quả và phiên bản khi đó là căn cứ phụ thuộc. Quyền xuất hoặc chia sẻ dữ liệu cũng cần được kiểm soát riêng, không suy ra từ quyền xem.

Lịch sử thay đổi cần trả lời được: ai tiếp nhận, ai lập bản dự thảo, ai duyệt, dùng nguồn nào, đổi từ phiên bản nào sang phiên bản nào, lý do gì và tác động đến dòng nào. Nhật ký truy cập cần ghi nhận cả các quyết định cho phép hoặc từ chối có liên quan; không để người lập bản phân bổ tự xóa dấu vết của mình.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong tình huống | Cách thiết kế lại |
|---|---|---|
| Lưu thứ tự chỉ theo người bệnh | Dùng nhầm phương án giữa nhiều lượt khám | Gắn thứ tự với phạm vi và phiên bản phê duyệt |
| B đến trước nên được coi là bên thứ nhất | Quan hệ phụ thuộc không còn đúng | Tách thứ tự nhận và thứ tự phối hợp |
| Cộng tất cả hạn mức hoặc mọi số xác nhận | Có thể phân bổ trùng cùng chi phí | Đối soát trên từng dòng, từng bản ghi, đúng phạm vi mô hình |
| Thấy tổng còn dư thì tự chuyển sang người bệnh | Phần chưa biết bị trình bày như nghĩa vụ đã xác nhận | Giữ cột chưa xác định và lý do chờ |
| Bằng chứng lỗi thì âm thầm cắt tiền B | Tổng đúng nhưng sửa sai căn cứ nguồn | Chặn kích hoạt và yêu cầu căn cứ được sửa đúng thẩm quyền |
| Chỉ lưu tổng tiền bảo hiểm | Không phân biệt PAY-A và PAY-B khi hủy D3 | Lưu trách nhiệm theo dòng và bản ghi bảo hiểm |
| Hủy D3 bằng cách xóa dòng | Không giải thích được hoàn 100.000 VND | Giữ dòng hủy, bản cũ và liên kết điều chỉnh |
| Thay kết quả rồi vẫn coi mọi bằng chứng cũ là cập nhật | Mất dấu phụ thuộc của D2 | Đánh dấu cần rà lại và kích hoạt bản mới sau xác nhận |
| Gộp hồ sơ bằng cách chép toàn bộ giao dịch | D1 bị tính hai lần | Giữ định danh giao dịch ổn định và bí danh hồ sơ |
| Trộn trách nhiệm với tiền đã nhận | Thiếu tiền của A bị biến thành tiền người bệnh chịu | Hai bảng trạng thái và hai phép đối soát riêng |

## Bài thực hành

Bốn bài dùng các bộ dữ liệu giả lập độc lập, không cộng số tiền giữa các bài hoặc với `LK-309`. Thứ tự nếu được cung cấp đều là đầu vào hành chính đã duyệt, không phải kết luận về chính sách bảo hiểm thực tế. Chỉ lập sản phẩm phân tích, không tạo hay gửi hồ sơ thực, không thực hiện giao dịch.

### Bài 1. Đối soát phần chưa xác định và thông điệp lặp

Dùng một hồ sơ giả lập khác, không cộng với `LK-309`. Hai dòng X1 và X2 có giá trị lần lượt 900.000 VND và 600.000 VND. Phương án `COORD-X/v1` đã được phê duyệt, thứ tự đầu vào là `[COV-Q1, COV-R1]`; không cần và không được suy ra chính sách tạo ra thứ tự đó.

Bằng chứng hiện có:

- Q xác nhận X1 là 500.000 VND, X2 là 300.000 VND.
- R xác nhận X1 là 250.000 VND; X2 đang chờ bằng chứng phụ thuộc, chưa có số được xác nhận.
- Người bệnh đã được xác nhận chịu X1 là 150.000 VND; phần X2 chưa xác định.
- Sổ thu mô phỏng: Q 600.000 VND, R 250.000 VND, người bệnh 150.000 VND. Không có hoàn.

Yêu cầu:

1. Lập bảng trách nhiệm hiện tại có cột chưa xác định cho từng dòng và tổng hồ sơ.
2. Giải thích vì sao số tiền còn thiếu trong sổ thu không đồng nhất với phần chưa xác định trách nhiệm.
3. Một thông điệp mới của R đề nghị phân bổ X2 là 400.000 VND, vẫn trên cùng dòng 600.000 VND đã có Q 300.000 VND. Cần phản ánh trạng thái nào, có tự cắt còn 300.000 VND hay không?
4. Nếu thông điệp X1 của R được nhận lại với cùng mã, phiên bản và nội dung, những số nào được phép thay đổi?

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Đơn vị: VND.

| Dòng | Giá trị | Q đã xác nhận | R đã xác nhận | Người bệnh đã xác nhận | Chưa xác định |
|---|---:|---:|---:|---:|---:|
| X1 | 900.000 | 500.000 | 250.000 | 150.000 | 0 |
| X2 | 600.000 | 300.000 | 0, đang chờ | 0, chưa xác định | 300.000 |
| **Tổng** | **1.500.000** | **800.000** | **250.000** | **150.000** | **300.000** |

Tổng trách nhiệm đã xác nhận là 1.200.000 VND. Sổ thu mô phỏng là 1.000.000 VND, chênh lệch so với trách nhiệm đã xác nhận là 200.000 VND của Q. Ngoài ra có 300.000 VND chưa xác định trách nhiệm trên X2. Vì thế, 1.500.000 = 1.000.000 đã ghi nhận thu mô phỏng + 200.000 chênh lệch trên phần đã xác nhận + 300.000 chưa xác định. Không gán 500.000 VND còn lại cho người bệnh.

Đề nghị 400.000 VND của R trên X2 tạo tổng 700.000 VND khi cộng Q, vượt giá trị dòng 600.000 VND. Lưu sự kiện tiếp nhận với trạng thái xung đột, không kích hoạt bản phân bổ mới và không tự sửa đề nghị xuống 300.000 VND. Giữ bản chụp hợp lệ trước đó cùng cảnh báo chờ làm rõ.

Thông điệp lặp của R trên X1 không thay đổi trách nhiệm, số tiền thu mô phỏng hay tổng hồ sơ. Nhật ký tiếp nhận có thể ghi thêm một lần nhận trùng, liên kết đến kết quả xử lý đã tồn tại.

</details>

### Bài 2. Hủy dịch vụ đã có thu mô phỏng

Một lượt khám độc lập `LK-Y` có một dòng `Y1/v1` giá trị 700.000 VND. Phương án `COORD-Y/v1` đã duyệt chứa thứ tự `[COV-M1, COV-N1]`. Bằng chứng hợp lệ xác nhận M chịu 400.000, N chịu 200.000 và người bệnh chịu 100.000 VND; phần chưa xác định bằng 0. Chỉ người bệnh có bản ghi thu mô phỏng 100.000 VND; M và N chưa có bản ghi thu.

Sự kiện `CANCEL-Y1/v1` và điều chỉnh trách nhiệm đã được duyệt đưa Y1 về 0. Bộ dữ liệu cũng cung cấp phê duyệt hoàn mô phỏng 100.000 VND cho người bệnh, nhưng ở điểm chốt T1 chưa có sự kiện hoàn. Tại T2 có đúng một sự kiện `REF-Y1/v1` đã đối chiếu đủ 100.000 VND. Cùng sự kiện hoàn được tiếp nhận lại tại T3.

**Đầu ra:** bảng trách nhiệm hiện hành sau hủy; một dòng nhật ký thay đổi theo M/N/người bệnh; bảng thu thuần và hoàn đang chờ tại T1–T3; giải thích trạng thái của chênh lệch cũ của M/N sau khi trách nhiệm đã bị đảo.

### Bài 3. Bằng chứng đúng số nhưng sai phụ thuộc

Hồ sơ độc lập `LK-Z` chỉ có dòng Z1 giá trị 500.000 VND. `COORD-Z/v1` đã duyệt thứ tự `[COV-S1, COV-T1]`. `ALLOC-Z/v4` đã có phê duyệt và tham chiếu S/v4 xác nhận 300.000 VND, T/v4 xác nhận 150.000 VND dựa trên S/v4, cùng xác nhận người bệnh 50.000 VND. Một dự thảo `DRAFT-Z` được lập từ v3, chờ duyệt sau khi v4 đã hiện hành. Hai thông điệp tiếp theo lần lượt là:

- `MSG-Z-OLD/v1`: T xác nhận 150.000 VND nhưng phụ thuộc S/v3.
- Một thông điệp mang lại đúng mã và phiên bản `MSG-Z-OLD/v1`, nhưng số tiền đổi thành 100.000 VND.

**Đầu ra:** bảng ba quyết định cho dự thảo, thông điệp thứ nhất và thông điệp xung đột thứ hai; với mỗi quyết định nêu có thay bản hiện hành hay không, lý do, dấu vết phải giữ và bước rà soát tiếp theo. Không giả định số tiền mới đã được duyệt.

### Bài 4. Thiết kế gói nghiệm thu phân quyền và định danh

Hồ sơ độc lập `LK-W` có người bệnh giả lập `SIM-W`; hai hồ sơ W-A/W-B đã được quản trị định danh phê duyệt gộp, giữ W-B làm bí danh. Hai lịch cùng khung giờ đã được kiểm tra thủ công, một lịch hủy do trùng, chỉ lịch còn lại tạo `LK-W`. Một chỉ định W-ORD tạo dòng W1 giá trị 1.000.000 VND; kết quả W-KQ/v1 không có nội dung lâm sàng trong bộ học tập.

`COORD-W/v1` đã duyệt `[COV-U1, COV-V1]`. Các số đã được xác nhận và duyệt là U 600.000, V 250.000, người bệnh 150.000 VND; V tham chiếu U/v1 và W-KQ/v1. `COV-U2` cùng bên U được phát hiện nhưng chưa có trong phương án. Vai trò tiếp nhận không có quyền duyệt; kênh V chỉ được xem dòng W1, bằng chứng V và mã/phiên bản phụ thuộc tối thiểu, không được xem toàn bộ tài liệu U. Chưa có số liệu thu hoàn.

**Đầu ra:** một bảng liên kết định danh từ hồ sơ đến dòng chi phí và kết quả; bảng trách nhiệm W1; tối thiểu bốn tiêu chí Given–When–Then cho lịch trùng/gộp hồ sơ, thêm COV-U2, duyệt sai quyền và chia sẻ quá phạm vi. Chỉ ra ba trường nhật ký cần có để kiểm tra các quyết định đó; không tự tạo khoản thu giả định.

<details>
<summary>Đáp án gợi ý Bài 2–4</summary>

**Bài 2.** Trách nhiệm hiện hành là Y1 = 0, M = 0, N = 0, người bệnh = 0, chưa xác định = 0. Nhật ký chênh lệch so với v1 là M -400.000, N -200.000, người bệnh -100.000 VND, tổng -700.000; số âm mô tả thay đổi, không nằm ở bản chụp hiện hành.

| Điểm chốt | Thu mô phỏng đã ghi nhận | Hoàn đã đối chiếu | Thu thuần | Hoàn đang chờ |
|---|---:|---:|---:|---:|
| T1 | 100.000 | 0 | 100.000 | 100.000 |
| T2 | 100.000 | 100.000 | 0 | 0 |
| T3 | 100.000 | 100.000 | 0 | 0 |

Các số đều là VND. T1 không được ghi thu thuần bằng 0 vì mới có phê duyệt hoàn. T3 chỉ bổ sung dấu tiếp nhận trùng và liên kết xử lý cũ; không hoàn lần hai. M/N chưa có tiền ghi nhận nên không có khoản hoàn cho họ trong bộ dữ liệu; các chênh lệch chưa nhận trước đây hết hiệu lực trong góc nhìn hiện hành khi trách nhiệm tương ứng bị đảo, nhưng còn lưu trong lịch sử v1.

**Bài 3.**

| Đầu vào | Quyết định | Dấu vết và bước tiếp |
|---|---|---|
| DRAFT-Z dựa trên v3 | Không kích hoạt đè v4; báo phiên bản kỳ vọng đã lỗi thời | Giữ người lập, phiên bản cơ sở v3 và thời điểm thử duyệt; rà khác biệt với v4 rồi trình lại nếu còn cần |
| MSG-Z-OLD/v1 lần đầu | Lưu tiếp nhận nhưng không thay T/v4; chuyển chờ rà phụ thuộc | Giữ phụ thuộc S/v3 và mã nguồn; yêu cầu vai trò phụ trách làm rõ hoặc xác nhận đúng phạm vi hiện hành |
| Cùng mã/phiên bản, nội dung đổi | Cô lập xung đột, không coi là nhận trùng lành tính hoặc là bản mới hợp lệ | Giữ dấu vết cả hai nội dung với quyền xem phù hợp, báo người phụ trách nguồn xác minh; không chọn bản đến sau |

`ALLOC-Z/v4` vẫn là bản hiện hành theo đầu vào đã duyệt, tổng 300.000 + 150.000 + 50.000 = 500.000 VND. T/v3 tình cờ bằng T/v4 không làm cho phụ thuộc cũ hợp lệ; không đổi số người bệnh để thích nghi thông điệp 100.000 chưa được chấp nhận.

**Bài 4.**

| Quan hệ cần lưu | Giá trị đầu ra |
|---|---|
| Người bệnh và hồ sơ | SIM-W; hồ sơ chuẩn W-A; bí danh W-B; tham chiếu phê duyệt gộp được cung cấp |
| Lịch và lượt khám | Lịch còn hiệu lực → LK-W; lịch hủy do trùng → không tạo lượt khám hay dòng phí thứ hai |
| Lượt khám, chỉ định và dòng | LK-W → W-ORD → W1; W1 chỉ có một định danh ổn định |
| Kết quả và bằng chứng | W-KQ/v1 của W-ORD; V/v1 phụ thuộc U/v1 và W-KQ/v1, chỉ lưu mã/phiên bản cần thiết |
| Phương án | COORD-W/v1 → COV-U1, COV-V1; COV-U2 chờ làm rõ, không có phân bổ |

Bảng trách nhiệm duy nhất: W1 = 1.000.000; U = 600.000; V = 250.000; người bệnh = 150.000; chưa xác định = 0 VND. Không có dữ liệu thu hoàn nên ghi “chưa được cung cấp”, không kết luận đã thu đủ hoặc mặc nhiên ghi số đã thu.

- **Given** hai hồ sơ đã gộp và lịch trùng đã hủy, **When** tổng hợp LK-W, **Then** W1 xuất hiện một lần và truy được bí danh/phê duyệt gộp; vì định danh dòng không đổi theo hồ sơ.
- **Given** COV-U2 chưa được đưa vào phương án, **When** mở phân bổ, **Then** giữ trạng thái chờ làm rõ và không cộng tiền U2; vì cùng bên U không thay cho phạm vi phê duyệt.
- **Given** vai trò tiếp nhận không có quyền duyệt, **When** thử kích hoạt bản phân bổ, **Then** từ chối và giữ nguyên bản đã duyệt; vì quyền nhập không bao gồm quyền chốt trách nhiệm.
- **Given** kênh V chỉ có tập dữ liệu giới hạn nêu trong đề, **When** yêu cầu xuất toàn bộ tài liệu U, **Then** từ chối phần vượt quyền và chỉ cho phép nội dung thuộc phạm vi đã cấp; vì nhu cầu biết phụ thuộc không cấp quyền xem toàn bộ chứng từ bên khác.

Ba nhóm trường nhật ký tối thiểu: (1) tác nhân/vai trò và phạm vi quyền tại lần xử lý; (2) mã đối tượng, mã sự kiện nguồn cùng phiên bản liên quan; (3) hành động, kết quả cho phép/từ chối, thời điểm và lý do. Nhóm thứ hai phải chứa hoặc liên kết đến tham chiếu phê duyệt gộp thực sự được cung cấp, không bịa mã phê duyệt mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `payer_id` không đủ để làm khóa duy nhất của bản ghi bảo hiểm?
2. Khi B gửi bằng chứng trước A, điều gì quyết định B có thể được dùng chứ không phải thời điểm nhận?
3. Cột B bằng 0 trong một bản chụp có luôn đồng nghĩa B đã được xác nhận không chịu trách nhiệm không?
4. Vì sao tổng phân bổ bằng giá trị thuần vẫn có thể là một bản phân bổ sai?
5. Khi phiên bản kết quả đổi nhưng số phân bổ sau xác nhận lại không đổi, có cần dấu vết phiên bản mới không? Có tự phát sinh dòng tiền không?
6. Vì sao quyền xem kết quả đối soát không mặc nhiên cho phép xuất toàn bộ bằng chứng của các bên?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Một bên có thể liên quan nhiều hợp đồng và nhiều bản ghi bảo hiểm của cùng người bệnh. Cần `coverage_id` và tham chiếu hợp đồng để không gộp sai nguồn hoặc dùng nguồn chưa có trong phương án.
2. Phải kiểm tra phương án đã duyệt, đúng phạm vi, bằng chứng và phụ thuộc đúng phiên bản. Nhận trước chỉ là sự kiện tiếp nhận, không cấp quyền đảo thứ tự hay bỏ qua căn cứ A.
3. Không. Số 0 có thể chỉ là chưa có số được xác nhận; trạng thái chờ và lý do phải đi kèm để phân biệt với xác nhận trách nhiệm bằng 0.
4. Có thể dùng nhầm lượt khám, nhầm bản ghi, bằng chứng lỗi thời hoặc phân bổ thừa dòng này bù thiếu dòng kia. Cần kiểm tra từng dòng, định danh, phụ thuộc và phê duyệt chứ không chỉ một phép cộng tổng.
5. Có, để biết bản phân bổ đã được rà theo kết quả và bằng chứng nào. Không tự phát sinh thu/hoàn vì số trách nhiệm không đổi và chưa có sự kiện dòng tiền riêng.
6. Bằng chứng có thể chứa dữ liệu ngoài phạm vi, ngoài mục đích hoặc thuộc bên khác. Quyền xuất/chia sẻ phải kiểm tra riêng theo tập dữ liệu được phép, không sao chép quyền xem màn hình thành quyền chia sẻ toàn bộ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định riêng người bệnh, hồ sơ/bí danh, lịch, lượt khám, chỉ định, kết quả và dòng chi phí; lịch trùng không sinh phí thứ hai.
- [ ] Phân biệt `coverage_id`, hợp đồng và `payer_id`; bản ghi ngoài phương án không nhận phân bổ tự động.
- [ ] Phương án có phạm vi, phiên bản, tham chiếu phê duyệt và danh sách thứ tự cấp sẵn; không suy diễn chính sách từ loại thẻ hay thứ tự thông điệp.
- [ ] Mọi dòng giữ `N = tổng A + P + U`, các thành phần bản chụp không âm; không cân tổng bằng cách sửa nguồn hoặc đẩy U sang người bệnh.
- [ ] Bảng trách nhiệm và bảng thu hoàn mô phỏng tách riêng; có trạng thái chưa nhận và hoàn chờ, không ghi hoàn xong khi mới phê duyệt.
- [ ] Bằng chứng ghi đúng mã, phiên bản và phụ thuộc; bản đến muộn dựa trên nguồn cũ không ghi đè kết luận mới.
- [ ] Sự kiện trùng cùng nội dung không lặp phân bổ/hoàn; cùng mã và phiên bản nhưng khác nội dung được cô lập xung đột.
- [ ] Hủy dịch vụ giữ bản cũ, dòng bằng 0 và nhật ký đảo; đổi kết quả đánh dấu phần phụ thuộc cần rà, không tự tạo phí mới.
- [ ] Kích hoạt phân bổ kiểm tra phiên bản kỳ vọng tại điểm duyệt, bảo đảm chỉ một bản hiện hành trong cùng phạm vi.
- [ ] Quyền nhập, duyệt, xem và xuất được tách; thử từ chối truy cập vượt phạm vi và giữ nhật ký quyết định tương ứng.
- [ ] Sản phẩm mẫu, bốn bài thực hành và sáu câu hỏi có đáp án khớp; mọi số liệu là giả lập, không có dữ liệu người bệnh thật hay chỉ dẫn điều trị.
- [ ] Nguồn chính thống dùng để tra mô hình dữ liệu được nêu rõ phiên bản; không trình bày chuẩn trao đổi như căn cứ quyết định quyền lợi thực tế.

## Kết luận

Phối hợp nhiều hợp đồng hoặc bên bảo hiểm đòi hỏi quản lý rõ phạm vi, thứ tự đầu vào đã duyệt, bằng chứng có phiên bản và trách nhiệm trên từng dòng. Phần chưa biết phải còn nhìn thấy được; tiền đã nhận phải được đối chiếu riêng. Đặt trùng lịch, gộp hồ sơ, hủy dịch vụ và điều chỉnh kết quả đều phải đi qua đúng đối tượng và quan hệ phụ thuộc, thay vì làm phát sinh khoản phân bổ thứ hai hoặc xóa dấu vết cũ.

## Tài liệu tham khảo

Các cấu trúc như `COORD-309`, `ALLOC-309`, cột chưa xác định và cơ chế kích hoạt phiên bản trong bài là mô hình phân tích được đề xuất cho tình huống học tập, không phải tên tài nguyên hoặc bộ trạng thái bắt buộc của FHIR.

- [HL7 FHIR R4 – Coverage, Detailed Descriptions](https://hl7.org/fhir/R4/coverage-definitions.html): phân biệt định danh bản ghi bảo hiểm, bên chi trả và thông tin liên quan. Mô tả `Coverage.order` nói về thứ tự tương đối, có thể có khoảng trống và không tự xác lập vị trí chính/phụ cho mọi đợt chăm sóc. Vì vậy, không dùng một số thứ tự lưu chung như kết luận ưu tiên cho mọi lượt khám.
- [HL7 FHIR R4 – Claim, Detailed Descriptions](https://hl7.org/fhir/R4/claim-definitions.html): `Claim.insurance.sequence` biểu diễn thứ tự các bản ghi bảo hiểm trong ngữ cảnh yêu cầu; `Claim.insurance.claimResponse` tham chiếu kết quả trước để hỗ trợ xác định phần còn lại theo dòng. Đây là tham khảo cho quan hệ dữ liệu, không phải hướng dẫn tạo hay gửi yêu cầu bảo hiểm thực tế.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): mô tả nguồn gốc, hoạt động và tác nhân tạo hoặc thay đổi một phiên bản tài nguyên; hữu ích khi xác định cần lưu bằng chứng và tham chiếu phiên bản nào.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô tả ghi nhận sự kiện phục vụ nhật ký an ninh, bao gồm kiểm soát truy cập; giúp phân biệt nhật ký sử dụng với nguồn gốc tạo lập dữ liệu.

Các liên kết trên được kiểm tra khi soạn bài. Chúng được cố định ở bản R4 để người học có cùng nền tham chiếu, không hàm ý R4 là phiên bản mới nhất. Các nguồn này không cấp một chính sách thứ tự chi trả áp dụng chung cho Việt Nam hay cho bất kỳ hợp đồng cụ thể nào.

