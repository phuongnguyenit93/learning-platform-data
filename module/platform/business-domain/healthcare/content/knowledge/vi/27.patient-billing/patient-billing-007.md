# Tạm ứng và cấn trừ tạm ứng vào nghĩa vụ thanh toán

> **Trọng tâm bài học:** Theo dõi nguồn tạm ứng, số khả dụng và nghĩa vụ của từng bên qua các sự kiện thu, cấn trừ, đảo và hoàn giả lập. **Nguyên tắc cốt lõi:** Cấn trừ chỉ phân bổ nguồn đã xác nhận vào nghĩa vụ đúng bên, đúng phạm vi và đúng phiên bản; không tạo lần thu mới và không xóa dấu vết sự kiện gốc.

## Mục tiêu học tập

- Phân biệt thu tạm ứng, cấn trừ, đảo cấn trừ, giữ số dư và hoàn tất hoàn bằng tác động của từng sự kiện.
- Tính riêng số chưa sử dụng `S`, số khả dụng `A` và nghĩa vụ còn mở của người bệnh/bảo hiểm tại cùng mốc chốt.
- Đặc tả điều kiện cấn trừ theo nguồn, bên chịu phí, phạm vi, phiên bản nghĩa vụ và quyền thực hiện.
- Kiểm chứng yêu cầu gửi lại, hai tác vụ đồng thời và hủy dịch vụ đã cấn mà không ghi nhận tiền hai lần.
- Lập tiêu chí nghiệm thu và dấu vết đối soát cho điều chỉnh nghĩa vụ, hoàn đang chờ, gộp hồ sơ và sửa kết quả có phiên bản.

## 1. Phạm vi nghiệp vụ

Trong vận hành cơ sở y tế, người nộp tiền có thể nộp một khoản tạm ứng trước khi xác định đủ viện phí và phần từng bên phải chịu. Hệ thống cần biết khoản tiền đó đã thực nhận chưa, đang gắn với tài khoản viện phí nào, đã dùng để thanh toán nghĩa vụ nào và còn bao nhiêu có thể sử dụng hoặc hoàn lại. Một ô “số dư người bệnh” không đủ trả lời các câu hỏi này.

Bài học thuộc BUSINESS_DOMAIN_HEALTHCARE, tập trung vào chuỗi nghiệp vụ tiếp nhận, ghi nhận tạm ứng, phân bổ viện phí giữa các bên, cấn trừ, đảo cấn trừ và đối soát. Những khái niệm BA nền tảng không được trình bày lại. Toàn bộ mã, tổ chức, sự kiện và số tiền dưới đây là giả lập; đơn vị tiền là VND. Đây là mô hình sổ nghiệp vụ hành chính để phân tích yêu cầu, không phải hướng dẫn kế toán, pháp luật, tài chính, thanh toán thật, chẩn đoán hoặc điều trị. Không dùng dữ liệu người bệnh, tài khoản ngân hàng hay giao dịch thật để thực hành.

Giả định của bài: cơ sở giả lập chỉ cấn trừ tạm ứng của người bệnh vào phần người bệnh phải chịu đã được phê duyệt; không tự lấy tạm ứng đó để tất toán phần bảo hiểm. Việc hoàn tiền, chuyển phạm vi sử dụng hoặc sửa giao dịch đã xác nhận cần quyền hạn và căn cứ riêng. Đây là chính sách của tình huống học tập, không phải quy tắc bắt buộc cho mọi cơ sở.

## 2. Phân biệt các đối tượng trước khi tính tiền

### 2.1. Hồ sơ, lịch hẹn và lượt khám không phải tài khoản tiền

| Đối tượng | Vai trò trong bài toán tạm ứng | Điều không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh `NB-GIA-007` | Định danh người được phục vụ, liên kết các đối tượng nghiệp vụ | Một hồ sơ không đồng nghĩa một quỹ tiền có thể dùng cho mọi lượt khám |
| Lịch hẹn `LH-GIA-007` | Ghi nhận kế hoạch đến cơ sở | Đặt lịch không chứng minh đã thu tạm ứng hoặc đã phát sinh viện phí |
| Lượt khám `LK-GIA-007` | Phạm vi tiếp nhận và tổ chức thực hiện dịch vụ | Mở hoặc đóng lượt khám không tự tạo, tiêu hoặc hoàn tiền |
| Chỉ định dịch vụ `CD-GIA-007-A` | Tham chiếu yêu cầu thực hiện dịch vụ | Có chỉ định chưa đủ căn cứ để kết luận số tiền phải thu đã được duyệt |
| Kết quả `KQ-GIA-007-A`, phiên bản 1, 2 | Hồ sơ kết quả có lịch sử phiên bản | Sửa kết quả không tự sinh khoản thu mới hoặc khoản hoàn tiền |
| Tài khoản viện phí `TKVP-GIA-007` | Gom các dòng phí, nghĩa vụ theo bên chịu và sự kiện thanh toán trong phạm vi xác định | Không được coi đây là tài khoản ngân hàng hoặc ví thanh toán thực tế |
| Khoản tạm ứng `TU-GIA-007` | Theo dõi nguồn tiền đã xác nhận cùng giới hạn sử dụng | Người nộp tiền, người bệnh và bên chịu phí không nhất thiết là cùng một chủ thể |

Ví dụ, người đại diện giả lập `ND-GIA-01` nộp tạm ứng cho `NB-GIA-007`. Hệ thống giữ riêng người nộp, người được phục vụ, bên chịu phí và người được phép nhận hoàn theo hồ sơ phê duyệt. Không suy ra người đang cầm một bản in hoặc biết mã người bệnh là người có quyền yêu cầu chuyển hay nhận tiền.

### 2.2. Năm khái niệm dễ bị nhập làm một

1. **Yêu cầu thu tạm ứng:** tác vụ đề nghị tiếp nhận tiền. Chưa có xác nhận thực nhận thì chưa làm tăng số dư dùng được.
2. **Xác nhận thu tạm ứng:** sự kiện ghi nhận nguồn tiền đã được xác minh theo quy trình của cơ sở giả lập. Sự kiện có mã riêng, căn cứ xác nhận và người thực hiện.
3. **Cấn trừ tạm ứng:** gắn một phần nguồn tiền đã nhận vào một nghĩa vụ thanh toán cụ thể. Tiền không đi vào cơ sở lần thứ hai; chỉ thay đổi phần chưa sử dụng và phần nghĩa vụ còn mở.
4. **Đảo cấn trừ:** tạo sự kiện ngược với toàn bộ hoặc một phần cấn trừ trước đó, có liên kết tới sự kiện gốc. Đây không phải hoàn tiền và không làm tiền ra khỏi cơ sở.
5. **Hoàn tạm ứng:** ghi nhận tiền thực sự đã được trả lại sau khi được phê duyệt và xác nhận hoàn tất. Đây không phải chỉ là giảm nghĩa vụ hoặc đảo cấn trừ.

Một yêu cầu thu, phiếu thu đã xác nhận và hóa đơn/bảng kê viện phí là những đối tượng khác nhau. Trong mô hình bài học, việc có tạm ứng không tự đánh dấu dịch vụ “đã thanh toán”, không tự xác lập viện phí cuối cùng và không được dùng làm bằng chứng rằng bảo hiểm đã chi trả.

## 3. Tách số dư theo nguồn tiền và theo bên có nghĩa vụ

### 3.1. Các số dư cần hiển thị riêng

| Chỉ tiêu | Ý nghĩa | Ví dụ nhầm lẫn cần tránh |
|---|---|---|
| Tạm ứng đã thu hợp lệ | Nguồn tiền tạm ứng đã được xác nhận | Cộng cả yêu cầu đang chờ xác minh |
| Cấn trừ tạm ứng thuần | Tổng cấn trừ đã ghi nhận trừ phần đã đảo hợp lệ | Cộng giao dịch cấn trừ lại như một khoản tiền mới thu |
| Tạm ứng chưa sử dụng | Nguồn tạm ứng còn lại sau cấn trừ thuần và hoàn đã xác nhận | Đồng nhất với phần người bệnh còn nợ |
| Tạm giữ cho tác vụ đang xử lý | Phần của số chưa sử dụng đang được giữ cho hoàn tiền hoặc tác vụ đã được chấp thuận | Vừa cho hoàn vừa cho cấn trừ cùng một khoản |
| Tạm ứng khả dụng | Phần chưa sử dụng không bị giữ và không bị chặn bởi giới hạn phạm vi | Cho dùng tiền của lượt khám khác chỉ vì chung hồ sơ |
| Nghĩa vụ người bệnh | Phần viện phí đang hiệu lực được phân cho người bệnh | Mặc định bằng tổng phí trừ số tiền bảo hiểm đã thực trả |
| Nghĩa vụ bảo hiểm | Phần viện phí được phân cho bảo hiểm theo phiên bản phê duyệt của tình huống | Coi khoản đề nghị bảo hiểm thanh toán là tiền đã nhận |
| Còn phải thanh toán của từng bên | Nghĩa vụ của bên đó trừ thanh toán thuần đã phân bổ hợp lệ cho bên đó | Dùng tạm ứng thừa của người bệnh để che số bảo hiểm còn thiếu |
| Tiền bảo hiểm nhận chưa phân bổ | Nguồn tiền nhận từ bên bảo hiểm nhưng chưa nối đúng nghĩa vụ | Trộn vào tạm ứng khả dụng của người bệnh |

