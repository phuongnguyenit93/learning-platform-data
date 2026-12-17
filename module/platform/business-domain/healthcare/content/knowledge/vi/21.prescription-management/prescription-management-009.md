# Hủy đơn và giữ lịch sử các lần cấp đã thực hiện

> Hủy trạng thái hành chính của đơn phải giữ nguyên bằng chứng về những lần cấp đã được ghi nhận. Trạng thái đơn, trạng thái tiếp nhận dữ liệu và trạng thái hoàn tiền cần được biểu diễn riêng.

## Mục tiêu học tập

- Phân biệt đối tượng bị hủy hành chính với những sự kiện quá khứ vẫn phải tra cứu được.
- Mô tả trạng thái, quan hệ dữ liệu và quyền thao tác để hủy không làm mất lịch sử.
- Giải thích cách xử lý yêu cầu lặp, sự kiện đến muộn và điều chỉnh bản ghi có lưu vết.
- Đối chiếu phần đã phân bổ, phần chưa phân bổ và nghĩa vụ hoàn tiền của từng bên trong một ca giả lập.
- Viết điều kiện nghiệm thu cho màn hình hủy, lịch sử cấp và đối chiếu tài chính mà không mở rộng sang nghiệp vụ chuyên môn.


## 1. Bối cảnh và phạm vi

Trong vận hành cơ sở y tế, một đơn có thể đã liên kết với nhiều bản ghi cấp trước khi hệ thống nhận được quyết định hủy hợp lệ. Nếu thao tác hủy xóa luôn các bản ghi ấy, cơ sở không còn giải thích được giao dịch nào đã xảy ra, khoản tiền nào đã được phân bổ và ai đã xác nhận từng bước.

Bài học chỉ phân tích **xử lý hành chính sau một quyết định có thẩm quyền đã được cung cấp từ bên ngoài phạm vi bài**. Quyết định này được coi là một tham chiếu có thể kiểm chứng về nguồn, phiên bản và phạm vi; bài không mô tả nội dung hay cách hình thành quyết định chuyên môn. Các lần cấp trong bài đều là sự kiện quá khứ giả lập, đã được nguồn phụ trách xác nhận, không phải hướng dẫn thực hiện cấp phát.

Không sử dụng tên thuốc, thông tin liều dùng hoặc chỉ dẫn sử dụng. Không đưa ra quyết định thay đổi hay dừng thuốc, không hướng dẫn nhận thuốc, cấp phát thực tế hoặc xử lý vật chất. Các con số tiền và quy tắc phân bổ dưới đây chỉ là quy ước học tập, không phải quy định bảo hiểm, kế toán hay pháp luật áp dụng ngoài thực tế.


## 2. Xác định đúng đối tượng trong chuỗi vận hành

Một thông tin mới ở đối tượng này không tự động làm thay đổi tất cả đối tượng liên quan.

| Đối tượng | Vai trò trong bài | Ảnh hưởng khi hủy đơn hành chính |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người mà giao dịch gắn tới | Giữ liên kết định danh và lịch sử ánh xạ; không xóa hồ sơ |
| Lịch hẹn | Cam kết lịch tiếp nhận | Không tự hủy hoặc đặt lại lịch hẹn |
| Lượt khám | Ngữ cảnh vận hành của lần tiếp nhận | Không tự đóng, mở lại hay xóa lượt khám |
| Chỉ định/yêu cầu nguồn | Tham chiếu tới yêu cầu ở hệ thống nguồn | Giữ nguyên mã và phiên bản nguồn để truy vết; không tự sửa nội dung |
| Đơn | Chứng từ hành chính đang được cập nhật trạng thái | Ghi nhận kết quả xử lý của quyết định được cung cấp |
| Bản ghi lần cấp | Bằng chứng về một sự kiện quá khứ đã được nguồn xác nhận | Bảo toàn bản gốc, nguồn xác nhận và liên kết tài chính |
| Kết quả dịch vụ | Đối tượng kết quả của dịch vụ liên quan nếu có | Không bị xóa hoặc thay phiên bản chỉ vì đơn bị hủy |
| Thu tiền, phân bổ, hoàn tiền | Các giao dịch tài chính độc lập nhưng có tham chiếu | Chỉ thay đổi bằng giao dịch có thẩm quyền và có lịch sử riêng |

Ví dụ, đơn `RX-SIM-009` có hai bản ghi quá khứ `ISS-SIM-01`, `ISS-SIM-02`. Sau khi trạng thái hành chính của đơn là “Đã hủy”, cả hai bản ghi vẫn hiện trong lịch sử với thời điểm, nơi phát sinh và phiên bản đã nhận. Dòng tiêu đề của đơn có thể đổi; nội dung lịch sử không được bị thay bằng “chưa từng có lần cấp”.

Nếu hồ sơ trùng được hợp nhất qua một quy trình khác đã được phê duyệt, lịch sử vẫn cần tìm được bằng mã hồ sơ cũ lẫn mã chuẩn mới. Chức năng hủy đơn không có quyền tự hợp nhất hồ sơ chỉ để xử lý một liên kết không khớp.

## 3. Ba trục trạng thái cần tách biệt

### 3.1. Trạng thái xử lý hành chính của đơn

Các nhãn sau là thiết kế minh họa của hệ thống giả lập, không phải bộ mã của một tiêu chuẩn bên ngoài:

| Trạng thái | Ý nghĩa hành chính |
|---|---|
| Chưa có yêu cầu hủy | Chưa ghi nhận yêu cầu thuộc quy trình này; không khẳng định điều gì về hiệu lực chuyên môn |
| Đã nhận yêu cầu | Có mã yêu cầu và tham chiếu quyết định, đang kiểm tra quyền và phạm vi |
| Chờ đối chiếu | Có dữ liệu thiếu hoặc mâu thuẫn, chưa thể chốt cách hiển thị kết quả hành chính |
| Đã ghi nhận hủy | Đã áp dụng quyết định được cung cấp vào phạm vi chứng từ đã xác minh |
| Không áp dụng yêu cầu | Yêu cầu sai phạm vi, thiếu thẩm quyền xác thực được hoặc không phù hợp phiên bản; giữ lý do xử lý |

“Đã ghi nhận hủy” không đồng nghĩa “không có lần cấp nào”, “đã hoàn tiền” hoặc “đã giải quyết mọi sai lệch”. Nếu có bằng chứng quá khứ mới đến sau khi chốt, hệ thống giữ sự kiện hủy, bổ sung dấu hiệu cần đối chiếu và tạo công việc xử lý mới. Không âm thầm sửa quá khứ để làm cho dữ liệu trông nhất quán.