Cơ sở có thể đồng thời đang giữ tạm ứng chưa sử dụng của người bệnh và còn phải thu bảo hiểm. Hai số này không mâu thuẫn. Chúng phản ánh hai quan hệ khác nhau và không được tự bù trừ trên màn hình tổng hợp.

### 3.2. Công thức cho phạm vi không có chuyển tiền giữa tài khoản

Đặt:

- `R`: tổng thu tạm ứng đã xác nhận hợp lệ của nguồn đang xét.
- `P`: tổng cấn trừ tạm ứng đã ghi nhận.
- `V`: tổng đảo cấn trừ hợp lệ, có liên kết tới các cấn trừ trong `P`.
- `F`: tổng hoàn tạm ứng đã xác nhận hoàn tất.
- `H`: phần đang giữ cho tác vụ chưa hoàn tất.
- `S`: tạm ứng chưa sử dụng.
- `A`: tạm ứng khả dụng về số tiền; vẫn phải kiểm tra điều kiện sử dụng.

```text
Cấn trừ thuần = P - V
S = R - (P - V) - F
A = S - H

Nghĩa vụ còn mở của bên b
  = Nghĩa vụ đã phê duyệt đang hiệu lực của b
    - Thanh toán thuần đã phân bổ cho nghĩa vụ của b
```

Các công thức áp dụng cho cùng tài khoản, cùng nguồn tiền, cùng loại tiền và cùng mốc chốt dữ liệu. `H` là một phần của `S`, không phải tiền đã hoàn và không được trừ thêm vào tổng tiền thực nhận ròng. Nếu có chuyển sang tài khoản khác, cần bổ sung cặp chuyển ra/chuyển vào có đối ứng; không được dùng công thức thiếu phần chuyển rồi kết luận lệch tiền.

Trong phạm vi trạng thái đã đối soát của bài, yêu cầu `0 ≤ V ≤ P`, `0 ≤ H ≤ S` và `S ≥ 0`. Mỗi lần đảo còn phải nằm trong phần chưa đảo của đúng cấn trừ gốc. Nghĩa vụ giảm xuống thấp hơn khoản đang phân bổ là dấu hiệu cần xử lý khoản phân bổ vượt nghĩa vụ; không âm thầm lấy giá trị lớn hơn giữa công nợ tính được và 0 để che chênh lệch.

Nếu xác nhận thu trước đó sai, không sửa trực tiếp số tiền sự kiện gốc. Tạo hồ sơ điều chỉnh có đối ứng, kiểm tra các cấn trừ/hoàn đã phụ thuộc và thực hiện theo phê duyệt riêng; khi đó báo cáo phải tính các sự kiện điều chỉnh vào nguồn thu thuần tương ứng. Không gọi sửa sai phiếu thu là “đảo cấn trừ”, vì hai việc tác động vào hai tầng khác nhau.

### 3.3. Tác động của từng loại sự kiện

| Sự kiện đã được ghi nhận hợp lệ | Tiền thực nhận ròng | Tạm ứng chưa sử dụng `S` | Nghĩa vụ còn mở |
|---|---:|---:|---|
| Thu tạm ứng `x` | Tăng `x` | Tăng `x` | Không đổi |
| Cấn trừ `x` vào phần người bệnh | Không đổi | Giảm `x` | Người bệnh giảm `x`; bảo hiểm không đổi |
| Đảo cấn trừ `x`, chưa điều chỉnh nghĩa vụ | Không đổi | Tăng `x` | Người bệnh tăng `x` |
| Giảm nghĩa vụ người bệnh `x`, chưa xét phân bổ | Không đổi | Không tự đổi | Nghĩa vụ giảm; có thể phải xử lý khoản phân bổ vượt |
| Giữ `x` để chờ hoàn | Không đổi | Không đổi; `A` giảm `x` | Không đổi |
| Hoàn tất hoàn `x` từ phần đang giữ | Giảm `x` | Giảm `x`; giải phóng giữ tương ứng | Không đổi |
| Hủy yêu cầu hoàn chưa thực hiện | Không đổi | Không đổi; phần giữ được giải phóng | Không đổi |
| Nhận tiền bảo hiểm `x`, chưa phân bổ | Tăng `x` | Không đổi | Chưa đổi số còn mở của bảo hiểm |
| Phân bổ tiền bảo hiểm đã nhận `x` | Không đổi | Không đổi | Bảo hiểm giảm `x`; người bệnh không đổi |

Ở dòng đảo cấn trừ, nghĩa vụ gốc chưa thay đổi nên công nợ mở trở lại. Khi một quyết định hủy dịch vụ đồng thời giảm nghĩa vụ và đảo phần đã cấn trừ, phải xét tổng tác động của cả hai sự kiện. Không được chỉ thực hiện nửa đầu rồi tuyên bố tài khoản đã cân.

## 4. Luồng tiếp nhận tạm ứng và sử dụng số dư

```mermaid
flowchart TD
    A[Chọn tài khoản viện phí và phạm vi sử dụng] --> B[Lập yêu cầu thu tạm ứng]
    B --> C{Đã xác minh thực nhận?}
    C -- Chưa rõ --> D[Chờ đối soát - chưa tạo số dư dùng được]
    C -- Không thành công --> E[Đóng yêu cầu thất bại - không tăng tiền]
    C -- Có --> F[Ghi sự kiện thu và nguồn tạm ứng]
    F --> G{Có nghĩa vụ đúng bên đã được duyệt?}
    G -- Chưa --> H[Giữ tạm ứng chưa sử dụng]
    G -- Có --> I[Kiểm tra khả dụng, phạm vi, phiên bản và quyền]
    I --> J{Đủ điều kiện?}
    J -- Không --> K[Từ chối hoặc chuyển xử lý ngoại lệ]
    J -- Có --> L[Ghi cấn trừ liên kết nguồn thu và nghĩa vụ]
    L --> M[Đối soát số dư và phát hành chứng từ nghiệp vụ]
```

### 4.1. Lập và xác nhận thu

Nhân viên chọn đúng tài khoản viện phí và kiểm tra thông tin định danh tối thiểu được phép xem. Yêu cầu thu thể hiện người nộp giả lập, người được phục vụ, số tiền, loại tiền, phạm vi dự kiến sử dụng và lý do. Yêu cầu chưa xác nhận không được tính vào `R`.

Khi có căn cứ xác minh hợp lệ, nhân viên có quyền xác nhận thu ghi một sự kiện duy nhất. Phiếu thu nghiệp vụ tham chiếu sự kiện này. In lại phiếu không tạo sự kiện thu mới. Tải lại màn hình hoặc gửi lại yêu cầu sau mất kết nối cũng không được tạo nguồn tạm ứng thứ hai cho cùng một lần thu.

Nếu kết quả xác minh chưa rõ, yêu cầu ở trạng thái chờ đối soát. Nhân viên không tự suy luận “có thông báo là đã nhận”, cũng không thu lại chỉ để làm màn hình chuyển sang trạng thái thành công. Bài học chỉ mô phỏng các trạng thái hành chính, không kết nối cổng thu hay sử dụng thông tin ngân hàng thật.

### 4.2. Xác định phần nghĩa vụ đủ điều kiện cấn trừ

Trước khi cấn trừ, phải có bảng phân bổ trách nhiệm đang hiệu lực. Với từng dòng dịch vụ, cần biết:

- Mã dòng phí, số lượng, đơn giá và điều chỉnh được duyệt.
- Phần người bệnh, phần bảo hiểm và phần bên khác nếu có.
- Số tiền ở trạng thái ước tính hay đã được phê duyệt trong mô hình nghiệp vụ.
- Phiên bản phân bổ, thời điểm hiệu lực, căn cứ và người phê duyệt.
- Số còn mở của đúng phần nghĩa vụ sẽ nhận cấn trừ.

Trong tình huống của bài, phần bảo hiểm đã xác nhận theo thỏa thuận giả lập không tự chuyển sang người bệnh chỉ vì bảo hiểm chưa trả tiền. Nếu có thay đổi bên chịu phí, đó là một quyết định điều chỉnh trách nhiệm riêng, không phải thao tác thu bổ sung mặc định.

### 4.3. Ghi cấn trừ

Nhân viên lập đề nghị gồm nguồn tạm ứng, khoản nghĩa vụ đích, bên chịu phí, số tiền và phiên bản dữ liệu đã xem. Hệ thống kiểm tra số tiền đề nghị không vượt quá cả `A` lẫn số nghĩa vụ đủ điều kiện còn mở. Nếu tạm ứng thiếu, có thể cấn trừ một phần theo chính sách giả lập và để phần nghĩa vụ còn lại ở trạng thái mở; không tự tạo một nguồn thu để bù phần thiếu.

Nếu nhiều nguồn tạm ứng cùng hợp lệ, mỗi dòng cấn trừ cần chỉ rõ nguồn. Một cách chọn trong bài tập là ưu tiên nguồn được người có quyền chọn, sau đó mới áp dụng thứ tự được cơ sở phê duyệt. Không mặc định nguồn cũ nhất luôn dùng được, vì nguồn đó có thể khác lượt khám, khác người nộp hoặc đang bị giữ để hoàn.

Kết quả cấn trừ hiển thị tối thiểu: mã sự kiện, nguồn và chứng từ thu gốc, nghĩa vụ đích cùng phiên bản, số tiền đã cấn, số dư nguồn còn lại, số nghĩa vụ còn mở và người thực hiện. Giao diện phải ghi “đã cấn trừ từ tạm ứng”, không ghi “vừa thu thêm” cho cùng số tiền.

### 4.4. Không cho hai tác vụ tiêu cùng số dư

Giả sử `S = 400.000`, trong đó `150.000` đang giữ cho yêu cầu hoàn đã được chấp thuận. Khả dụng còn `250.000`. Một đề nghị cấn trừ `300.000` phải bị từ chối hoặc điều chỉnh, dù màn hình khác vẫn đang hiển thị ảnh chụp cũ là `400.000`.

Yêu cầu nghiệp vụ là kiểm tra lại và ghi nhận trên trạng thái mới nhất như một bước nhất quán. Không cho phép cả quầy thu và tác vụ hoàn cùng thông báo thành công rồi xử lý số dư âm vào cuối ngày. Mỗi yêu cầu có mã chống ghi nhận lặp; gửi lại đúng yêu cầu trả lại kết quả trước, không trừ tiền lần nữa. Không đồng nhất mã chống lặp của yêu cầu thu với mã của lần cấn trừ, vì đó là hai hành động độc lập.

## 5. Mô hình sự kiện và dấu vết liên kết

Đây là các nhóm dữ liệu khái niệm để BA mô tả nghiệp vụ, không phải cấu trúc bắt buộc của phần mềm hay chuẩn trao đổi cụ thể.

| Nhóm dữ liệu | Nội dung tối thiểu | Mục đích kiểm soát |
|---|---|---|
| Tài khoản viện phí | Mã tài khoản, đơn vị quản lý, phạm vi lượt khám, loại tiền, trạng thái | Tránh sử dụng chéo phạm vi mà không có căn cứ |
| Nguồn tạm ứng | Mã nguồn, mã sự kiện thu, người nộp giả lập, bên được dùng, giới hạn phạm vi | Truy được nguồn còn dư và quyền sử dụng |
| Nghĩa vụ theo bên | Mã dòng phí, bên chịu, số tiền, phiên bản phân bổ, trạng thái phê duyệt | Không trộn phần người bệnh và bảo hiểm |
| Cấn trừ | Mã sự kiện, nguồn tạm ứng, nghĩa vụ đích, số tiền, phiên bản nghĩa vụ | Chứng minh số tiền đã dùng vào đâu |
| Đảo cấn trừ | Mã đảo, mã cấn trừ gốc, số tiền đảo, lý do, người duyệt | Chặn đảo quá mức hoặc đảo không có gốc |
| Giữ số dư | Mã tác vụ, nguồn bị giữ, số tiền, trạng thái, căn cứ kết thúc giữ | Tránh hoàn và cấn trừ cùng một phần tiền |
| Hoàn tạm ứng | Mã yêu cầu, nguồn, người nhận được phê duyệt bằng mã giả lập, số tiền, kết quả xác nhận | Tách chờ hoàn khỏi hoàn tất |
| Dấu vết kiểm toán | Người thao tác, vai trò, thời điểm ghi, thời điểm hiệu lực, lý do, chứng từ tham chiếu | Dựng lại lịch sử và đối soát theo mốc chốt |

Các sự kiện đã ghi nhận không bị xóa hoặc sửa số tiền tại chỗ. Sai sót được xử lý bằng sự kiện điều chỉnh/đảo có liên kết, cùng hồ sơ phê duyệt tương ứng. Trạng thái hiện tại có thể là kết quả tổng hợp của chuỗi sự kiện; không thay một nhãn trạng thái để làm mất lịch sử.

Quan hệ cần truy vết được:

```text
Phiếu thu nghiệp vụ -> Sự kiện thu -> Nguồn tạm ứng
                                        |
                                        +-> Cấn trừ -> Nghĩa vụ của đúng bên, đúng phiên bản
                                               |
                                               +-> Đảo cấn trừ một phần hoặc toàn bộ

Nguồn tạm ứng -> Giữ để hoàn -> Xác nhận hoàn hoặc giải phóng giữ
Dòng phí -> Quyết định điều chỉnh -> Phiên bản nghĩa vụ mới
```

Một sự kiện thu có thể cấp nguồn cho nhiều lần cấn trừ. Một nghĩa vụ có thể nhận thanh toán từ nhiều nguồn hợp lệ, nhưng tổng phân bổ đang hiệu lực không được vượt nghĩa vụ đã duyệt. Tổng hợp theo các quan hệ này trước khi nối thêm lịch sử kết quả hoặc định danh; nếu nối một sự kiện thu với nhiều phiên bản kết quả rồi cộng số tiền, báo cáo có thể nhân bản tiền dù sổ gốc không sai.

## 6. Sản phẩm mẫu: thu trước, hủy dịch vụ và cấn trừ tiếp

### 6.1. Dữ kiện và chính sách của cơ sở giả lập

- Người bệnh `NB-GIA-007`, lượt khám `LK-GIA-007`, tài khoản viện phí `TKVP-GIA-007`.
- Người đại diện `ND-GIA-01` được phê duyệt nộp và nhận hoàn trong tình huống học tập. Không có dữ liệu cá nhân thật.
- Thu tạm ứng `1.200.000`, được xác nhận bằng sự kiện `THU-007-01`, tạo nguồn `TU-GIA-007`.
- Tổng phí phiên bản 1 là `2.400.000`: người bệnh chịu `900.000`, bảo hiểm giả lập `BH-GIA-A` chịu `1.500.000`. Hai phần đã được phê duyệt trong tình huống; việc bảo hiểm thực trả được theo dõi riêng.
- Chỉ cấn trừ tạm ứng vào phần người bệnh, không chuyển sang tài khoản khác. Không có phí thu/hoàn, chênh lệch tiền tệ hay điều chỉnh ngoài các sự kiện nêu dưới đây.

### 6.2. Nhật ký xử lý và số dư sau từng bước

Trong bảng, “còn mở NB/BH” là số nghĩa vụ chưa nhận phân bổ thanh toán của người bệnh/bảo hiểm, không phải dự đoán số tiền chắc chắn sẽ thu được. “Tiền vào ròng” là tổng tiền đã xác nhận nhận vào trừ khoản đã xác nhận hoàn ra của toàn tình huống, bao gồm nguồn từ bảo hiểm khi phát sinh.