### 3.2. Mức độ đầy đủ của dữ liệu lịch sử

Nên tách một trường như “Đã đối chiếu đến mốc …” hoặc “Đang thiếu xác nhận từ nguồn …”. Danh sách hiện rỗng chỉ chứng minh chưa có bản ghi trong phạm vi dữ liệu đã nhận. Nó chưa chứng minh không có sự kiện tại nguồn.

Đối chiếu phải dựa trên mốc xác nhận của nguồn và danh sách nguồn cần kiểm tra theo hợp đồng tích hợp. Một khoảng chờ cố định tự nó không chứng minh dữ liệu đã đầy đủ. Nếu chưa có cơ chế xác nhận này, ghi rõ giới hạn thay vì hiển thị “Lịch sử đầy đủ”.

### 3.3. Trạng thái tài chính

Tài chính có thể lần lượt là “Chưa đối chiếu”, “Đã xác định phần chờ hoàn”, “Đã gửi yêu cầu hoàn”, “Hoàn một phần”, “Đã xác nhận hoàn” hoặc “Có chênh lệch cần xử lý”.

Một đơn đã ghi nhận hủy có thể vẫn đang chờ hoàn tiền. Màn hình phải cho thấy cả hai trạng thái để nhân viên không trả lời nhầm người bệnh rằng tiền đã về chỉ vì chứng từ đã được cập nhật.

## 4. Mô hình dữ liệu đủ để bảo toàn lịch sử

Không cần đưa dữ liệu chuyên môn vào nhật ký hành chính để chứng minh thao tác hủy. Bộ dữ liệu tối thiểu có thể gồm:

| Nhóm dữ liệu | Trường minh họa | Mục đích |
|---|---|---|
| Đơn | `orderId`, `orderVersion`, `patientRef`, `encounterRef` | Xác định đúng chứng từ và phiên bản đang xử lý |
| Yêu cầu hủy | `cancelRequestId`, `decisionRef`, `decisionVersion`, `scopeRef` | Phân biệt yêu cầu với quyết định nguồn và phạm vi được phép cập nhật |
| Kết quả xử lý | `handlingState`, `handledAt`, `handledBy`, `reasonCode` | Giải thích ai cập nhật hành chính, lúc nào và theo lý do nghiệp vụ nào |
| Sự kiện quá khứ | `issueEventId`, `sourceSystem`, `sourceEventId`, `sourceVersion` | Nhận diện một lần duy nhất, không đếm lại khi nhận bản tin lặp |
| Dấu thời gian | `occurredAt`, `receivedAt` | Phân biệt thời điểm sự kiện ở nguồn với thời điểm hệ thống nhận dữ liệu |
| Điều chỉnh | `amendmentId`, `supersedesRef`, `approvedReference` | Nối bản điều chỉnh với bản gốc thay vì ghi đè |
| Tài chính | `receiptRef`, `allocationRef`, `payerRef`, `refundRef` | Giải thích khoản tiền thuộc bên nào và đang ở bước nào |
| Kiểm soát | `correlationId`, phiên bản trước/sau, kết quả xác thực | Kết nối lịch sử thao tác qua các hệ thống |

`decisionRef` là tham chiếu tới quyết định nguồn có kiểm soát truy cập. Màn hình hành chính chỉ cần thể hiện nguồn xác thực được và phạm vi áp dụng, không sao chép nội dung nhạy cảm vào ô lý do tự do.

### Quan hệ cốt lõi

```mermaid
flowchart LR
    P[Hồ sơ giả lập] --> E[Lượt khám giả lập]
    E --> O[Đơn và phiên bản]
    D[Tham chiếu quyết định đã có] --> C[Yêu cầu hủy hành chính]
    C --> O
    O --> H[Lịch sử các lần cấp đã ghi nhận]
    H --> A[Phân bổ tiền theo sự kiện]
    C --> R[Hồ sơ đối chiếu và hoàn tiền]
    A --> R
    O --> L[Nhật ký thay đổi]
    C --> L
    R --> L
```

Sơ đồ là quan hệ dữ liệu, không thể hiện thứ tự cấp phát hoặc một chỉ dẫn chuyên môn. Sự kiện quá khứ không bị phụ thuộc vào việc đơn còn ở trạng thái nào để tồn tại trong lịch sử.

### Các bất biến cần giữ

1. Mã sự kiện quá khứ đã được xác nhận vẫn truy xuất được sau khi hủy.
2. Một sự kiện nguồn tại cùng phiên bản chỉ được tính một lần trong cùng báo cáo.
3. Bản ghi điều chỉnh có liên kết với bản gốc và người/nguồn xác nhận; bản gốc không biến mất.
4. Tổng phân bổ hiện hành được tính theo chuỗi phiên bản có hiệu lực, không cộng cả bản gốc lẫn bản thay thế như hai sự kiện độc lập.
5. Ghi nhận hủy không sinh tự động bản ghi hoàn tiền thành công.
6. Không suy ra đã hoàn trả vật chất hoặc được cộng lại tồn kho từ một thay đổi trạng thái hành chính.
7. Mọi chênh lệch chưa giải quyết phải nhìn thấy được đối với vai trò chịu trách nhiệm, không che bằng giá trị bằng không.

“Giữ lịch sử” ở đây là yêu cầu không xóa dấu vết khi thực hiện nghiệp vụ hủy. Thời hạn lưu trữ và quy trình xử lý dữ liệu về lâu dài phải là chính sách riêng của tổ chức; bài không đặt ra thời hạn pháp lý.

## 5. Luồng xử lý hành chính sau quyết định đã được cung cấp

### Bước 1: Tiếp nhận đúng yêu cầu

Ghi mã yêu cầu duy nhất, đơn đích, phiên bản được đề cập và tham chiếu quyết định đã xác thực. Kiểm tra vai trò, phạm vi cơ sở và quyền truy cập của người thực hiện. Việc kiểm tra này xác nhận **quyền cập nhật chứng từ**, không thay thế việc ra quyết định chuyên môn.

Nếu nguồn quyết định hoặc phạm vi không xác minh được, giữ yêu cầu ở trạng thái cần bổ sung hoặc không áp dụng theo quy tắc hệ thống. Không suy diễn thẩm quyền từ việc người gửi biết mã đơn.

### Bước 2: Xác định ảnh chụp dữ liệu để đối chiếu