| Bước và sự kiện | Nội dung | Tạm ứng chưa dùng `S` | Còn mở NB | Còn mở BH | Tiền vào ròng |
|---|---|---:|---:|---:|---:|
| 1. `THU-007-01` | Xác nhận thu tạm ứng `1.200.000`, chưa có phí được duyệt | 1.200.000 | 0 | 0 | 1.200.000 |
| 2. `NV-007-v1` | Phê duyệt nghĩa vụ NB `900.000`, BH `1.500.000` | 1.200.000 | 900.000 | 1.500.000 | 1.200.000 |
| 3. `CAN-007-01` | Cấn trừ `900.000` vào nghĩa vụ NB | 300.000 | 0 | 1.500.000 | 1.200.000 |
| 4. `HUY-007-01` + `DAO-007-01` | Giảm phí `300.000`: NB giảm `100.000`, BH giảm `200.000`; đồng thời đảo `100.000` của `CAN-007-01` | 400.000 | 0 | 1.300.000 | 1.200.000 |
| 5. `GIU-007-01` | Giữ `150.000` để chờ hoàn; `A = 250.000` | 400.000 | 0 | 1.300.000 | 1.200.000 |
| 6. `HOAN-007-01` | Xác nhận hoàn tất hoàn `150.000`; giải phóng phần giữ đó | 250.000 | 0 | 1.300.000 | 1.050.000 |
| 7. `DC-007-01` | Phê duyệt điều chỉnh phí tăng `200.000`: NB thêm `80.000`, BH thêm `120.000` | 250.000 | 80.000 | 1.420.000 | 1.050.000 |
| 8. `CAN-007-02` | Cấn trừ tiếp `80.000` từ cùng nguồn tạm ứng vào nghĩa vụ mới của NB | 170.000 | 0 | 1.420.000 | 1.050.000 |
| 9. `THUBH-007-01` | Xác nhận nhận `1.000.000` từ BH, còn chờ phân bổ | 170.000 | 0 | 1.420.000 | 2.050.000 |
| 10. `PBBH-007-01` | Phân bổ `1.000.000` đã nhận vào nghĩa vụ BH | 170.000 | 0 | 420.000 | 2.050.000 |

Tại bước 4, dòng phí bị hủy chỉ là một dịch vụ hành chính giả lập, không cần mô tả chuyên môn y khoa. Quyết định hủy và điều chỉnh phần từng bên phải chịu đã được phê duyệt. Nhóm điều chỉnh nghĩa vụ và đảo cấn trừ được ghi nhận nhất quán; nếu một phần không thành công thì tài khoản được đánh dấu cần xử lý, không công bố đã đối soát xong.

Sau giảm phí, nghĩa vụ NB còn `800.000` và cấn trừ thuần cũng còn `800.000`; vì thế NB không nợ thêm. Nếu chỉ đảo `100.000` mà quên giảm nghĩa vụ, màn hình sẽ hiện sai NB còn nợ `100.000`. Nếu chỉ giảm nghĩa vụ mà quên đảo phần đã cấn, hệ thống lại giữ `100.000` ở phân bổ vượt nghĩa vụ thay vì trả về nguồn tạm ứng.

Tại bước 7, việc tăng phí có căn cứ là quyết định điều chỉnh phí độc lập đã được duyệt. Nó không phát sinh chỉ vì có phiên bản kết quả mới. Tài liệu này không hướng dẫn khi nào dịch vụ y khoa nên được thay đổi hay thực hiện.

### 6.3. Tự đối chiếu phép tính của tình huống

```text
Phí thuần cuối kỳ:
  2.400.000 - 300.000 + 200.000 = 2.300.000

Nghĩa vụ NB:
  900.000 - 100.000 + 80.000 = 880.000

Nghĩa vụ BH:
  1.500.000 - 200.000 + 120.000 = 1.420.000

Tổng trách nhiệm:
  880.000 + 1.420.000 = 2.300.000

Cấn trừ tạm ứng thuần:
  900.000 - 100.000 + 80.000 = 880.000

Tạm ứng chưa dùng:
  1.200.000 - 880.000 - 150.000 = 170.000

NB còn mở: 880.000 - 880.000 = 0
BH còn mở: 1.420.000 - 1.000.000 = 420.000

Tiền vào ròng:
  1.200.000 + 1.000.000 - 150.000 = 2.050.000

Tiền vào ròng = Thanh toán đã phân bổ + Nguồn chưa phân bổ:
  2.050.000 = (880.000 + 1.000.000) + 170.000

Phí thuần + Nguồn chưa phân bổ = Tiền vào ròng + Nghĩa vụ còn mở:
  2.300.000 + 170.000 = 2.050.000 + 420.000
```

Hai đẳng thức cuối là phép kiểm tra cho đúng phạm vi và các giả định của tình huống, không phải công thức thay thế toàn bộ nghiệp vụ kế toán của một cơ sở. Ở mốc cuối không còn tác vụ giữ hoặc khoản tiền bảo hiểm chưa phân bổ. `170.000` là tạm ứng chưa sử dụng của NB; `420.000` là phần BH chưa thanh toán. Không báo “còn phải thu chung `250.000`” bằng cách lấy số thứ hai trừ số thứ nhất.

### 6.4. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Bảng nhật ký ở mục 6.2, phép đối chiếu ở mục 6.3 và bộ tiêu chí dưới đây hợp thành đầu ra nghiệp vụ của tình huống. Mỗi hàng được kiểm chứng trên ảnh chụp trạng thái tại bước được nêu, không chạy cộng dồn các nhánh thử độc lập vào sổ mẫu.

| Mã | Given — trạng thái đầu vào | When — sự kiện giả lập | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `THU-007-01` đã xác nhận `1.200.000`, chưa có nghĩa vụ được duyệt | Gửi lại đúng yêu cầu thu | Trả cùng mã sự kiện; `R = S = 1.200.000`, không có lần thu thứ hai và chưa có cấn trừ |
| AC-02 | Sau bước 2, nghĩa vụ NB `900.000`, BH `1.500.000`, `A = 1.200.000` | Ghi `CAN-007-01` vào phần NB | `S = 300.000`, NB còn mở `0`, BH còn mở `1.500.000`; tiền vào ròng vẫn `1.200.000` |
| AC-03 | Sau bước 3; quyết định hủy được duyệt giảm NB `100.000`, BH `200.000` | Ghi nhóm giảm nghĩa vụ và đảo đúng `100.000` của `CAN-007-01` | Phát hành phiên bản nghĩa vụ mới; `S = 400.000`, NB còn mở `0`, BH còn mở `1.300.000`; giữ liên kết cấn gốc và đảo |
| AC-04 | Sau bước 5, `S = 400.000`, `H = 150.000`, `A = 250.000` | Tác vụ hoàn chưa rõ kết quả, yêu cầu giải phóng giữ để dùng lại tiền được gửi tới | Chưa tăng `F`, chưa giải phóng `H`; chuyển kiểm tra đối soát với người xử lý cụ thể, không báo đã hoàn |
| AC-05 | Sau bước 6, `S = 250.000`, chưa có quyết định tăng phí | Chỉ ghi phiên bản kết quả 2 thay phiên bản 1 | Không sinh `DC-007-01`, thu, hoàn hoặc cấn mới; hai phiên bản kết quả vẫn tra ngược được |
| AC-06 | Sau bước 7, nghĩa vụ NB tăng hợp lệ `80.000`; nguồn còn `250.000` | Ghi `CAN-007-02` theo phiên bản mới | NB còn mở `0`, `S = 170.000`; không ghi thêm tiền vào và BH còn mở `1.420.000` |
| AC-07 | Sau bước 8, chưa nhận tiền BH | Xác nhận `THUBH-007-01`, sau đó mới phân bổ bằng `PBBH-007-01` | Trước phân bổ BH còn mở `1.420.000`; sau phân bổ còn `420.000`; tạm ứng NB luôn là `170.000`, không gộp với nguồn BH |

**Bốn lựa chọn thiết kế và lý do:**

1. **Tách nguồn tiền khỏi nghĩa vụ theo bên.** Nhờ vậy màn hình cuối kỳ đồng thời thể hiện tạm ứng dư NB `170.000` và công nợ BH `420.000`, thay vì bù trừ thành một số làm mất trách nhiệm.
2. **Gắn cấn trừ với dòng nghĩa vụ và phiên bản, không chỉ gắn với hồ sơ NB.** Khi hủy một phần, xác định được đúng `100.000` cần đảo; không phải đảo cả `900.000` hoặc phân bổ lại tùy ý.
3. **Tách giữ số dư khỏi hoàn tất hoàn.** Phần giữ vẫn thuộc `S` nhưng không thuộc `A`, nên kết quả chưa rõ không tạo cơ hội dùng hai lần hoặc làm báo cáo tiền ra trước xác nhận.
4. **Mỗi thao tác có mã yêu cầu, căn cứ và vai trò riêng.** Gửi lại chỉ tra kết quả đã ghi; điều chỉnh/đảo giữ sự kiện gốc. Người đọc báo cáo truy được ai phê duyệt và đối chiếu tại đúng mốc dữ liệu.

Nhánh ngoại lệ ở AC-04 không đi tiếp vào bước 6 cho tới khi có xác nhận kết quả. Nếu nhóm thay đổi tại AC-03 chưa ghi đủ, gắn trạng thái cần xử lý và giữ nguyên chứng cứ; không dùng màn hình tổng hợp chưa nhất quán để kết luận đã đối soát. Đây là ngoại lệ của sổ mô phỏng, không phải chỉ dẫn thực hiện hoàn hoặc chuyển tiền thật.

## 7. Hủy, đảo cấn trừ và hoàn: quyết định nào đi trước?

### 7.1. Hủy dịch vụ chưa cấn trừ

Nếu dịch vụ bị hủy hợp lệ trước khi nhận phân bổ thanh toán, điều chỉnh dòng phí và phần nghĩa vụ tương ứng. Không có cấn trừ gốc thì không tạo “đảo cấn trừ” giả. Tạm ứng vẫn ở trạng thái chưa sử dụng, trừ phần đang được dùng cho nghĩa vụ khác.

### 7.2. Hủy dịch vụ đã nhận cấn trừ

Quy trình cần xác định dòng phí nào được giảm, phần giảm thuộc bên nào và những cấn trừ nào đang gắn vào phần nghĩa vụ đó. Sau khi được duyệt, ghi giảm nghĩa vụ cùng đảo số phân bổ không còn phù hợp, có liên kết tới dòng gốc và phiên bản mới. Không đảo toàn bộ một phiếu cấn `900.000` khi chỉ có `100.000` liên quan đến phần bị hủy.

Nếu `CAN-007-01` đã được đảo `100.000`, gửi lại cùng yêu cầu đảo phải trả lại kết quả đó; không đảo thêm. Một đề nghị đảo tiếp chỉ được xét trong phần còn chưa đảo của sự kiện gốc và theo căn cứ mới hợp lệ.

### 7.3. Có số dư chưa dùng chưa đồng nghĩa tự động hoàn

Đảo cấn trừ có thể tăng `S`, nhưng chưa trả tiền ra ngoài. Yêu cầu hoàn phải kiểm tra quyền yêu cầu, người nhận theo hồ sơ được phê duyệt, nguồn tiền, số dư còn dùng được và các tác vụ đang giữ. Trong bài tập chỉ dùng mã giả cho người nhận, không thu thập thông tin thanh toán thật.

Một yêu cầu hoàn được duyệt nhưng chưa hoàn tất chỉ tạo phần giữ. Khi xác nhận hoàn tất mới tăng `F`. Nếu thất bại được xác định chắc chắn, giải phóng giữ theo quy trình. Nếu chưa biết kết quả thì giữ nguyên trạng thái chờ đối soát, không thử lại như một yêu cầu hoàn mới và không cho sử dụng lại cùng phần tiền.

### 7.4. Chuyển số dư khác với hoàn và khác với gộp hồ sơ

Muốn dùng phần tạm ứng còn thừa cho lượt khám khác, cần một nghiệp vụ chuyển có kiểm tra phạm vi và phê duyệt riêng. Chuyển ra và chuyển vào có cùng mã đối ứng, không làm tăng tổng tiền cơ sở đã nhận. Nếu chuyển không được phép thì giữ số dư ở tài khoản gốc và hiển thị rõ, không tự cho cấn trừ chéo.

Gộp hai hồ sơ người bệnh trùng chỉ xác lập quan hệ định danh sau khi con người kiểm tra và phê duyệt; nó không tự hợp nhất các nguồn tiền hoặc xóa các nghĩa vụ tài chính. Lịch sử mã cũ, nguồn thu, người nộp và chứng từ vẫn phải tra ngược được. Không coi hai phiếu thu giống số tiền là một phiếu thu trùng nếu chưa xác minh đó là cùng một lần thu.

## 8. Ngoại lệ cần đặc tả bằng trạng thái và kết quả mong đợi

| Tình huống giả lập | Rủi ro | Kết quả nghiệp vụ mong đợi |
|---|---|---|
| Người dùng đặt hai lịch hẹn trùng nhưng chỉ có một lượt khám hợp lệ | Thu/cấn hai lần nếu xử lý theo số lịch hẹn | Kiểm tra lịch trùng, gắn đúng lượt; không sinh sự kiện tiền chỉ vì xuất hiện lịch thứ hai |
| Gửi lại yêu cầu thu sau khi màn hình mất kết nối | Nhân đôi `R` | Truy kết quả theo mã yêu cầu, giữ một sự kiện thu gốc |
| Cấn vào nghĩa vụ đang ước tính | Thanh toán sai phần chịu phí | Theo chính sách bài tập, chưa cho ghi cấn chính thức; chờ phê duyệt phiên bản nghĩa vụ |
| Quầy A cấn `300.000`, quầy B đồng thời giữ hoàn `200.000` khi `S = 400.000` | Tổng sử dụng vượt nguồn | Chỉ ghi các tác vụ thỏa số khả dụng mới nhất; tác vụ còn lại nhận kết quả cần tải lại/điều chỉnh |
| Thuộc cùng hồ sơ nhưng khác tài khoản viện phí | Cấn nhầm phạm vi | Từ chối nếu chưa có chuyển phạm vi được duyệt |
| BH chưa trả đủ dù phần NB đã cấn hết | Thu nhầm lại từ NB | Hiển thị công nợ BH, không tự chuyển sang NB |
| Đề nghị BH chi trả bị thay đổi | Tự áp phần bị từ chối sang NB | Chờ quyết định phân lại trách nhiệm và phiên bản nghĩa vụ; phân biệt đề nghị, phê duyệt và tiền nhận |
| Phiên bản kết quả đổi từ 1 sang 2 | Thu lại chỉ do kết quả có phiên bản mới | Giữ liên kết hai phiên bản; chỉ điều chỉnh phí khi có căn cứ nghiệp vụ tài chính được duyệt riêng |
| Đóng lượt khám khi còn tạm ứng dư hoặc hoàn đang chờ | Bỏ quên khoản phải xử lý | Ghi trạng thái tài chính độc lập; đưa số dư/tác vụ chờ vào danh sách theo dõi |
| Hủy nghĩa vụ trong khi cấn trừ đang được ghi | Cấn vào nghĩa vụ đã hết hiệu lực | Kiểm tra lại phiên bản tại thời điểm ghi; không ghi đồng thời hai kết quả mâu thuẫn |
| Phiếu thu được in lại hoặc dữ liệu đến từ kênh báo cáo khác | Đếm thêm tiền | In lại giữ cùng mã sự kiện; báo cáo khử trùng theo định danh nghiệp vụ, không theo số bản in |

Quyết định kết thúc lượt khám hành chính và quyết định sử dụng/trả kết quả chuyên môn không được suy ra từ công nợ trong bài học. Nếu cơ sở có chính sách giao tiếp giữa các quy trình, BA phải ghi nhận chính sách đã được cơ quan có thẩm quyền nội bộ xác nhận; không tự đặt quy tắc ngừng dịch vụ, giấu kết quả hoặc quyết định y khoa để xử lý nợ.

## 9. Quyền truy cập và phân tách trách nhiệm

Đề xuất quyền dưới đây là mô hình giả lập để kiểm chứng yêu cầu, không phải quy định áp dụng cho mọi cơ sở.

| Vai trò | Dữ liệu cần xem | Tác vụ được giao | Giới hạn |
|---|---|---|---|
| Tiếp nhận | Định danh hành chính tối thiểu, lịch hẹn, lượt khám, trạng thái tài khoản | Liên kết đúng tài khoản, lập đề nghị chuyển xử lý | Không tự xác nhận thu hoặc sửa nghĩa vụ |
| Thu ngân | Nguồn tạm ứng, chứng từ nghiệp vụ, phần phải thu NB, số khả dụng | Thu/cấn trừ trong hạn mức và phạm vi được giao | Không tự thay bên chịu phí; không vừa đề nghị vừa duyệt ngoại lệ hoàn |
| Nhân viên đối soát BH | Phần phí và phân bổ liên quan BH, hồ sơ đối soát cần thiết | Kiểm tra tiền BH nhận và phân bổ theo quyền | Không dùng tạm ứng NB để xóa công nợ BH |
| Người phê duyệt điều chỉnh | Dòng phí, phiên bản trách nhiệm, căn cứ hủy/đảo/hoàn | Phê duyệt thay đổi trong thẩm quyền | Không xóa sự kiện gốc để làm báo cáo khớp |
| Người thực hiện hoàn | Yêu cầu đã duyệt, nguồn đủ điều kiện, mã người nhận giả lập | Xác nhận kết quả thực hiện theo nhiệm vụ | Không tự tăng số hoàn hoặc đổi người nhận |
| Người kiểm tra/kiểm toán nội bộ | Chuỗi sự kiện và dấu vết truy cập theo phạm vi | Đối chiếu, phát hiện bất thường | Quyền xem không mặc định kèm quyền sửa |
| Người bệnh/đại diện được xác minh | Chứng từ và nghĩa vụ được phép xem của đúng phạm vi | Xem, đề nghị xử lý hoặc hoàn theo quy trình | Không xem nghĩa vụ của người khác hoặc dữ liệu BH vượt phạm vi được phép |