Đọc các bản ghi quá khứ và phân bổ tiền đã liên kết đến phiên bản đang xử lý. Lưu mốc đối chiếu và phiên bản nguồn, chỉ lưu dữ liệu cần thiết. Nếu liên kết người bệnh, lượt khám hoặc đơn mâu thuẫn, mở ngoại lệ xác minh định danh; không tự sửa liên kết để làm khớp yêu cầu.

Trong ví dụ của bài, toàn bộ đơn là phạm vi hành chính đã được xác nhận. Nếu quyết định nguồn chỉ áp dụng một phạm vi khác, không được dùng ví dụ này để suy ra quyền hủy toàn bộ đơn.

### Bước 3: Ghi nhận kết quả hành chính có kiểm soát đồng thời

Trước khi lưu, kiểm tra phiên bản đơn và mốc dữ liệu lịch sử còn đúng như khi đối chiếu. Nếu có thay đổi, đọc lại và đưa vào đối chiếu trước khi chốt. Khi ghi thành công, cần có đủ kết quả xử lý, tham chiếu quyết định và nhật ký cùng một thay đổi logic.

Nếu hệ thống không thể bảo đảm lưu trạng thái và nhật ký cùng nhau, BA phải ghi đây là yêu cầu thiết kế cần giải quyết. Không chấp nhận trạng thái đã hủy nhưng không còn biết ai và theo tham chiếu nào đã ghi nhận.

### Bước 4: Tạo việc đối chiếu tài chính riêng

Đánh dấu các khoản cần đối chiếu theo từng bên chịu tiền. Yêu cầu hoàn phải có mã riêng và tuân theo phê duyệt tài chính đã được cấu hình. Bài chỉ mô hình hóa trạng thái, không thực hiện chuyển tiền hoặc liên hệ bên thứ ba.

Không mặc định tổng tiền đã thu bằng khoản phải hoàn. Phần đã phân bổ cho sự kiện quá khứ, phần chưa phân bổ, khoản chưa thu và khoản có điều chỉnh được xác nhận cần được phân loại trước.

### Bước 5: Trình bày và theo dõi ngoại lệ

Màn hình kết quả hiển thị mã yêu cầu, trạng thái hành chính, số bản ghi lịch sử đang có, mốc đối chiếu và trạng thái tiền. Nếu xử lý một phần, phải nói rõ phần nào đã ghi nhận, phần nào còn chờ và bộ phận nào đang phụ trách.

Không để người dùng thử lại bằng một mã yêu cầu mới chỉ vì màn hình chậm. Trước tiên tra cứu kết quả bằng mã yêu cầu cũ để tránh tạo hai hồ sơ hoàn tiền.

## 6. Sản phẩm mẫu: hủy hành chính và giữ hai sự kiện quá khứ

### 6.1. Dữ kiện đầu vào

Toàn bộ mã, số tiền và trạng thái sau đây là giả lập. Không có tên sản phẩm, liều lượng hay hướng dẫn cấp phát. Các bản ghi sự kiện đều đã được nguồn phụ trách xác nhận trước tình huống bài học.

- Hồ sơ `PAT-SIM-21`, lịch hẹn `APT-SIM-21`, lượt khám `ENC-SIM-21` là ba đối tượng riêng.
- Đơn `RX-SIM-009`, phiên bản `v3`, liên kết lượt khám trên.
- Quyết định ngoài phạm vi bài được tham chiếu bằng `DEC-SIM-09/v1`; phạm vi hành chính đã được xác minh là toàn bộ đơn.
- Yêu cầu `CAN-SIM-09` được vai trò hợp lệ tiếp nhận sau khi đã có hai sự kiện lịch sử.
- Nguồn dữ liệu đã xác nhận mốc đối chiếu `CP-SIM-09` bao gồm hai sự kiện dưới đây.

| Bản ghi lịch sử | Phiên bản nguồn | Giá trị phân bổ đã xác nhận | Người bệnh chịu | Bên chi trả BH giả lập chịu |
|---|---|---:|---:|---:|
| `ISS-SIM-01` | `v1` | 320.000 đồng | 200.000 đồng | 120.000 đồng |
| `ISS-SIM-02` | `v1` | 180.000 đồng | 120.000 đồng | 60.000 đồng |
| Tổng | | **500.000 đồng** | **320.000 đồng** | **180.000 đồng** |

Trong mô hình tiền của ca này, cơ sở đã thực nhận 600.000 đồng từ người bệnh và 300.000 đồng từ bên BH giả lập, tổng cộng 900.000 đồng. Giả định riêng của bài: các số tiền trên cùng một đơn vị tiền tệ, không có thuế, phí giữ lại hoặc khoản khác, và phần chưa phân bổ đã được phê duyệt để hoàn về đúng nguồn đóng tiền. Đây không phải quy tắc quyền lợi bảo hiểm ngoài đời.

### 6.2. Kết quả hành chính mong đợi

- Đơn thể hiện “Đã ghi nhận hủy”, liên kết `CAN-SIM-09` và `DEC-SIM-09/v1`.
- Hai sự kiện `ISS-SIM-01/v1`, `ISS-SIM-02/v1` vẫn hiển thị. Chúng không bị chuyển thành “chưa xảy ra”.
- Lịch hẹn, lượt khám và kết quả dịch vụ liên quan nếu có không bị sửa theo tác động dây chuyền.
- Nhật ký ghi phiên bản đơn trước/sau, người thực hiện, thời điểm ghi nhận, phạm vi và mốc `CP-SIM-09`.
- Màn hình tiền hiển thị phần đã phân bổ 500.000 đồng, phần được duyệt chờ hoàn 400.000 đồng và tình trạng thực hiện hoàn riêng của từng bên.

### 6.3. Đối chiếu từng bên chịu tiền

| Bên đóng tiền | Đã thực nhận | Đã phân bổ vào sự kiện quá khứ | Phần chưa phân bổ được duyệt hoàn |
|---|---:|---:|---:|
| Người bệnh | 600.000 | 320.000 | 280.000 |
| BH giả lập | 300.000 | 180.000 | 120.000 |
| Tổng | **900.000** | **500.000** | **400.000** |

Tại lúc chưa hoàn khoản nào:

```text
Tiền thực nhận 900.000
= Phân bổ đã xác nhận 500.000
+ Nghĩa vụ hoàn còn mở 400.000
```

Giả sử sau đó có bằng chứng đã hoàn thành công 280.000 đồng cho người bệnh, còn 120.000 đồng của bên BH giả lập vẫn chờ xử lý:

```text
Tiền ròng còn lại = 900.000 - 280.000 = 620.000
620.000 = Phân bổ đã xác nhận 500.000 + Nghĩa vụ hoàn còn mở 120.000
```

Sau khi cả hai khoản hoàn được xác nhận, tiền ròng còn 500.000 đồng và nghĩa vụ hoàn còn mở bằng không. Số tiền phân bổ cho hai sự kiện lịch sử vẫn là 500.000 đồng suốt ba thời điểm; việc trả tiền về nguồn đóng không tự xóa bằng chứng sự kiện.

Đây là đẳng thức đối chiếu của ca giả lập, không phải hướng dẫn ghi sổ hoặc xác định doanh thu. Nếu bên BH mới chỉ được đề nghị thanh toán nhưng cơ sở chưa nhận tiền, không được gọi việc giảm khoản đề nghị ấy là “hoàn tiền đã nhận”. Khi đó cần một ca phân loại riêng, không dùng nguyên bảng trên.

### 6.4. Phiếu kết quả và giải thích thiết kế

Phiếu dưới đây là đầu ra sau khi đã ghi nhận hành chính và nhận bằng chứng hoàn 280.000 đồng cho người bệnh. Mã phiếu `HND-SIM-09` và phiên bản sau xử lý `v4` là quy ước giả lập bổ sung, không phải mã chuẩn bên ngoài.

| Trường trên phiếu | Giá trị phải đọc lại được |
|---|---|
| Đối tượng, phiên bản | `RX-SIM-009`, trước `v3`, sau `v4`; giữ `PAT-SIM-21` và `ENC-SIM-21` |
| Căn cứ và phạm vi | `CAN-SIM-09`, `DEC-SIM-09/v1`; toàn bộ chứng từ hành chính theo phạm vi đã xác thực |
| Kết quả | Đã ghi nhận hủy hành chính; không diễn giải nội dung hoặc hiệu lực chuyên môn |
| Lịch sử | Giữ `ISS-SIM-01/v1` và `ISS-SIM-02/v1`; đã đối chiếu theo `CP-SIM-09` |
| Tiền | Thực nhận 900.000; phân bổ 500.000; hoàn đã xác nhận 280.000; tiền ròng 620.000 đồng |
| Nghĩa vụ còn mở | Người bệnh 0; BH giả lập 120.000 đồng, chưa được ghi là hoàn thành |
| Dấu vết | Liên kết nhật ký có người thực hiện, vai trò, thời điểm thực tế, phiên bản trước/sau và căn cứ; liên kết chứng từ thu/hoàn đã xác nhận |
| Ngoại lệ | Không có ngoại lệ dữ liệu đang mở trong nhánh chính; dữ liệu đến sau tạo vòng đối chiếu mới |

Phiếu chỉ được công bố là đã ghi nhận khi trạng thái và dấu vết đã lưu nhất quán. Danh tính, thời điểm và mã chứng từ phải lấy từ bằng chứng của môi trường giả lập khi kiểm thử, không điền giá trị tưởng tượng để vượt điều kiện nghiệm thu. Chỉ vai trò có quyền trong đúng cơ sở được xem chi tiết tương ứng.

Bốn lựa chọn thiết kế cần giải thích được:

1. **Trạng thái độc lập với sự kiện:** đổi nhãn của đơn không làm mất hai sự kiện, nhờ vậy vẫn giải thích được 500.000 đồng đã phân bổ.
2. **Tiền theo từng bên và từng trạng thái:** 280.000 đồng đã hoàn không đại diện cho 120.000 đồng còn mở. Một cờ “đã hoàn” duy nhất sẽ che phần trách nhiệm chưa xong.
3. **Kết quả gắn với phiên bản và mốc:** `v3 → v4` và `CP-SIM-09` xác định dữ liệu nền của phiếu. Dữ liệu đến sau không làm phiếu cũ tự đổi nghĩa mà phải có bản đối chiếu mới.
4. **Tham chiếu nguồn thay cho sao chép toàn văn:** người kiểm tra truy được căn cứ khi có quyền; nhân viên hành chính không cần đọc hoặc chép nội dung nhạy cảm vào nhật ký.

### 6.5. Hợp đồng nghiệm thu và nhánh ngoại lệ

| Given — điều kiện | When — sự kiện | Then — kết quả quan sát được |
|---|---|---|
| Dữ kiện mục 6.1, đúng quyền, đơn còn `v3`, mốc `CP-SIM-09` không đổi | Ghi nhận kết quả từ căn cứ đã xác thực | Phiếu và nhật ký nối `v3 → v4`; giữ hai sự kiện, 500.000 đồng phân bổ; chưa có hoàn được xác nhận thì nghĩa vụ vẫn 400.000 đồng |
| Đã có phiếu cho `CAN-SIM-09` | Nhận lại cùng mã, cùng nội dung | Trả phiếu đã có; không thêm nghĩa vụ hoặc hồ sơ hoàn |
| Đang chuẩn bị lưu dựa trên `v3` | Cập nhật hợp lệ khác làm phiên bản hiện tại đổi | Không ghi đè bằng ảnh chụp cũ; yêu cầu đối chiếu lại, chưa tạo phiếu thành công hay yêu cầu hoàn mới |
| Đã chốt theo `CP-SIM-09` | Nhận bằng chứng về sự kiện có trước nhưng chưa có tại mốc | Giữ kết quả hành chính, mở ngoại lệ có nhóm phụ trách; chưa chốt khoản hoàn bị ảnh hưởng, không bỏ sự kiện hoặc sửa chứng từ đã xác nhận |
| Có bằng chứng hoàn 280.000 đồng cho người bệnh | Vai trò tài chính có quyền đọc phiếu | Hiển thị 620.000 đồng tiền ròng và 120.000 đồng còn mở của BH; không báo hoàn tất toàn bộ |

## 7. Yêu cầu lặp, sự kiện đến muộn và điều chỉnh

### 7.1. Cùng một yêu cầu được gửi lại

Nếu `CAN-SIM-09` được gửi lại với cùng đơn, phiên bản và nội dung hành chính, hệ thống trả lại kết quả đã có cùng mã xử lý. Không tạo thêm lần hủy hoặc nghĩa vụ hoàn thứ hai.

Nếu cùng mã nhưng nội dung khác, trả ngoại lệ xung đột để xác minh. Không dùng nguyên tắc “lần cuối thắng” cho quyết định, phạm vi hoặc bên nhận tiền.

### 7.2. Bản tin lịch sử bị gửi trùng

Nguồn gửi lại `ISS-SIM-01/v1` không tạo sự kiện thứ ba, không cộng thêm 320.000 đồng. Khóa nhận diện cần dựa vào mã nguồn và phiên bản, không chỉ dựa trên thời điểm nhận hoặc tên hiển thị người bệnh.