Không cần đưa nội dung kết quả chuyên môn vào màn hình cấn trừ nếu chỉ mã dịch vụ và trạng thái hành chính đã đủ. Xuất báo cáo chỉ kèm thông tin tối thiểu cần cho người nhận. Ghi dấu vết cả việc duyệt, từ chối, đảo và truy cập dữ liệu nhạy cảm theo chính sách của cơ sở giả lập.

## 10. Đối soát và các câu hỏi BA phải chốt

### 10.1. Đối soát theo đúng tầng

1. **Tầng nguồn thu:** mỗi lần thu đã xác nhận có một định danh; yêu cầu chờ xác minh không nằm trong nguồn khả dụng; bản in lại không tăng tiền.
2. **Tầng sử dụng nguồn:** thu bằng cấn trừ thuần cộng hoàn đã xác nhận cộng số chưa sử dụng, có bổ sung chuyển/điều chỉnh nếu phạm vi thực sự có các nghiệp vụ này.
3. **Tầng nghĩa vụ:** tổng phần từng bên chịu khớp phí thuần; thanh toán thuần gắn đúng bên và phiên bản; phần chưa thanh toán còn được theo dõi.
4. **Tầng tác vụ chờ:** giữ để hoàn, kết quả chưa rõ, phân bổ chưa hoàn tất và điều chỉnh dở dang có danh sách riêng, chủ xử lý và mốc xem lại.
5. **Tầng lịch sử:** từ báo cáo tổng đi xuống được chứng từ, sự kiện gốc, sự kiện đảo và quyết định điều chỉnh. Có thể dựng lại số dư tại một mốc chốt mà không lấy lẫn dữ liệu của các thời điểm khác nhau.

Báo cáo nên tách ít nhất ba khối: nguồn tiền theo bên nộp/nguồn nhận; nghĩa vụ và thanh toán theo bên chịu; ngoại lệ đang chờ xử lý. Cộng doanh số thu từ sự kiện thu/hoàn có hiệu lực, không cộng thêm sự kiện cấn trừ. Khi có thay đổi ghi muộn, báo cáo phải nêu rõ mốc dữ liệu, thời điểm hiệu lực và cách thể hiện điều chỉnh, không lặng lẽ sửa báo cáo đã chốt.

### 10.2. Những quyết định cần lấy từ đơn vị nghiệp vụ

- Tạm ứng thuộc phạm vi lượt khám, đợt phục vụ hay tài khoản viện phí nào? Có được dùng chéo đơn vị hoặc lượt không?
- Căn cứ nào xác nhận thực nhận? Ai giải quyết trường hợp chưa rõ kết quả?
- Khi nào phần người bệnh phải chịu đủ điều kiện cấn trừ: lúc dự kiến, được duyệt hay chốt bảng kê?
- Cấn tự động theo chính sách hay do nhân viên xác nhận? Nếu tự động thì sự kiện nào kích hoạt và giới hạn nào vẫn bắt buộc kiểm tra?
- Khi có nhiều nguồn, dùng theo thứ tự nào và phải giữ điều kiện của người nộp ra sao?
- Ai được đề nghị, duyệt, thực hiện hoàn hoặc chuyển? Quy định hạn mức và xung đột vai trò thế nào?
- Khi BH thay đổi mức chi trả, ai phê duyệt trách nhiệm mới và cách xử lý phần đã cấn?
- Tài khoản còn tiền dư, công nợ hoặc tác vụ chưa rõ có được đóng tài chính không? Đóng lượt khám có ý nghĩa gì khác với đóng tài chính?

Kết quả phân tích nên có danh mục sự kiện, bảng chuyển trạng thái, bảng tác động số dư, quy tắc phân bổ theo bên, ma trận quyền và bộ tình huống kiểm chứng bằng mã giả. Đây là những đầu ra trực tiếp phục vụ quy trình viện phí, không phải một bản mô tả chung về quản lý giao dịch.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng cả thu `1.200.000` và cấn `900.000` thành tiền vào `2.100.000` | Nhầm phân bổ nội bộ với tiếp nhận nguồn; báo cáo thu bị phóng đại | Chỉ cộng sự kiện thu/hoàn đã xác nhận vào tiền vào ròng. Cấn `900.000` chỉ giảm `S` và phần NB còn mở |
| Dùng `S = 400.000` làm hạn mức cấn dù đang giữ `150.000` | Bỏ qua tác vụ chờ; cùng phần tiền có thể vừa cấn vừa chờ hoàn | Hiển thị `S`, `H`, `A` riêng; kiểm lại `A = 250.000` khi ghi, không theo ảnh chụp cũ |
| Đã đảo `100.000` khi hủy nhưng không giảm nghĩa vụ NB | Chỉ thực hiện một nửa thay đổi; NB bị báo nợ sai `100.000` | Liên kết quyết định hủy, phiên bản nghĩa vụ và đảo đúng phần gốc; chưa nhất quán thì gắn cần xử lý, chưa chốt đối soát |
| Gọi yêu cầu hoàn đã duyệt là “đã hoàn tiền” | Gộp phê duyệt với xác nhận kết quả; làm giảm tiền vào ròng khi tiền chưa được ghi nhận ra | Khi chờ chỉ tăng `H`; chỉ tăng `F` khi hoàn tất đã được xác nhận. Chưa rõ kết quả thì giữ chờ, không tạo yêu cầu mới để thử lại |
| Lấy tạm ứng NB còn `170.000` bù công nợ BH `420.000` | Trộn nguồn, bên chịu và bên nộp; che nợ BH và dùng sai phạm vi tiền NB | Giữ hai khối riêng; theo giả định bài chỉ cấn nguồn NB vào nghĩa vụ NB, công nợ BH vẫn `420.000` |
| Xóa cấn gốc hoặc tạo đảo mới mỗi lần gửi lại | Thiếu liên kết gốc và mã yêu cầu; không dựng lại được số dư hoặc đảo vượt nguồn | Lưu sự kiện gốc, đảo tham chiếu nó, kiểm phần chưa đảo; gửi lại cùng yêu cầu trả cùng kết quả, không cộng thêm `V` |
| Tự chuyển tiền sau gộp hồ sơ hoặc thu lại khi có kết quả phiên bản 2 | Nhầm thay đổi định danh/chuyên môn với căn cứ tài chính | Giữ mã cũ và lịch sử phiên bản; chuyển phạm vi hoặc đổi nghĩa vụ chỉ khi có nghiệp vụ riêng đã được duyệt |
| Cho người đề nghị hoàn tự đổi người nhận rồi xác nhận hoàn | Nhầm quyền xem/đề nghị với quyền duyệt và thực hiện; vượt phạm vi ủy quyền của tình huống | Áp ma trận vai trò, đối chiếu mã người nhận đã duyệt và lưu dấu vết từ chối; bài thực hành không nhập thông tin thanh toán thật |

## Bài thực hành

Mỗi bài là một sổ mô phỏng độc lập, cùng đơn vị VND, không chuyển số dư giữa các bài. Không kết nối ngân hàng, cổng thu hay dữ liệu cá nhân thật.

### Bài 1. Phân biệt nguồn và phần phải thanh toán

Tài khoản `TKVP-BT-01` có một lần thu tạm ứng đã xác nhận `800.000`, không có giữ/hoàn/đảo. Phí được duyệt `1.200.000`: NB chịu `500.000`, BH chịu `700.000`. Đã cấn `400.000` vào đúng phần NB; chưa nhận tiền BH. Nhân viên in lại phiếu thu hai lần.