Một bản tin có phiên bản mới cũng không mặc nhiên là một lần cấp mới. Phải dựa vào loại bản ghi và liên kết điều chỉnh được nguồn xác nhận.

### 7.3. Sự kiện xảy ra trước nhưng nhận sau

Giả sử hệ thống nhận một bản ghi quá khứ sau lúc đã ghi nhận hủy. So sánh `occurredAt` với `receivedAt` để biết đây là dữ liệu đến muộn hay một mâu thuẫn khác, nhưng không tự quyết tính hợp lệ chỉ bằng hai dấu thời gian.

Cách xử lý hành chính:

1. Lưu bằng chứng nhận và tham chiếu nguồn, không lặng lẽ bỏ bản tin vì đơn đang có trạng thái hủy.
2. Gắn cảnh báo “Có dữ liệu cần đối chiếu sau mốc đã chốt”.
3. Chuyển bộ phận có quyền xác minh nguồn và phạm vi; giữ nguyên sự kiện hủy đã ghi nhận.
4. Tạm chưa chốt khoản hoàn bổ sung dựa trên số liệu bị ảnh hưởng. Các khoản đã hoàn vẫn là giao dịch đã xảy ra.
5. Khi có xác nhận, tạo phiên bản đối chiếu mới, nêu chênh lệch và ảnh hưởng; không tự thu hồi tiền hoặc tự thay đổi nội dung chuyên môn.

Trường hợp thời điểm hoặc nguồn mâu thuẫn phải nằm trong danh sách ngoại lệ. Nhân viên hành chính không được sửa thời điểm gốc để đưa sự kiện vào một nhánh thuận tiện hơn.

### 7.4. Bản ghi cũ được điều chỉnh sau khi hủy

Giả sử một nguồn có thẩm quyền gửi bản điều chỉnh hành chính `AMD-SIM-02` thay thế dữ liệu phân bổ của `ISS-SIM-02/v1`. Hệ thống giữ bản gốc, lưu bản mới và liên kết “được điều chỉnh bởi”. Màn hình thông thường có thể hiển thị bản hiện hành; màn hình kiểm tra lịch sử phải truy ngược được cả chuỗi.

Nếu điều chỉnh làm đổi tiền, lập phiên bản đối chiếu mới. Không sửa số tiền trên chứng từ thu/hoàn đã xác nhận để làm chúng giống số mới. Nếu điều chỉnh liên quan đến một kết quả dịch vụ, phiên bản kết quả thuộc quy trình điều chỉnh kết quả riêng; chức năng hủy đơn chỉ giữ liên kết, không tự viết lại kết quả.

## 8. Quyền truy cập và dấu vết trách nhiệm

Ma trận dưới đây là thiết kế tối thiểu của hệ thống giả lập. Tổ chức thực tế cần tự xác định vai trò và chính sách phù hợp.

| Vai trò | Quyền cần cho ca hành chính | Giới hạn |
|---|---|---|
| Tiếp nhận yêu cầu | Tạo yêu cầu với mã đơn và tham chiếu được phép xem | Không tự xác nhận thẩm quyền chưa kiểm chứng; không xóa lịch sử |
| Người xử lý hành chính được phân quyền | Ghi nhận kết quả trong phạm vi cơ sở và chứng từ được giao | Không tạo quyết định chuyên môn hoặc sửa sự kiện nguồn |
| Người phụ trách đối chiếu | Xem bằng chứng cần thiết, phân loại chênh lệch, ghi kết luận có tham chiếu | Không suy diễn đã hoàn tiền nếu chỉ mới duyệt |
| Người phê duyệt/ghi nhận tài chính | Thao tác tài chính theo quyền và hạn mức cấu hình | Không sửa trạng thái sự kiện quá khứ để làm khớp tiền |
| Người kiểm tra có quyền | Đọc nhật ký và phiên bản trong phạm vi được cấp | Không có quyền chỉnh sửa chỉ vì được xem lịch sử |

Quyền cần được kiểm tra ở phía xử lý, không chỉ ẩn nút trên màn hình. Trong mô hình bài học, người thực hiện và người duyệt tài chính là hai vai trò tách biệt. Không dùng một tài khoản chia sẻ khiến nhật ký mất khả năng quy trách nhiệm.

Nhật ký tối thiểu ghi ai, vai trò nào, chứng từ nào, hành động gì, trước/sau ra sao, khi nào và theo tham chiếu nào. Chỉ lưu dữ liệu cá nhân cần thiết cho việc truy vết; không chép toàn bộ nội dung chuyên môn vào nhật ký hoặc bản xuất tài chính. Lỗi từ chối quyền cũng cần được quan sát trong phạm vi phù hợp, nhưng không trả về lịch sử nhạy cảm cho người không có quyền.

Nếu người dùng yêu cầu xóa lịch sử để “hủy cho sạch”, giao diện nên giải thích tác động và chỉ cung cấp thao tác phù hợp quyền. Không biến chức năng hủy thành chức năng xóa hồ sơ.

## 9. Màn hình và báo cáo để tránh hiểu sai

Một bố cục hữu ích gồm bốn vùng:

1. **Thông tin đơn:** mã, phiên bản, hồ sơ tham chiếu, lượt khám và trạng thái xử lý hành chính.
2. **Lịch sử:** danh sách sự kiện quá khứ, phiên bản, nguồn, dấu nhận muộn hoặc liên kết điều chỉnh; có mốc dữ liệu đã đối chiếu.
3. **Tài chính:** từng bên thực đóng, phân bổ đã xác nhận, hoàn đã duyệt, hoàn đã xác nhận và nghĩa vụ còn mở.
4. **Dấu vết:** yêu cầu hủy, tham chiếu quyết định, người xử lý và ngoại lệ còn mở trong phạm vi quyền xem.

Thông báo tốt: “Đã ghi nhận hủy hành chính. Giữ 2 bản ghi lịch sử theo mốc CP-SIM-09. Đã xác nhận hoàn 280.000 đồng; 120.000 đồng còn chờ.” Thông báo này chỉ dùng khi đúng dữ kiện và đúng quyền xem.

Thông báo không đạt: “Hủy thành công, mọi giao dịch đã hủy”. Câu này xóa nhòa sự khác biệt giữa chứng từ, sự kiện đã xảy ra và tiền đang chờ xử lý.

Báo cáo phải công bố tiêu chí đếm. “Số đơn đã hủy” đếm chứng từ; “số sự kiện lịch sử” đếm sự kiện duy nhất; “tiền hoàn đã xác nhận” cộng giao dịch hoàn thành công. Không lọc bỏ toàn bộ các sự kiện của đơn đã hủy khi tính lịch sử hoạt động. Báo cáo hiện hành và báo cáo tại một mốc quá khứ cần nói rõ phiên bản, thời điểm chốt và cách xử lý bản điều chỉnh.

## 10. Điều kiện nghiệm thu từ ca giả lập

| Tình huống | Kết quả quan sát được |
|---|---|
| Áp dụng yêu cầu hợp lệ lên đúng `RX-SIM-009/v3` | Có kết quả xử lý và nhật ký; hai sự kiện lịch sử vẫn tra cứu được |
| Chưa hoàn khoản tiền nào | Trạng thái hành chính đã ghi nhận hủy; tài chính còn mở 400.000 đồng |
| Chỉ hoàn thành công 280.000 đồng cho người bệnh | Hiển thị tiền ròng 620.000 đồng, nghĩa vụ còn mở 120.000 đồng; không báo hoàn tất toàn bộ |
| Gửi lại cùng `CAN-SIM-09` | Trả kết quả cũ; không phát sinh thêm hồ sơ hoàn hoặc cộng lại nghĩa vụ |
| Nhận lại `ISS-SIM-01/v1` | Vẫn hai sự kiện duy nhất, tổng phân bổ 500.000 đồng |
| Có bản ghi mới cần xác minh sau mốc chốt | Có ngoại lệ và phiên bản đối chiếu đang mở; không tự xóa lịch sử hoặc hoàn thêm tiền |
| Người ngoài phạm vi cơ sở truy cập | Không đọc hoặc sửa được dữ liệu không được cấp quyền; không lộ chi tiết qua thông báo lỗi |
| Có điều chỉnh hành chính đã xác nhận | Tra được bản gốc, bản thay thế, lý do và tham chiếu; tổng hiện hành không cộng kép phiên bản |
| Xem lịch hẹn, lượt khám và kết quả liên quan | Không có thay đổi dây chuyền không được ủy quyền từ thao tác hủy đơn |

Các điều kiện này kiểm tra tính toàn vẹn nghiệp vụ và khả năng giải thích, không kiểm thử hay xác nhận bất kỳ quyết định chuyên môn nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Xóa lần cấp đã ghi nhận khi hủy đơn | Nhầm trạng thái chứng từ với sự kiện quá khứ, mất bằng chứng giải thích phân bổ | Giữ sự kiện gốc, ghi trạng thái độc lập và cung cấp đường truy ngược từ đơn đã hủy |
| Không thấy lịch sử nên kết luận chưa có sự kiện | Dữ liệu có thể chưa nhận đủ, dẫn đến chốt hoàn trên tập thiếu | Hiển thị mốc xác nhận nguồn và nguồn còn thiếu; chỉ kết luận trong phạm vi đã đối chiếu |
| Hoàn toàn bộ 900.000 đồng không đối chiếu | Bỏ qua 500.000 đồng đã phân bổ, suy ra sai nghĩa vụ | Tách 500.000 đã phân bổ, 400.000 được duyệt hoàn; người bệnh 280.000, BH 120.000 theo đúng ca giả lập |
| Coi duyệt hoàn là tiền đã về | Trộn cho phép thực hiện với bằng chứng giao dịch, thông báo sai trạng thái | Giữ trạng thái chờ; chỉ cộng vào hoàn đã xác nhận khi có bằng chứng phù hợp |
| Cộng cả bản gốc và bản điều chỉnh | Nhầm phiên bản với sự kiện, tăng giả tổng phân bổ | Giữ chuỗi thay thế; tính hiện hành một lần, báo cáo tại mốc phải chỉ rõ phiên bản |
| Bỏ qua bản tin đến muộn vì đơn đã hủy | Dùng trạng thái để loại bằng chứng, sai lệch mất người phụ trách | Nhận vào ngoại lệ có nguồn, mốc và người/nhóm xử lý; xác minh rồi tạo đối chiếu mới |
| Tự mở lại tồn kho từ thao tác hủy | Suy diễn dịch chuyển vật chất từ trạng thái hành chính, ghi nhận điều chưa có bằng chứng | Không sinh thay đổi vật chất từ chức năng này; chỉ giữ tham chiếu tới quy trình ngoài phạm vi khi có xác nhận riêng |
| Xuất toàn bộ hồ sơ vào báo cáo tiền | Ghép dữ liệu quá mức cần thiết, lộ thông tin cho người nhận | Chỉ xuất mã và số liệu tối thiểu; kiểm tra quyền xem/xuất và phạm vi cơ sở ở phía xử lý |

## Bài thực hành

Bốn bài là **bốn ca độc lập**, không chuyển số dư hoặc bản ghi giữa các bài. Chỉ sử dụng tham chiếu quyết định có thẩm quyền đã được cung cấp; không diễn giải nội dung chuyên môn.

### Bài 1. Đối chiếu sau một khoản hoàn

Dùng độc lập ca ở mục 6, không thêm sự kiện mới. Đơn đã ghi nhận hủy và hai bản ghi lịch sử đã được đối chiếu. Sau đó người bệnh được xác nhận đã nhận hoàn 100.000 đồng trong khoản 280.000 đồng đã duyệt. Bên BH giả lập chưa được hoàn khoản nào.

1. Tính tiền ròng còn lại, phần hoàn còn mở theo từng bên và tổng nghĩa vụ hoàn còn mở.
2. Viết một thông báo kết quả hành chính ngắn không gây hiểu nhầm đã hoàn xong tiền.
3. Nêu dữ liệu cần kiểm tra khi nguồn gửi lại `ISS-SIM-02/v1` sau đó; có tăng số sự kiện và số tiền phân bổ không?
4. Liệt kê ít nhất ba liên kết không được mất nếu một phiên bản điều chỉnh hành chính mới được xác nhận.

### Bài 2. Bản tin lặp và yêu cầu xung đột

**Đầu vào:** ca riêng `RX-EX-02` có một sự kiện `SRC-A/E-17/v1` phân bổ 240.000 đồng. `CAN-EX-02`, căn cứ `DEC-EX-02/v1`, phạm vi `SCOPE-A` đã có kết quả. Đợt nhận mới gồm: bản tin trùng `SRC-A/E-17/v1`; `CAN-EX-02` cùng nội dung; và cùng mã yêu cầu nhưng phạm vi đổi thành `SCOPE-B`. Không có phê duyệt hoàn mới.

**Đầu ra:** lập bảng ba dòng với hành động, tác động đến sự kiện/phân bổ/hồ sơ hoàn và dấu vết cần giữ. Chốt số sự kiện duy nhất và tổng phân bổ sau đợt nhận.