Yêu cầu đầu ra: một dòng báo cáo gồm `R`, cấn thuần, `S`, `A`, NB còn mở, BH còn mở và tiền vào ròng; giải thích số lần in lại có tác động gì tới báo cáo. Kết luận đề nghị cấn tiếp `150.000` vào NB có được ghi nguyên số không.

### Bài 2. Hai tác vụ cạnh tranh và yêu cầu gửi lại

Tài khoản `TKVP-BT-02` có `R = 500.000`, đã cấn NB `100.000`, `H = F = V = 0`, NB còn mở `350.000`. Hai yêu cầu mới đã đủ quyền và đúng phạm vi: `C-02` cấn NB `200.000`; `G-02` giữ chờ hoàn `250.000`. Mỗi yêu cầu chỉ được ghi đủ số đã đề nghị hoặc bị từ chối; không tự chia nhỏ. Trạng thái phải được kiểm lại khi ghi.

Yêu cầu đầu ra: lập bảng cho hai thứ tự độc lập `C-02` trước `G-02` và `G-02` trước `C-02`; nêu tác vụ thành công/thất bại cùng `S`, `H`, `A`, NB còn mở cuối mỗi nhánh. Sau đó mô tả gửi lại đúng mã yêu cầu đã thành công ảnh hưởng thế nào tới số dư và mã sự kiện.

### Bài 3. Hủy một phần, đảo và giữ chờ hoàn

Tài khoản giả lập `TKVP-BT-07` không liên quan tới tình huống ở mục 6. Không cộng dữ liệu hai tài khoản.

1. Thu tạm ứng đã xác nhận `600.000`.
2. Phí được phê duyệt `1.200.000`: NB chịu `450.000`, BH chịu `750.000`.
3. Cấn trừ `300.000` vào phần NB.
4. Một quyết định hợp lệ giảm phí `200.000`: NB giảm `50.000`, BH giảm `150.000`. Trong `300.000` đã cấn có `50.000` gắn trực tiếp với phần nghĩa vụ bị hủy; tạo đảo cấn trừ tương ứng. Không tự phân bổ số vừa đảo sang dòng còn mở khác.
5. Giữ `100.000` để chờ hoàn. Chưa có xác nhận hoàn tất.

Yêu cầu:

- Liệt kê từng sự kiện thu, nghĩa vụ, cấn trừ, điều chỉnh, đảo và giữ. Chỉ rõ sự kiện nào làm tiền vào/ra thực sự.
- Tính tạm ứng chưa dùng, khả dụng, công nợ NB và công nợ BH sau bước 5.
- Kiểm tra đề nghị cấn tiếp `280.000` có được chấp nhận ở trạng thái đó không.
- Mô tả kết quả khi cùng yêu cầu đảo ở bước 4 được gửi lại; không giả định đó là căn cứ mới.
- Giải thích vì sao yêu cầu hoàn đang chờ không được trình bày là đã hoàn tiền.

### Bài 4. Thiết kế kiểm chứng liên kết và phân quyền

Tài khoản `TKVP-BT-04` của `NB-BT-04` có thu xác nhận `900.000`, đã cấn `600.000` vào toàn bộ nghĩa vụ NB `600.000`; BH chịu `800.000` và chưa thanh toán; không có giữ/hoàn/đảo trước đó. Dùng thêm các dữ kiện độc lập về đối tượng, không coi chúng là khoản thu:

- Hai lịch hẹn `LH-04A`, `LH-04B` cùng tham chiếu một lượt khám `LK-04`; chỉ có một sự kiện thu nêu trên.
- Con người đã phê duyệt gộp định danh `NB-BT-04X` về `NB-BT-04`. Tài khoản riêng `TKVP-BT-04X` có tạm ứng chưa dùng `100.000`; chưa có phê duyệt chuyển tiền giữa hai tài khoản.
- Kết quả `KQ-04` được sửa từ phiên bản 1 sang 2, có căn cứ sửa và lưu vết; riêng việc này không có quyết định điều chỉnh phí.
- Sau đó có quyết định hủy một dịch vụ hành chính riêng, đã duyệt giảm nghĩa vụ NB `150.000`, BH `100.000`; đúng `150.000` cấn trước đó gắn với phần NB bị hủy nên phải đảo tương ứng.
- Người có quyền đã duyệt giữ `120.000` từ `TKVP-BT-04` để chờ hoàn, nhưng kết quả hoàn chưa rõ. Nhân viên tiếp nhận không có quyền xác nhận hoàn muốn đánh dấu hoàn tất.

Yêu cầu đầu ra: viết sáu tiêu chí Given–When–Then, lần lượt kiểm chứng lịch hẹn trùng, gộp hồ sơ, sửa kết quả, hủy và đảo, giữ khi chưa rõ kết quả, và chặn xác nhận vượt quyền. Tính bảng kết thúc riêng cho `TKVP-BT-04` gồm nghĩa vụ NB/BH, cấn thuần, `S`, `H`, `A`, NB/BH còn mở, tiền vào ròng; nêu các liên kết kiểm toán phải giữ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `R = 800.000`, cấn thuần `400.000`, `S = A = 400.000`, NB còn mở `100.000`, BH còn mở `700.000`, tiền vào ròng `800.000`. Hai bản in giữ nguyên mã thu nên không tăng nguồn. Đề nghị `150.000` không được ghi nguyên số vì vượt NB còn mở `100.000`, dù khả dụng đủ; muốn cấn `100.000` phải dùng yêu cầu hợp lệ theo chính sách giả lập, không âm thầm sửa yêu cầu ban đầu.

**Bài 2.** Trước hai nhánh, `S = A = 400.000`. Kết quả khi kiểm và ghi nhất quán:

| Thứ tự | Tác vụ thứ nhất | Tác vụ thứ hai | `S` cuối | `H` cuối | `A` cuối | NB còn mở |
|---|---|---|---:|---:|---:|---:|
| `C-02` rồi `G-02` | Cấn `200.000` thành công | Giữ `250.000` bị từ chối vì chỉ còn `200.000` khả dụng | 200.000 | 0 | 200.000 | 150.000 |
| `G-02` rồi `C-02` | Giữ `250.000` thành công | Cấn `200.000` bị từ chối vì chỉ còn `150.000` khả dụng | 400.000 | 250.000 | 150.000 | 350.000 |

Gửi lại đúng yêu cầu thành công trả lại cùng mã và kết quả, không tạo cấn hoặc giữ thêm. Cả hai nhánh đều có tiền vào ròng `500.000` vì cấn và giữ không phải thu/hoàn. Không chấp nhận cả hai cùng thành công vì tổng dùng nguồn `450.000` vượt khả dụng ban đầu `400.000`.

**Bài 3.** Chuỗi sự kiện gồm thu `600.000`, nghĩa vụ v1 NB/BH `450.000/750.000`, cấn `300.000`, giảm nghĩa vụ NB/BH `50.000/150.000` sang v2, đảo đúng `50.000`, giữ `100.000`. Chỉ thu tạm ứng làm tiền vào; các bước còn lại chưa làm tiền ra. Phần đối chiếu số học: cấn trừ thuần còn `250.000`; `S = 600.000 - 250.000 = 350.000`; `A = 350.000 - 100.000 = 250.000`. Nghĩa vụ NB còn `400.000`, công nợ NB còn `150.000`; nghĩa vụ và công nợ BH cùng bằng `600.000` vì chưa nhận/phân bổ thanh toán BH. Đề nghị cấn `280.000` vượt cả số khả dụng `250.000` và công nợ NB `150.000`, nên không được ghi nguyên số tiền đó. Tiền vào ròng vẫn là `600.000`; chưa có tiền hoàn ra. Gửi lại cùng yêu cầu đảo chỉ trả kết quả đã có, không tăng `S` thêm lần nữa. Khoản giữ chỉ hạn chế dùng nguồn; thiếu xác nhận hoàn tất thì chưa tăng `F` và chưa thể báo đã hoàn tiền.

**Bài 4.** Một bộ tiêu chí đáp ứng dữ kiện:

| # | Given | When | Then |
|---|---|---|---|
| 1 | Hai lịch cùng `LK-04`, một thu xác nhận | Mở báo cáo theo tài khoản | Chỉ tính thu `900.000` một lần; lịch hẹn không nhân số tiền |
| 2 | Gộp định danh đã duyệt, chưa duyệt chuyển tiền | Xem nguồn khả dụng của `TKVP-BT-04` | Không cộng `100.000` của tài khoản X; vẫn tra được mã cũ và nguồn riêng |
| 3 | Kết quả v1 còn trong lịch sử, chưa có căn cứ đổi phí | Ghi kết quả v2 | Liên kết v1/v2 và căn cứ sửa; không đổi nghĩa vụ hoặc tạo thu/hoàn chỉ do v2 |
| 4 | Quyết định hủy đã duyệt, `150.000` phân bổ đúng dòng bị hủy | Ghi giảm nghĩa vụ và đảo liên kết cấn gốc | Nghĩa vụ NB/BH còn `450.000/700.000`, cấn thuần `450.000`, `S = 450.000`; không tạo tiền ra |
| 5 | Giữ `120.000` được duyệt, kết quả hoàn chưa rõ | Đối soát trạng thái hiện tại | `H = 120.000`, `A = 330.000`, `F = 0`; giữ chờ với người xử lý, không dùng lại phần giữ |
| 6 | Tiếp nhận không có quyền xác nhận hoàn | Vai trò đó đề nghị đánh dấu hoàn tất | Từ chối thao tác, lưu dấu vết; không đổi `F`, `H` hoặc người nhận đã duyệt |

Bảng cuối của tài khoản chính: nghĩa vụ NB `450.000`, BH `700.000`; cấn thuần `450.000`; `S = 450.000`, `H = 120.000`, `A = 330.000`; NB còn mở `0`, BH còn mở `700.000`; tiền vào ròng `900.000`. Kiểm `900.000 = 450.000 + 450.000`; phần giữ đã nằm trong `S`, không cộng thêm lần nữa. Tài khoản X giữ số dư riêng `100.000`. Dấu vết gồm lịch–lượt–tài khoản, ánh xạ định danh và phê duyệt gộp, dòng phí–phiên bản nghĩa vụ–cấn–đảo, nguồn thu–giữ–yêu cầu hoàn, kết quả v1/v2, người duyệt/thực hiện và lần từ chối vượt quyền. Các liên kết này giải thích được số dư mà không phải đọc nội dung chuyên môn trên màn hình cấn trừ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nộp tạm ứng không mặc nhiên là người được quyền nhận hoàn?
2. Tại sao một sự kiện đảo cấn trừ có thể làm tăng tạm ứng chưa dùng nhưng không làm giảm tiền vào ròng?
3. `H` là một phần của `S`; nếu báo cáo trừ `H` thêm khỏi tiền vào ròng thì sai ở đâu?
4. Một thông báo BH đã phát hành thanh toán có đủ để giảm ngay công nợ BH trong mô hình bài không? Cần phân biệt những bước nào?
5. Vì sao không dùng `max(công nợ tính được, 0)` để che khoản phân bổ vượt nghĩa vụ sau điều chỉnh?
6. Đóng lượt khám có thể đồng thời đóng tài chính khi vẫn còn tạm ứng dư hoặc hoàn chưa rõ kết quả không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Vai trò không đồng nhất.** Người nộp, người được phục vụ, bên chịu phí và người nhận hoàn phải có định danh và căn cứ ủy quyền/phê duyệt riêng của tình huống. Biết mã NB hoặc cầm bản in không chứng minh quyền nhận hoàn.
2. **Đảo chỉ thu hồi một phân bổ nội bộ.** `V` tăng nên cấn thuần giảm và `S` tăng; chưa có sự kiện hoàn tất hoàn làm `F` tăng, vì vậy chưa ghi nhận tiền ra.
3. **Nhầm giữ với chi ra.** Giữ chỉ làm `A = S - H` thấp hơn `S`. Trừ thêm khỏi tiền vào ròng sẽ mô tả một lần hoàn chưa xảy ra và phá phép đối chiếu nguồn–sử dụng.
4. **Chưa đủ.** Phải tách thông báo trạng thái, xác minh nguồn đã nhận và phân bổ vào nghĩa vụ BH. Trong bài chỉ sau phân bổ hợp lệ mới giảm phần BH còn mở; không trộn nguồn BH vào tạm ứng NB.
5. **Vì sẽ mất tín hiệu sai lệch.** Giá trị âm có thể chỉ ra thanh toán phân bổ vượt nghĩa vụ mới. Cần xác định phần liên quan, phê duyệt điều chỉnh/đảo và giữ dấu vết, không dùng phép chặn số để giả tạo cân bằng.
6. **Không tự suy ra.** Đóng hành chính và đóng tài chính là hai quyết định riêng; nguồn dư hoặc tác vụ chưa rõ vẫn cần trạng thái, người xử lý và mốc xem lại. Chính sách đóng tài chính phải được chốt riêng, không tự xóa số dư hoặc quyết định việc chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ hồ sơ NB, lịch hẹn, lượt khám, chỉ định, kết quả có phiên bản và tài khoản viện phí bằng các mã giả lập.
- [ ] Mỗi thu xác nhận có một định danh; yêu cầu chờ, bản in lại và lịch hẹn trùng không làm tăng `R`.
- [ ] Mỗi cấn trừ chỉ rõ nguồn, nghĩa vụ đích, bên chịu và phiên bản được duyệt; số cấn không vượt `A` hoặc nghĩa vụ còn mở.
- [ ] Kiểm `S = R - (P - V) - F`, `A = S - H`, `0 ≤ V ≤ P`, `0 ≤ H ≤ S` trên cùng phạm vi và mốc chốt.
- [ ] Kiểm tổng trách nhiệm từng bên bằng phí thuần; giữ riêng tiền BH nhận chưa phân bổ và công nợ BH.
- [ ] Thử gửi lại từng loại yêu cầu và hai tác vụ cạnh tranh; không có ghi nhận lặp hoặc sử dụng vượt nguồn.
- [ ] Khi hủy phần đã cấn, kiểm cả giảm nghĩa vụ lẫn đảo đúng phần gốc; nhóm chưa nhất quán không được báo đã đối soát.
- [ ] Yêu cầu hoàn chưa rõ kết quả còn phần giữ, chưa tăng `F`, có chủ xử lý và mốc xem lại; chỉ dùng mã người nhận giả lập.
- [ ] Gộp định danh và sửa kết quả giữ lịch sử, không tự chuyển nguồn, đổi phí hoặc tạo thu/hoàn.
- [ ] Ma trận quyền chặn tự duyệt ngoại lệ, xác nhận hoàn vượt quyền và truy cập ngoài phạm vi; báo cáo không lộ dữ liệu chuyên môn không cần thiết.
- [ ] Dựng lại được số dư từ sự kiện gốc, phiên bản, quyết định điều chỉnh và sự kiện đảo tại mốc báo cáo; không sửa/xóa gốc để làm khớp số.
- [ ] Đối chiếu đủ bốn bài tập và sáu câu tự kiểm tra; toàn bộ tình huống chỉ là sổ mô phỏng, không chứa thông tin thanh toán thật hoặc hướng dẫn chẩn đoán/điều trị.

## Tài liệu tham khảo

Các quy tắc số dư, quyền hạn và phê duyệt trong bài là thiết kế nghiệp vụ giả lập. Các nguồn bên dưới giúp phân biệt đối tượng và thông điệp trao đổi, không xác lập chính sách tạm ứng, kế toán hay quyền lợi bảo hiểm cho cơ sở thực tế.

- [HL7 FHIR R4, Account](https://www.hl7.org/fhir/R4/account.html): mô tả điểm liên kết các khoản phí, thanh toán, điều chỉnh và bên chịu trách nhiệm. Tài nguyên này không thay thế cách hệ thống viện phí nội bộ tính số dư. Vì vậy, cần đặc tả sổ nghiệp vụ và quy tắc phân bổ riêng thay vì suy một thuộc tính số dư có sẵn.
- [HL7 FHIR R4, PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html): dùng để thông báo trạng thái thanh toán; không thay thế thông tin xét duyệt quyền lợi hoặc đối soát số đã trả. Trong mô hình của bài, thông báo và bước xác minh nguồn tiền là hai khái niệm cần phân biệt.
- [HL7 FHIR R4, PaymentReconciliation](https://www.hl7.org/fhir/R4/paymentreconciliation.html): mô tả việc liên kết khoản thanh toán với những nghĩa vụ liên quan, gồm cả thanh toán gộp. Sự tách biệt giữa nhận tiền và phân bổ giúp giải thích vì sao tiền BH đã nhận nhưng chưa phân bổ vẫn cần trạng thái riêng.

R4 được chọn làm phiên bản tham khảo cố định cho bài, không được gọi là phiên bản FHIR mới nhất. Không giả định các tên sự kiện nội bộ như `CAN-007-01` hoặc cơ chế giữ số dư ở đây là tài nguyên/thuộc tính do FHIR bắt buộc.