### Bài 3. Dữ liệu đến sau mốc đối chiếu

**Đầu vào:** ca riêng `RX-EX-03` đã chốt hành chính theo `CP-EX-03`: thực nhận 700.000, phân bổ xác nhận 400.000, được duyệt hoàn 300.000 đồng; chưa hoàn khoản nào. Sau chốt nhận bằng chứng `E-LATE-03` có thời điểm xảy ra trước mốc nhưng nhận sau, phân bổ đề xuất 90.000 đồng **chưa xác minh**, chưa rõ bên chịu. Có nhóm đối chiếu được phân quyền nhận ngoại lệ.

**Đầu ra:** mô tả bản ghi ngoại lệ gồm nguồn, mốc, hai thời điểm, trạng thái xác minh, nhóm phụ trách và khoản bị ảnh hưởng. Viết cách hiển thị ba trục trạng thái; phân biệt số đã xác nhận tại mốc với số chưa thể chốt. Nêu điều kiện lập đối chiếu mới, không tự cộng 90.000 đồng hoặc tạo hoàn mới.

### Bài 4. Điều chỉnh có phiên bản và phân quyền

**Đầu vào:** ca riêng `RX-EX-04` có `E-41/v1` phân bổ 150.000 và `E-42/v1` phân bổ 250.000 đồng. Điều chỉnh hành chính đã xác nhận `AMD-42` tạo `E-42/v2` thay `v1`, phân bổ hiện hành 230.000 đồng; không có thay đổi nội dung chuyên môn. Chứng từ thu/hoàn cũ đã xác nhận, chưa có dữ kiện chia điều chỉnh theo bên. A được xem lịch sử/lập đối chiếu tại cơ sở X nhưng không được duyệt hoàn; B chỉ thuộc Y; C được đọc nhật ký tại X, không được sửa.

**Đầu ra:** lập bảng hiện hành/lịch sử, tổng phân bổ hiện hành và số sự kiện/phiên bản. Nêu điều không được tự sửa trên chứng từ tiền. Viết ít nhất bốn tiêu chí Given–When–Then phủ A/B/C, không cộng kép và liên kết điều chỉnh. Không suy ra tiền hoàn cho bên nào khi thiếu dữ kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

- Tiền ròng còn lại: 900.000 − 100.000 = **800.000 đồng**. Người bệnh còn chờ 180.000 đồng; bên BH giả lập còn chờ 120.000 đồng; tổng nghĩa vụ còn mở **300.000 đồng**. Kiểm tra: 800.000 = 500.000 đã phân bổ + 300.000 còn phải hoàn theo ca giả lập.
- Thông báo có thể là: “Đã ghi nhận hủy hành chính, giữ 2 bản ghi lịch sử. Đã xác nhận hoàn 100.000 đồng; còn 300.000 đồng chờ xử lý.” Chỉ đưa chi tiết các bên lên màn hình có quyền phù hợp.
- Kiểm tra mã nguồn, mã sự kiện và phiên bản. Bản tin gửi lại cùng sự kiện/phiên bản không làm tăng số lượng sự kiện hoặc tổng phân bổ.
- Các liên kết quan trọng gồm bản gốc với bản thay thế, đơn với sự kiện, sự kiện với phân bổ tiền, yêu cầu với quyết định nguồn và thay đổi với người/nguồn xác nhận. Chứng từ thu/hoàn đã xác nhận phải tiếp tục tra cứu được.

**Bài 2.** Bảng xử lý:

| Đầu vào | Xử lý và dấu vết | Tác động nghiệp vụ |
|---|---|---|
| `SRC-A/E-17/v1` lặp | Nhận diện cùng nguồn/sự kiện/phiên bản, giữ dấu nhận lại | Không thêm sự kiện, phân bổ hoặc hồ sơ hoàn |
| `CAN-EX-02` cùng nội dung | Trả kết quả cũ, giữ liên kết yêu cầu–kết quả | Không tạo lần hủy hoặc nghĩa vụ hoàn thứ hai |
| `CAN-EX-02` thành `SCOPE-B` | Ghi xung đột, giữ nội dung đã nhận và tham chiếu cũ để xác minh | Không ghi đè phạm vi và không phát sinh hoàn mới |

Sau đợt nhận vẫn **1 sự kiện, 240.000 đồng**. Nhiều dấu tiếp nhận không phải nhiều sự kiện nghiệp vụ; cùng mã nhưng khác nội dung không đủ điều kiện trả như bản lặp tương đương.

**Bài 3.** Ngoại lệ nối `RX-EX-03`, `CP-EX-03`, `E-LATE-03` với nguồn, `occurredAt`, `receivedAt` từ bằng chứng; trạng thái “chưa xác minh”, nhóm đối chiếu và khoản hoàn 300.000 đồng bị ảnh hưởng. Đề không cho ngày giờ cụ thể nên ghi trường cần thu thập, không bịa giá trị. Giữ kết quả hành chính đã chốt; dữ liệu hiển thị “có bằng chứng cần đối chiếu sau mốc”; tiền hiển thị số xác nhận tại `CP-EX-03` và cảnh báo chưa chốt khoản hoàn bị ảnh hưởng. Thực nhận/tiền ròng vẫn **700.000**, phân bổ tại mốc **400.000**, nghĩa vụ đã duyệt tại mốc **300.000**, hoàn xác nhận **0 đồng**. Không kết luận phân bổ mới 490.000 hay nghĩa vụ mới 210.000 vì 90.000 và bên chịu chưa xác minh. Chỉ lập phiên bản đối chiếu mới sau xác nhận nguồn, định danh, phiên bản, quan hệ sự kiện và phần theo từng bên; giữ mốc cũ cùng lý do chênh lệch.

**Bài 4.** Hiện hành có `E-41/v1` 150.000 và `E-42/v2` 230.000: tổng **380.000 đồng, 2 sự kiện**. Lịch sử có **3 phiên bản**, gồm thêm `E-42/v1` 250.000; giữ liên kết qua `AMD-42` với bản thay thế. Không sửa số trên chứng từ thu/hoàn đã xác nhận; chênh 20.000 đồng là thay đổi phân bổ cần đối chiếu, chưa đủ dữ kiện kết luận hoàn cho ai. Bộ tiêu chí mẫu:

- Given A chỉ có quyền đối chiếu tại X, When A lập kết luận rồi thử duyệt hoàn, Then lưu kết luận có căn cứ nhưng từ chối duyệt; không phát sinh hoàn.
- Given B thuộc Y, When đọc/xuất đơn ở X, Then từ chối phía xử lý, không lộ lịch sử/số tiền trong lỗi và giữ dấu từ chối theo chính sách.
- Given C chỉ có quyền đọc nhật ký tại X, When xem rồi thử sửa sự kiện, Then cho đọc trong phạm vi, từ chối sửa vì quyền kiểm tra không phải quyền ghi.
- Given `AMD-42` đã xác nhận, When lập báo cáo hiện hành, Then tổng là 380.000, không phải 630.000 đồng, vì không cộng hai phiên bản của cùng sự kiện.
- Given người kiểm tra có quyền, When mở chuỗi điều chỉnh, Then tra được bản gốc, bản thay thế, căn cứ xác nhận và chứng từ cũ, không mất dấu trước đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “Đã ghi nhận hủy” chưa trả lời được tiền đã hoàn hay chưa?
2. Mã sự kiện khác mã phiên bản thế nào khi đếm lịch sử?
3. Vì sao chờ một khoảng thời gian cố định chưa đủ để khẳng định lịch sử đầy đủ?
4. Quyền đọc nhật ký có cho phép sửa bản ghi mà nhật ký trỏ tới không? Vì sao?
5. Vì sao cần cả `occurredAt` và `receivedAt` nhưng vẫn không tự kết luận được tính hợp lệ của dữ liệu đến muộn?
6. Nếu hồ sơ đã được hợp nhất theo một quy trình có phê duyệt riêng, chức năng hủy cần giữ liên kết nào và không được tự làm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kết quả hành chính và giao dịch hoàn là hai trục độc lập. Chỉ bằng chứng giao dịch mới xác nhận số tiền, bên nhận và số còn mở; quyết định cho phép hoàn không chứng minh tiền đã về.
2. Một sự kiện có thể có nhiều phiên bản. Đếm mỗi phiên bản thành sự kiện mới sẽ tăng giả lịch sử và phân bổ; cần khóa nguồn/sự kiện và chuỗi thay thế để tính đúng.
3. Thời gian trôi qua không chứng minh nguồn đã gửi đủ. Cần mốc xác nhận cùng danh sách nguồn theo hợp đồng tích hợp; thiếu thì phải hiển thị giới hạn dữ liệu.
4. Không, quyền kiểm tra và quyền thay đổi tách biệt. Cho sửa vì xem được sẽ phá tính độc lập và khả năng quy trách nhiệm của dấu vết.
5. Hai thời điểm phân biệt lúc sự kiện xảy ra với lúc hệ thống biết, nhưng không xác thực nội dung. Vẫn cần kiểm tra nguồn, định danh, phiên bản, phạm vi và xác nhận có thẩm quyền.
6. Giữ đường tra bằng mã hồ sơ cũ và mã chuẩn mới cùng liên kết đơn, lượt khám, sự kiện gốc. Không tự hợp nhất hoặc sửa liên kết để làm yêu cầu hủy khớp, vì đó là quy trình riêng có kiểm soát.

</details>

## Checklist nghiệm thu

- [ ] Xác minh căn cứ, phiên bản, phạm vi hành chính; không suy diễn nội dung quyết định chuyên môn.
- [ ] Kiểm tra quyền vai trò/cơ sở ở phía xử lý, bao gồm quyền đọc và xuất dữ liệu.
- [ ] Sau hủy vẫn truy được từng sự kiện theo mã nguồn/sự kiện và bản gốc không mất.
- [ ] Hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả không bị thay đổi dây chuyền ngoài ủy quyền.
- [ ] Đọc lại được phiên bản trước/sau, người thực hiện, thời điểm, căn cứ và nhật ký của cùng thay đổi logic.
- [ ] Yêu cầu/bản tin lặp không tăng sự kiện, phân bổ hoặc nghĩa vụ; cùng mã khác nội dung tạo xung đột.
- [ ] Xung đột phiên bản không ghi đè ảnh chụp cũ, không tạo phiếu thành công hoặc yêu cầu hoàn mới.
- [ ] Màn hình tách kết quả hành chính, mốc/độ đầy đủ dữ liệu và tình trạng tiền theo từng bên.
- [ ] Ca mẫu đúng 900.000 = 500.000 + 400.000 trước hoàn; sau hoàn 280.000 thì 620.000 = 500.000 + 120.000 đồng.
- [ ] Dữ liệu đến muộn mở ngoại lệ có nhóm phụ trách, không bị bỏ hay tự chốt khoản hoàn bị ảnh hưởng.
- [ ] Điều chỉnh giữ bản gốc, bản thay thế và căn cứ; báo cáo không cộng kép, chứng từ thu/hoàn cũ không bị sửa mất dấu.
- [ ] Bản xuất/lỗi chỉ chứa dữ liệu tối thiểu theo quyền; không suy diễn dịch chuyển vật chất, quyết định chuyên môn hoặc nghĩa vụ pháp lý.

## 11. Tổng kết

Thiết kế hủy đơn có chất lượng phải trả lời được: đã cập nhật chứng từ nào, căn cứ nguồn nào, sự kiện nào vẫn thuộc lịch sử, dữ liệu đã đối chiếu đến đâu và tiền của mỗi bên đang ở trạng thái nào. Bằng chứng quá khứ không biến mất khi nhãn trạng thái của đơn thay đổi. Mọi điều chỉnh về sau phải bổ sung được lời giải thích có phiên bản, quyền truy cập và trách nhiệm rõ ràng.

## Tài liệu tham khảo

Các nguồn phục vụ thiết kế truy vết và kiểm tra quyền, không quy định cách hủy đơn trong ví dụ. Nhãn trạng thái và quy ước hoàn tiền của bài không phải bộ mã FHIR hay quy tắc áp dụng thực tế. R4 được chọn để tra cứu nhất quán, không được giới thiệu là phiên bản mới nhất.

1. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cách gắn nguồn gốc, chủ thể, hoạt động tạo/điều chỉnh với tài nguyên hoặc phiên bản; đối chiếu yêu cầu giữ chuỗi bản gốc–bản thay thế.
2. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra mục đích nhật ký an toàn, sự kiện truy cập và kết quả; phân biệt bằng chứng thao tác với dữ liệu nghiệp vụ, giới hạn quyền xem/sửa nhật ký.
3. [HL7 FHIR R4 — RESTful API, history và vread](https://hl7.org/fhir/R4/http.html#history): tra đọc lịch sử và phiên bản cụ thể; kiểm tra khả năng hỗ trợ qua CapabilityStatement thay vì giả định mọi hệ thống cung cấp cùng một lịch sử.
