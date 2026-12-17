# Vai trò của tài khoản, tiền gửi và tín dụng trong ngân hàng

## 1. Bức tranh nghiệp vụ: ba cấu phần tạo nên quan hệ tài chính với khách hàng

Trong ngân hàng, **hồ sơ khách hàng**, **tài khoản**, **sản phẩm tiền gửi** và **hồ sơ tín dụng** liên kết với nhau nhưng đại diện cho những đối tượng nghiệp vụ khác nhau:

- **Hồ sơ khách hàng (CIF)** xác định khách hàng là ai, tư cách cá nhân hay tổ chức, người đại diện, người đồng sở hữu, người được ủy quyền và các thông tin cần thiết để ngân hàng phục vụ, kiểm soát giao dịch.
- **Tài khoản** là nơi ngân hàng theo dõi quyền và nghĩa vụ tài chính phát sinh với khách hàng. Tài khoản có chủ sở hữu, loại tiền, trạng thái, sản phẩm gắn kèm, quy tắc tính phí/lãi và các hạn chế giao dịch.
- **Tiền gửi** là khoản tiền ngân hàng có nghĩa vụ hoàn trả cho khách hàng theo điều kiện của sản phẩm. Tiền gửi không kỳ hạn thường phục vụ thanh toán; tiền gửi có kỳ hạn gắn với thời hạn, lãi suất, ngày đáo hạn và điều kiện rút trước hạn.
- **Tín dụng** là quan hệ ngân hàng cấp vốn hoặc cam kết cấp vốn cho khách hàng. Hồ sơ tín dụng xác định hợp đồng, hạn mức, mục đích, điều kiện giải ngân, lịch trả nợ, lãi, phí, tài sản bảo đảm nếu có và các cấp phê duyệt.

Có thể hình dung quan hệ này như sau:

```mermaid
flowchart TD
    C[Hồ sơ khách hàng CIF] --> A[Tài khoản thanh toán / tiền gửi]
    C --> L[Hồ sơ tín dụng]
    A --> D[Tiền gửi không kỳ hạn]
    A --> T[Tiền gửi có kỳ hạn]
    L --> H[Hạn mức được phê duyệt]
    H --> G[Giải ngân]
    G --> R[Dư nợ và lịch trả nợ]
    D --> J[Bút toán và số dư]
    T --> J
    R --> J
    J --> B[Sổ cái và đối soát]
```

Một khách hàng có thể sở hữu nhiều tài khoản và nhiều sản phẩm. Một hồ sơ tín dụng có thể có một hoặc nhiều lần giải ngân, trong khi mỗi lần giải ngân tạo ra nghĩa vụ nợ cần được theo dõi riêng theo hợp đồng và lịch trả nợ. Vì vậy, không nên đồng nhất hồ sơ khách hàng, tài khoản tiền gửi, hạn mức tín dụng và dư nợ thành một con số duy nhất.

## 2. Hồ sơ khách hàng và tài khoản: xác định ai được giao dịch trên nguồn tiền nào

### 2.1. Hồ sơ khách hàng là gốc liên kết

Hồ sơ CIF tập hợp thông tin định danh và quan hệ của khách hàng với ngân hàng. Các dữ liệu thường có ý nghĩa trực tiếp đối với nghiệp vụ tài khoản gồm:

| Nhóm thông tin | Nội dung nghiệp vụ cần xác định | Tác động đến giao dịch |
|---|---|---|
| Định danh | Mã khách hàng, tên pháp lý, giấy tờ định danh hoặc mã số tổ chức | Xác định đúng chủ thể và tránh mở nhầm hồ sơ |
| Tư cách sở hữu | Cá nhân, tổ chức, đồng sở hữu, người đại diện hợp pháp | Xác định ai có quyền sở hữu hoặc đại diện cho tài khoản |
| Người được ủy quyền | Phạm vi, thời hạn và trạng thái ủy quyền | Xác định người nào được lập hoặc duyệt giao dịch |
| Thông tin liên hệ | Địa chỉ, số điện thoại, email và kênh nhận thông báo | Phục vụ xác nhận, cảnh báo và thông báo biến động |
| Phân loại khách hàng | Phân khúc, loại khách hàng, quan hệ với ngân hàng | Có thể quyết định biểu phí, điều kiện sản phẩm hoặc hạn mức |
| Trạng thái hồ sơ | Đang hoạt động, cần bổ sung, bị hạn chế hoặc chấm dứt quan hệ | Có thể ngăn mở mới hoặc giới hạn giao dịch theo chính sách |

Một hồ sơ CIF có thể liên kết với nhiều tài khoản. Ngược lại, một tài khoản phải chỉ rõ chủ sở hữu hoặc các đồng chủ sở hữu theo hợp đồng. Người được ủy quyền thao tác trên tài khoản không vì thế trở thành chủ sở hữu số dư.

**Ví dụ:** Công ty A có một CIF, một tài khoản thanh toán VND và hai người đại diện được đăng ký với phạm vi ký khác nhau. Nhân viên lập lệnh có thể là người được ủy quyền tạo lệnh; giao dịch chỉ được thực hiện khi đủ điều kiện phê duyệt theo hồ sơ ủy quyền và ma trận thẩm quyền của công ty. Việc nhân viên có quyền lập lệnh không đồng nghĩa họ có quyền tự duyệt mọi khoản chi.

### 2.2. Tài khoản là đơn vị theo dõi số dư và quyền giao dịch

Khi mở tài khoản, ngân hàng cần xác lập tối thiểu:

1. Chủ tài khoản và quan hệ với CIF; nếu có đồng sở hữu thì ghi nhận rõ quy tắc sử dụng.
2. Số tài khoản, loại tài khoản, loại tiền và sản phẩm áp dụng.
3. Ngày mở, trạng thái, chi nhánh hoặc đơn vị quản lý và kênh được phép giao dịch.
4. Cách tính lãi, biểu phí, số dư tối thiểu và các điều kiện duy trì tài khoản.
5. Người đại diện, người được ủy quyền, số lượng chữ ký hoặc cấp phê duyệt cần thiết.
6. Các giới hạn và ràng buộc: hạn mức giao dịch, phong tỏa, cầm cố, tài khoản chuyên dùng hoặc hạn chế theo hồ sơ khách hàng.

Tài khoản thường có các trạng thái nghiệp vụ như **chờ kích hoạt**, **đang hoạt động**, **hạn chế giao dịch**, **phong tỏa**, **tạm ngừng** và **đã đóng**. Tên trạng thái cụ thể tùy sản phẩm, nhưng mỗi trạng thái phải quy định rõ giao dịch nào được phép.

| Trạng thái | Mở giao dịch ghi có | Giao dịch ghi nợ | Quy tắc cần làm rõ |
|---|---|---|---|
| Chờ kích hoạt | Theo chính sách | Thường chưa cho phép | Điều kiện nào làm tài khoản chuyển sang hoạt động? |
| Đang hoạt động | Cho phép nếu hợp lệ | Cho phép nếu đủ số dư và thẩm quyền | Áp dụng hạn mức, phí và kiểm soát thông thường |
| Hạn chế giao dịch | Có thể cho phép | Có thể cấm một phần hoặc toàn bộ | Phạm vi hạn chế phải chỉ rõ theo loại giao dịch |
| Phong tỏa | Tùy lý do và phạm vi | Không được sử dụng phần tiền bị phong tỏa | Số tiền phong tỏa, căn cứ, thời hạn và người có quyền giải tỏa |
| Tạm ngừng | Theo chính sách | Theo chính sách | Phải xác định giao dịch định kỳ, thu phí hoặc điều chỉnh lãi có tiếp tục không |
| Đã đóng | Không nhận giao dịch mới, trừ điều chỉnh được kiểm soát | Không cho phép giao dịch thông thường | Cách xử lý giao dịch đến muộn, số dư còn lại và tra soát |

Không nên chỉ kiểm tra trạng thái tài khoản tại thời điểm người dùng mở màn hình. Điều kiện phải được kiểm tra lại khi ngân hàng tiếp nhận và ghi nhận giao dịch, vì trạng thái, số dư hoặc quyền phê duyệt có thể đã thay đổi.

### 2.3. Phân biệt số dư ghi sổ, số dư khả dụng và tiền bị hạn chế

Các con số hiển thị trên tài khoản có mục đích khác nhau:

- **Số dư ghi sổ (book/ledger balance):** số dư đã được ghi nhận vào sổ phụ tài khoản sau các bút toán đã hạch toán.
- **Số dư khả dụng (available balance):** số tiền khách hàng được phép sử dụng tại thời điểm kiểm tra, sau khi xét tiền phong tỏa, khoản giữ chỗ, giao dịch đã dành tiền và hạn mức thấu chi được cấp (nếu có).
- **Tiền phong tỏa:** phần số dư vẫn thuộc quan hệ tài khoản nhưng không được sử dụng vì một căn cứ nghiệp vụ, hợp đồng hoặc yêu cầu có thẩm quyền.
- **Khoản giữ chỗ/đã dành:** số tiền được giữ để bảo đảm một giao dịch đang xử lý, chẳng hạn một lệnh thanh toán đã được chấp nhận nhưng chưa hoàn tất hạch toán.

Với tài khoản tiền gửi thông thường, cách tính khái quát là:

\[
\text{Số dư khả dụng} = \text{Số dư ghi sổ} - \text{Tiền phong tỏa} - \text{Khoản đã giữ chỗ} + \text{Thấu chi còn khả dụng}
\]

Công thức thực tế phải thống nhất cách xử lý giao dịch chờ ghi nợ, giao dịch chờ ghi có và các khoản giữ chỗ để tránh trừ một khoản hai lần. Khoản ghi có đang chờ xác nhận không mặc nhiên được tính vào số dư khả dụng. Hạn mức thấu chi chỉ được cộng khi tài khoản và khách hàng đã được cấp quyền sử dụng, còn hiệu lực và chưa vượt điều kiện.

**Ví dụ:** Tài khoản có số dư ghi sổ 50 triệu đồng, bị phong tỏa 5 triệu đồng và đang giữ chỗ 8 triệu đồng cho một lệnh thanh toán. Nếu không có thấu chi, số dư khả dụng là 37 triệu đồng. Khi lệnh thanh toán hoàn tất, khoản giữ chỗ 8 triệu đồng được chuyển thành bút toán ghi nợ; ngân hàng phải giải phóng khoản giữ chỗ tương ứng để số dư khả dụng không bị giảm hai lần.

Số dư tài khoản tiền gửi là nghĩa vụ ngân hàng phải trả khách hàng. Dư nợ khoản vay lại là khoản phải thu của ngân hàng từ khách hàng. Hai số dư này có bản chất kế toán và quy tắc biến động khác nhau, dù có thể cùng xuất hiện trên một màn hình quan hệ khách hàng.

## 3. Tiền gửi: ngân hàng nhận tiền và phát sinh nghĩa vụ hoàn trả

### 3.1. Tiền gửi không kỳ hạn và tài khoản thanh toán

Tiền gửi không kỳ hạn cho phép khách hàng nộp, rút và sử dụng tiền theo điều kiện tài khoản. Tài khoản thanh toán thường là nguồn tiền để chuyển khoản, thanh toán hóa đơn, thu phí và nhận tiền.

Các quy tắc sản phẩm cần xác định rõ:

- Số tiền mở tài khoản và số dư tối thiểu phải duy trì.
- Phạm vi kênh giao dịch và hạn mức theo giao dịch/ngày.
- Điều kiện tính lãi, thời điểm chốt số dư và cách xử lý ngày nghỉ.
- Biểu phí, thời điểm thu phí và cách xử lý khi số dư không đủ.
- Các khoản tiền được phong tỏa, cầm cố hoặc giữ chỗ.
- Điều kiện cho phép thấu chi, hạn mức và lãi/phí liên quan nếu có.

Khi khách hàng nộp 10 triệu đồng vào tài khoản, bút toán minh họa trên sổ cái của ngân hàng là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền mặt hoặc tài khoản thanh toán nhận tiền | 10.000.000 | |
| Tiền gửi khách hàng – tài khoản thanh toán | | 10.000.000 |

Sổ phụ khách hàng tăng 10 triệu đồng; nghĩa vụ tiền gửi của ngân hàng tăng tương ứng. Nếu khách hàng rút tiền, bút toán đảo chiều về bản chất: ghi Nợ nghĩa vụ tiền gửi khách hàng và ghi Có tiền mặt hoặc tài sản thanh toán tương ứng.

Với chuyển khoản nội bộ cùng ngân hàng, ví dụ khách hàng X chuyển 3 triệu đồng cho khách hàng Y:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng X | 3.000.000 | |
| Tiền gửi khách hàng Y | | 3.000.000 |

Số dư ghi sổ của X giảm 3 triệu đồng, của Y tăng 3 triệu đồng. Tổng nghĩa vụ tiền gửi của ngân hàng không đổi nếu không tính phí. Nếu thu phí, phí phải được thể hiện bằng bút toán riêng theo chính sách sản phẩm.

### 3.2. Tiền gửi có kỳ hạn

Tiền gửi có kỳ hạn gắn với một hợp đồng hoặc khoản tiền gửi có các điều kiện xác định: số tiền gốc, loại tiền, kỳ hạn, lãi suất, ngày gửi, ngày đáo hạn, phương thức trả lãi và cách xử lý khi tái tục hoặc rút trước hạn.

Khi khách hàng chuyển 100 triệu đồng từ tài khoản thanh toán sang tiền gửi có kỳ hạn, ngân hàng giảm nghĩa vụ tiền gửi không kỳ hạn và tăng nghĩa vụ tiền gửi có kỳ hạn:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng – không kỳ hạn | 100.000.000 | |
| Tiền gửi khách hàng – có kỳ hạn | | 100.000.000 |

Việc chuyển loại tiền gửi không làm tăng tổng tiền gửi của khách hàng tại ngân hàng. Số tiền 100 triệu đồng cũng không còn được coi là tiền tự do sử dụng trong tài khoản thanh toán. Nếu khách hàng tất toán trước hạn, ngân hàng phải áp dụng đúng điều kiện rút trước hạn đã thỏa thuận, bao gồm cách tính lại lãi và các khoản phí nếu có.

Tại ngày đáo hạn, ngân hàng cần xác định:

1. Khoản tiền gửi còn hiệu lực hay đã được tất toán trước đó.
2. Số tiền gốc phải hoàn trả và tiền lãi phải trả theo kỳ hạn thực tế.
3. Khách hàng chọn nhận gốc/lãi vào tài khoản, nhận theo phương thức được hỗ trợ hay tái tục.
4. Nếu tái tục, tái tục gốc hay cả gốc và lãi, kỳ hạn mới và lãi suất áp dụng là gì.
5. Nếu tài khoản nhận tiền bị đóng, phong tỏa hoặc không đủ điều kiện nhận, khoản tiền được chuyển sang trạng thái chờ xử lý nào.

Ví dụ, khi trả lãi 1,5 triệu đồng vào tài khoản thanh toán, ngân hàng ghi nhận chi phí lãi và tăng nghĩa vụ tiền gửi thanh toán (nếu lãi chưa được trích trước). Nếu lãi đã được trích trước vào khoản phải trả, bút toán thanh toán sẽ giảm khoản phải trả đó. Không được vừa ghi nhận chi phí lãi lần nữa vừa thanh toán cùng một nghĩa vụ.

### 3.3. Những ngoại lệ thường gặp của tiền gửi

| Tình huống | Quy tắc nghiệp vụ cần áp dụng | Kết quả cần lưu vết |
|---|---|---|
| Nộp tiền nhưng chứng từ chưa xác nhận | Chưa tăng số dư khả dụng cho tới khi đạt điều kiện ghi có | Mã giao dịch, nguồn tiền, trạng thái chờ và kết quả xác minh |
| Tài khoản bị phong tỏa một phần | Chỉ phần được phép sử dụng mới được tính vào số dư khả dụng | Số tiền, căn cứ, người yêu cầu, thời hạn và lịch sử giải tỏa |
| Rút trước hạn tiền gửi có kỳ hạn | Tính lãi theo điều kiện rút trước hạn của hợp đồng | Gốc, số ngày thực gửi, lãi đã trả/trích trước và phần điều chỉnh |
| Đến hạn nhưng không thể trả vào tài khoản nhận | Giữ khoản phải trả ở trạng thái chờ xử lý theo quy định nội bộ | Lý do thất bại, tài khoản nhận, lần thử và người xử lý |
| Tái tục tự động | Tạo kỳ tiền gửi mới với gốc, lãi, kỳ hạn và lãi suất đúng quy tắc | Liên kết khoản cũ và mới, thời điểm tái tục, điều kiện áp dụng |
| Thu phí khiến số dư xuống dưới mức tối thiểu | Xử lý theo biểu phí và điều kiện tài khoản đã công bố | Mã phí, căn cứ tính, số tiền và kết quả thu |

## 4. Tín dụng: từ hạn mức được duyệt đến dư nợ phải thu

### 4.1. Phân biệt hồ sơ tín dụng, hạn mức, khoản vay và dư nợ

Một quan hệ tín dụng có thể có nhiều lớp dữ liệu:

- **Hồ sơ đề nghị cấp tín dụng:** thông tin khách hàng, nhu cầu vốn, mục đích sử dụng vốn, hồ sơ chứng minh và kết quả thẩm định.
- **Quyết định phê duyệt:** số tiền hoặc hạn mức được phép cấp, thời hạn, lãi suất hoặc nguyên tắc xác định lãi, điều kiện giải ngân, tài sản bảo đảm và cấp có thẩm quyền.
- **Hạn mức tín dụng:** mức cấp tối đa còn hiệu lực theo quyết định. Hạn mức có thể được cấp theo khách hàng, hợp đồng, sản phẩm hoặc nhóm nghĩa vụ; phải xác định rõ phạm vi cộng gộp.
- **Khoản vay/lần giải ngân:** nghĩa vụ nợ hình thành khi ngân hàng thực tế giải ngân. Khoản vay có số tiền gốc, ngày giải ngân, lịch trả nợ, lãi, phí và trạng thái riêng.
- **Dư nợ:** số tiền khách hàng còn phải trả, thường cần tách gốc, lãi đã phát sinh, phí và các khoản quá hạn.

Hạn mức được phê duyệt không đồng nghĩa toàn bộ số tiền đã trở thành dư nợ. Khi chưa giải ngân, khách hàng có thể còn hạn mức khả dụng nhưng chưa phát sinh dư nợ gốc. Khi giải ngân, hạn mức khả dụng giảm theo cách tính đã được phê duyệt và dư nợ tăng tương ứng.

Ví dụ, khách hàng được cấp hạn mức 500 triệu đồng, đã giải ngân 200 triệu đồng và có 50 triệu đồng đang được giữ chỗ cho một lần giải ngân đã duyệt nhưng chưa hoàn tất. Nếu chính sách tính cả khoản giữ chỗ vào hạn mức sử dụng, hạn mức còn khả dụng là 250 triệu đồng. Nếu giao dịch giữ chỗ bị hủy hợp lệ, phần 50 triệu đồng được giải phóng. Cách tính này phải được quy định thống nhất trong hợp đồng và sản phẩm.

### 4.2. Quy tắc phê duyệt và giải ngân

Trước khi giải ngân, ngân hàng cần kiểm tra đồng thời các điều kiện có hiệu lực tại thời điểm xử lý:

1. Khách hàng và hợp đồng tín dụng đúng đối tượng, còn hiệu lực.
2. Quyết định phê duyệt đã hoàn tất đủ cấp duyệt; người duyệt có thẩm quyền với số tiền, loại sản phẩm và ngoại lệ tương ứng.
3. Hạn mức còn khả dụng sau khi tính các khoản đã giải ngân và khoản đã dành.
4. Điều kiện giải ngân đã hoàn thành: chứng từ, mục đích, điều kiện tài sản bảo đảm hoặc điều kiện khác theo hợp đồng.
5. Tài khoản nhận tiền hợp lệ, đúng chủ thể hoặc đúng bên thụ hưởng được phép.
6. Không có lệnh tạm dừng, phong tỏa hoặc thay đổi quyết định làm mất hiệu lực giải ngân.

Ma trận phê duyệt phải chỉ rõ người lập, người kiểm soát, người phê duyệt và trường hợp cần nhiều chữ ký. Ví dụ, nhân viên quan hệ khách hàng có thể lập đề nghị; bộ phận kiểm soát kiểm tra chứng từ; cấp quản lý hoặc hội đồng có thẩm quyền phê duyệt theo ngưỡng. Người lập không được tự nâng hạn mức hoặc tự xác nhận điều kiện do chính mình nhập nếu quy định yêu cầu kiểm soát độc lập.

Khi giải ngân 200 triệu đồng vào tài khoản thanh toán của khách hàng, bút toán minh họa là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – dư nợ gốc | 200.000.000 | |
| Tiền gửi khách hàng – tài khoản thanh toán | | 200.000.000 |

Ngân hàng tăng tài sản cho vay và đồng thời tăng nghĩa vụ tiền gửi nếu tiền được ghi có vào tài khoản tại ngân hàng. Dư nợ gốc tăng 200 triệu đồng; hạn mức khả dụng giảm theo quy tắc sử dụng hạn mức. Nếu giải ngân ra ngân hàng khác, tài khoản Có sẽ là tài khoản thanh toán/đối ứng phù hợp với phương thức chi trả.

### 4.3. Thu nợ, lãi và phí

Khi thu một khoản trả nợ, ngân hàng phải phân bổ đúng thứ tự và số tiền theo hợp đồng hoặc quy tắc sản phẩm. Không được ghi toàn bộ số tiền khách hàng nộp vào giảm gốc nếu một phần phải dùng để thanh toán lãi, phí hoặc khoản quá hạn.

Ví dụ khách hàng trả 10 triệu đồng, gồm 8 triệu đồng gốc, 1,5 triệu đồng lãi và 0,5 triệu đồng phí. Bút toán minh họa khi các khoản lãi/phí đã được ghi nhận phải thu trước đó:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng – tài khoản thanh toán | 10.000.000 | |
| Cho vay khách hàng – dư nợ gốc | | 8.000.000 |
| Lãi phải thu | | 1.500.000 |
| Phí phải thu | | 500.000 |

Sau giao dịch, dư nợ gốc giảm 8 triệu đồng; lãi và phí phải thu giảm theo số đã thanh toán. Nếu lãi hoặc phí được ghi nhận ngay tại thời điểm thu, tài khoản Có tương ứng sẽ là thu nhập theo chính sách kế toán áp dụng. Quy tắc hạch toán phải nhất quán với thời điểm ghi nhận doanh thu và trích trước.

Các trường hợp cần xử lý riêng gồm trả nợ một phần, trả trước hạn, trả thừa, trả thiếu, quá hạn, miễn/giảm lãi phí được phê duyệt, điều chỉnh lịch trả nợ và thu nợ từ tài khoản khác. Mỗi điều chỉnh làm thay đổi nghĩa vụ khách hàng phải có căn cứ, thẩm quyền và lịch sử trước/sau.

### 4.4. Hạn mức không phải số dư tiền gửi

Hạn mức tín dụng còn khả dụng cho biết ngân hàng còn có thể cấp thêm bao nhiêu vốn theo quyết định hiện hành. Đây không phải số tiền khách hàng đang sở hữu trong tài khoản tiền gửi và không được cộng tự động vào số dư khả dụng của tài khoản thanh toán.

Với một hạn mức quay vòng, khoản gốc đã trả có thể khôi phục hạn mức sử dụng nếu hợp đồng cho phép. Với hạn mức không quay vòng, khoản gốc đã trả không mặc nhiên làm tăng lại số tiền được phép giải ngân. Hệ thống và báo cáo phải thể hiện đúng loại hạn mức để tránh cam kết vượt quyền phê duyệt.

## 5. Bút toán và biến động số dư: nối giao dịch khách hàng với sổ kế toán

### 5.1. Tài khoản khách hàng và tài khoản kế toán tổng hợp

Ngân hàng thường theo dõi chi tiết từng khách hàng trên sổ phụ và tổng hợp giá trị lên sổ cái. Sổ phụ trả lời câu hỏi giao dịch nào làm số dư của khách hàng thay đổi; sổ cái phản ánh tài sản, nợ phải trả, thu nhập, chi phí và tài khoản trung gian của ngân hàng.

Đối với tiền gửi, số dư có trên sổ phụ khách hàng thường phản ánh nghĩa vụ phải trả của ngân hàng. Đối với khoản vay, dư nợ gốc phản ánh khoản phải thu của ngân hàng. Vì vậy, hướng Nợ/Có trên sổ cái không thể suy ra đơn giản từ việc số dư trên màn hình khách hàng tăng hay giảm.

Mỗi giao dịch đã hạch toán cần liên kết được với:

- Mã giao dịch nghiệp vụ duy nhất và tham chiếu lệnh từ kênh tiếp nhận.
- Khách hàng, tài khoản nguồn/đích, hợp đồng hoặc khoản vay liên quan.
- Ngày giao dịch, ngày giá trị, loại tiền, số tiền và tỷ giá nếu có.
- Các dòng bút toán Nợ/Có, tài khoản kế toán và đơn vị tiền tệ.
- Phí, thuế, lãi, khoản giữ chỗ và cách phân bổ nếu có.
- Người lập, người duyệt, kênh, thời điểm và trạng thái xử lý.
- Thông tin đảo/reversal, hoàn trả, điều chỉnh hoặc giao dịch gốc được tham chiếu.

Tổng Nợ phải bằng tổng Có trong phạm vi cân đối của bút toán theo loại tiền và quy tắc hạch toán. Một giao dịch có nhiều dòng bút toán vẫn phải truy ngược được về cùng giao dịch nghiệp vụ và tài khoản khách hàng bị tác động.

### 5.2. Bảng tổng hợp tác động thường gặp

| Nghiệp vụ | Biến động sổ phụ khách hàng | Tác động kế toán khái quát |
|---|---|---|
| Nộp tiền vào tài khoản | Tiền gửi tăng | Nợ tiền mặt/tài sản nhận tiền; Có tiền gửi khách hàng |
| Rút tiền mặt | Tiền gửi giảm | Nợ tiền gửi khách hàng; Có tiền mặt |
| Chuyển khoản nội bộ | Tài khoản nguồn giảm, tài khoản đích tăng | Nợ tiền gửi nguồn; Có tiền gửi đích |
| Mở tiền gửi có kỳ hạn từ tài khoản thanh toán | Tài khoản thanh toán giảm; tiền gửi kỳ hạn tăng | Nợ nghĩa vụ tiền gửi không kỳ hạn; Có nghĩa vụ tiền gửi có kỳ hạn |
| Trả lãi tiền gửi | Tài khoản nhận lãi tăng hoặc khoản phải trả giảm | Nợ chi phí lãi/khoản lãi phải trả; Có tiền gửi hoặc tiền thanh toán |
| Giải ngân vào tài khoản tại ngân hàng | Tiền gửi khách hàng tăng; dư nợ gốc tăng | Nợ cho vay khách hàng; Có tiền gửi khách hàng |
| Thu nợ gốc | Tiền gửi khách hàng giảm; dư nợ gốc giảm | Nợ tiền gửi khách hàng; Có cho vay khách hàng |
| Thu lãi/phí khoản vay | Tiền gửi khách hàng giảm; lãi/phí phải thu giảm hoặc thu nhập tăng | Nợ tiền gửi; Có khoản phải thu hoặc thu nhập tương ứng |

Bảng trên mô tả hướng tác động phổ biến. Tài khoản đối ứng chính xác phụ thuộc phương thức nhận/chi tiền, thời điểm ghi nhận lãi phí, loại tiền, tài khoản trung gian và chính sách kế toán của ngân hàng.

### 5.3. Đảo giao dịch và điều chỉnh

Khi giao dịch đã hạch toán sai hoặc cần hoàn trả, ngân hàng phải giữ được dấu vết của giao dịch gốc. Bút toán đảo phải tham chiếu giao dịch gốc, có lý do, người có thẩm quyền và thời điểm. Nếu cần ghi nhận một khoản bù trừ hoặc hoàn trả khác, tạo giao dịch điều chỉnh riêng theo quy trình.

Không xóa lịch sử hoặc sửa trực tiếp số dư để che đi giao dịch sai. Sau đảo, số dư có thể trở về mức trước giao dịch nhưng lịch sử vẫn phải thể hiện cả giao dịch ban đầu và bút toán đảo. Nếu chỉ hoàn trả một phần, số tiền đảo phải đúng phần được xác nhận và phần còn lại tiếp tục có hiệu lực.

## 6. Phân biệt gửi lại một lệnh và hai lệnh hợp lệ cùng trừ tiền

Đây là quy tắc quan trọng khi khách hàng thao tác trên ứng dụng, kết nối bị gián đoạn hoặc kênh gửi lại yêu cầu do chưa nhận được phản hồi.

### 6.1. Một lệnh bị gửi lại

Khách hàng gửi lệnh chuyển 5 triệu đồng với mã yêu cầu `REQ-1001`. Ngân hàng đã nhận và ghi nợ tài khoản, nhưng phản hồi bị mất trên đường truyền. Ứng dụng gửi lại cùng yêu cầu `REQ-1001` vì chưa biết kết quả.

Đây vẫn là **một giao dịch nghiệp vụ**. Ngân hàng phải nhận diện lần gửi lại bằng mã yêu cầu/idempotency key trong phạm vi kênh hoặc khách hàng đã quy định, tra cứu trạng thái của giao dịch gốc và trả lại kết quả tương ứng. Không tạo thêm bút toán ghi nợ. Nếu cùng một khóa được gửi lại với nội dung số tiền, tài khoản nguồn hoặc người thụ hưởng khác với yêu cầu ban đầu, ngân hàng phải từ chối do xung đột dữ liệu và yêu cầu tạo lệnh mới có định danh mới.

### 6.2. Hai lệnh hợp lệ có định danh khác nhau

Khách hàng thực sự muốn thanh toán hai hóa đơn giống nhau, mỗi hóa đơn 5 triệu đồng. Hai lệnh có mã yêu cầu riêng `REQ-2001` và `REQ-2002`, đều được xác nhận bởi khách hàng và đáp ứng điều kiện sản phẩm.

Đây là **hai giao dịch nghiệp vụ độc lập**, dù tài khoản nguồn, người thụ hưởng và số tiền có thể giống nhau. Ngân hàng phải xử lý từng lệnh theo thẩm quyền và số dư. Nếu tài khoản có đủ số dư khả dụng cho cả hai, cả hai có thể được ghi nợ. Nếu chỉ đủ cho một lệnh, giao dịch được chấp nhận trước theo quy tắc xử lý phải giữ được tiền; lệnh còn lại bị từ chối hoặc chờ theo chính sách. Không được tự động gộp hai lệnh chỉ vì thông tin giống nhau.

| Dấu hiệu | Gửi lại cùng một lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu nghiệp vụ | Cùng một mã/khóa yêu cầu | Hai mã/khóa khác nhau |
| Ý định khách hàng | Một lần chuyển tiền, gửi lại do chưa rõ kết quả | Hai lần chuyển tiền được chủ động xác nhận |
| Số bút toán ghi nợ | Một lần cho giao dịch gốc | Mỗi lệnh một lần nếu đều được chấp nhận |
| Cách xử lý | Tra cứu và trả trạng thái giao dịch gốc | Kiểm tra số dư, hạn mức và phê duyệt riêng cho từng lệnh |
| Khi khóa cũ đi kèm nội dung khác | Từ chối xung đột, không tái sử dụng khóa | Lập lệnh mới với khóa mới |

Không nên chống trùng bằng cách chỉ so sánh tài khoản, số tiền, người thụ hưởng và khoảng thời gian gần nhau. Cách này có thể chặn nhầm hai khoản thanh toán hợp lệ. Định danh yêu cầu phải phản ánh ý định của khách hàng và được duy trì nhất quán qua các lần gửi lại.

## 7. Xử lý tải cao: giữ đúng số dư, hạn mức và trạng thái giao dịch

Khi nhiều giao dịch đồng thời tác động đến cùng một tài khoản hoặc hạn mức, việc mỗi lệnh đều nhìn thấy cùng một số dư cũ có thể dẫn đến chi vượt số dư hoặc vượt hạn mức.

**Ví dụ:** tài khoản có 10 triệu đồng khả dụng. Hai lệnh độc lập, mỗi lệnh 7 triệu đồng, đến gần như đồng thời. Nếu cả hai cùng kiểm tra số dư trước khi bất kỳ lệnh nào giữ tiền hoặc ghi nợ, cả hai có thể cùng thấy đủ 10 triệu đồng. Kết quả đúng phải là chỉ một lệnh được giữ/ghi nợ; lệnh còn lại phải được đánh giá lại trên số dư khả dụng sau giao dịch thứ nhất và bị từ chối nếu không đủ tiền (trừ khi tài khoản có thấu chi hợp lệ).

Các yêu cầu nghiệp vụ cần đạt:

- Việc kiểm tra số dư khả dụng và dành tiền/ghi nợ phải tạo thành một quyết định nhất quán đối với cùng tài khoản. Không được có khoảng hở để hai lệnh cùng sử dụng một phần số dư.
- Việc kiểm tra hạn mức và ghi nhận giải ngân phải nhất quán trên phạm vi hạn mức được cấp, kể cả khi nhiều tài khoản hoặc nhiều khoản vay cùng sử dụng hạn mức đó.
- Mỗi giao dịch được chấp nhận chỉ tạo một lần tác động tài chính; gửi lại cùng yêu cầu không tạo bút toán mới.
- Các giao dịch độc lập vẫn được xử lý độc lập. Không bỏ sót lệnh hợp lệ chỉ vì lệnh khác có cùng số tiền hoặc người thụ hưởng.
- Số dư khả dụng hiển thị phải có thời điểm cập nhật rõ ràng. Sau khi ngân hàng xác nhận đã giữ tiền hoặc ghi nợ, các kênh truy vấn phải phản ánh trạng thái tương ứng theo SLA đã công bố.
- Khi tải tăng, ngân hàng phải công bố mục tiêu độ trễ theo kênh và loại giao dịch. Có thể dùng mục tiêu tham chiếu như phản hồi tiếp nhận/ghi nhận giao dịch nội bộ ở mức p95 không quá 2 giây, nhưng đây là ngưỡng ví dụ để thiết kế SLA, không phải chuẩn áp dụng cho mọi ngân hàng. Giao dịch liên ngân hàng cần tách thời gian ngân hàng tiếp nhận, thời gian chờ mạng thanh toán và thời gian nhận kết quả từ đối tác.

Không được đánh đổi tính đúng của số dư để đạt thời gian phản hồi. Nếu ngân hàng chưa thể xác nhận giao dịch đã hoàn tất, phản hồi phải thể hiện rõ trạng thái đang xử lý/chưa rõ kết quả; không được trả thành công giả hoặc cho phép khách hàng hiểu rằng tiền chắc chắn đã đến người thụ hưởng.

### 7.1. Giao dịch chưa rõ kết quả

Một lệnh chuyển tiền có thể đã được gửi sang mạng thanh toán nhưng ngân hàng chưa nhận được phản hồi cuối cùng do hết thời gian chờ hoặc gián đoạn kết nối. Khi đó, trạng thái phù hợp là **chưa rõ kết quả/đang tra soát** theo mô hình trạng thái của ngân hàng.

Quy tắc xử lý:

1. Giữ nguyên mã tham chiếu của lệnh ban đầu và trạng thái chưa rõ kết quả.
2. Nếu tiền đã được giữ hoặc ghi nợ, không giải phóng hoặc ghi nợ lần nữa chỉ dựa trên việc hết thời gian chờ.
3. Khi khách hàng hoặc kênh gửi lại, tra cứu lệnh cũ bằng mã yêu cầu; không tạo lệnh mới nếu đó là lần gửi lại cùng yêu cầu.
4. Tra cứu kết quả từ mạng thanh toán/đối tác bằng mã tham chiếu giao dịch, thời điểm, số tiền và thông tin đối chiếu được thống nhất.
5. Nếu xác nhận thành công, hoàn tất trạng thái và giữ nguyên một lần hạch toán.
6. Nếu xác nhận thất bại hoặc bị trả lại, thực hiện giải phóng tiền giữ chỗ hoặc bút toán hoàn trả theo đúng trạng thái tài chính thực tế.
7. Nếu chưa thể xác định, đưa vào danh sách giao dịch chờ đối soát, gán đơn vị/người xử lý, thời hạn xử lý và lưu toàn bộ bằng chứng tra soát.

Không được tự động đảo giao dịch chỉ vì chưa nhận phản hồi. Đảo quá sớm có thể khiến ngân hàng vừa hoàn tiền cho khách hàng vừa nhận được xác nhận chuyển tiền thành công từ đối tác. Ngược lại, giữ tiền vô thời hạn cũng không chấp nhận được; phải có thời hạn cảnh báo, quy trình tra soát và cấp xử lý ngoại lệ.

### 7.2. Đối soát số dư và giao dịch

Đối soát cần so sánh tối thiểu ba lớp thông tin:

- **Sổ phụ khách hàng:** giao dịch và số dư theo từng tài khoản.
- **Sổ cái/tài khoản trung gian:** tổng bút toán Nợ/Có, tài khoản chờ thanh toán, phải thu/phải trả và các khoản treo.
- **Nguồn đối tác hoặc mạng thanh toán:** thông điệp tiếp nhận, kết quả xử lý, quyết toán, hoàn trả và mã tham chiếu.

Các chênh lệch thường gặp gồm giao dịch có ở sổ phụ nhưng thiếu ở sổ cái, có bút toán sổ cái nhưng không có giao dịch tương ứng, giao dịch bị ghi nhận hai lần, sai số tiền/loại tiền, đối tác báo thành công nhưng ngân hàng chưa hoàn tất ghi có, hoặc giao dịch bị treo do không nhận được kết quả cuối cùng.

Mỗi khoản lệch phải được phân loại, có chủ sở hữu xử lý, thời điểm phát hiện, số tiền, tuổi khoản treo, mã giao dịch liên quan và kết luận. Bút toán điều chỉnh phải có căn cứ và thẩm quyền; không dùng một bút toán tổng để xóa chênh lệch mà không giữ liên kết tới từng giao dịch.

## 8. Ví dụ xuyên suốt: từ mở tài khoản đến khoản vay

Khách hàng cá nhân B mở tài khoản thanh toán VND, gửi 30 triệu đồng, chuyển 10 triệu đồng sang tiền gửi có kỳ hạn và được phê duyệt khoản vay 100 triệu đồng. Các bước nghiệp vụ có thể được đối chiếu như sau:

| Bước | Hồ sơ/trạng thái cần có | Biến động tài chính | Kiểm soát trọng yếu |
|---|---|---|---|
| Mở tài khoản | CIF hợp lệ; chủ tài khoản; sản phẩm; điều kiện mở; tài khoản ở trạng thái hoạt động | Chưa phát sinh số dư nếu chưa nộp tiền | Đúng chủ thể, loại tiền, quyền giao dịch và trạng thái |
| Nộp 30 triệu đồng | Chứng từ nộp tiền được xác nhận | Tiền gửi thanh toán tăng 30 triệu đồng | Chỉ ghi có khi nguồn tiền và giao dịch đủ điều kiện |
| Mở tiền gửi kỳ hạn 10 triệu đồng | Điều khoản kỳ hạn, lãi suất, đáo hạn và phương thức trả lãi | Thanh toán giảm 10 triệu; tiền gửi kỳ hạn tăng 10 triệu | Không làm tổng tiền gửi tăng giả; ghi nhận đúng ngày giá trị |
| Phê duyệt khoản vay 100 triệu đồng | Hồ sơ thẩm định, quyết định, cấp duyệt và điều kiện giải ngân | Chưa tăng dư nợ nếu chưa giải ngân | Hạn mức và hiệu lực phê duyệt được kiểm tra |
| Giải ngân 100 triệu đồng | Điều kiện giải ngân hoàn tất; tài khoản nhận hợp lệ | Dư nợ gốc tăng 100 triệu; tiền gửi thanh toán tăng 100 triệu nếu giải ngân vào tài khoản tại ngân hàng | Ghi nhận một lần, giảm hạn mức khả dụng đúng quy tắc |
| Khách hàng chuyển tiền từ tài khoản | Lệnh hợp lệ, người lập/duyệt đúng thẩm quyền | Tiền gửi giảm theo số tiền chuyển và phí | Kiểm tra số dư khả dụng, hạn mức giao dịch và chống ghi nợ trùng |
| Trả nợ | Kỳ trả nợ, số gốc/lãi/phí đến hạn | Tiền gửi giảm; dư nợ gốc và khoản phải thu giảm theo phân bổ | Phân bổ đúng hợp đồng, xử lý thiếu/thừa và lưu chứng từ |

Ví dụ này cho thấy cùng một khách hàng có thể đồng thời có số dư tiền gửi, khoản tiền gửi có kỳ hạn và dư nợ vay. Các khoản đó có quan hệ qua CIF nhưng có bản chất, điều kiện sử dụng và hướng hạch toán riêng.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau có thể dùng để xác nhận một quy trình tài khoản, tiền gửi hoặc tín dụng đáp ứng yêu cầu nghiệp vụ. Số tiền, ngưỡng, thời gian và tên trạng thái cụ thể phải được cấu hình theo sản phẩm đã phê duyệt.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| ACC-01 | Mở tài khoản cho CIF hợp lệ với đủ thông tin và thẩm quyền | Tạo đúng một tài khoản, gắn đúng chủ sở hữu/sản phẩm/loại tiền; trạng thái và điều kiện giao dịch đúng quy định |
| ACC-02 | Mở tài khoản khi hồ sơ thiếu điều kiện bắt buộc hoặc CIF bị hạn chế | Từ chối hoặc chuyển chờ bổ sung; không tạo tài khoản hoạt động ngoài chính sách; lưu lý do |
| ACC-03 | Người được ủy quyền lập giao dịch nhưng vượt phạm vi ủy quyền | Giao dịch không được phê duyệt; ghi rõ quyền hoặc điều kiện bị vi phạm |
| BAL-01 | Số dư ghi sổ 50 triệu, phong tỏa 5 triệu, giữ chỗ 8 triệu, không có thấu chi | Số dư khả dụng là 37 triệu; số liệu và thời điểm cập nhật nhất quán giữa các kênh |
| BAL-02 | Một khoản giữ chỗ 8 triệu chuyển thành bút toán ghi nợ | Số dư ghi sổ giảm 8 triệu và khoản giữ chỗ được giải phóng; số dư khả dụng không bị trừ lặp |
| DEP-01 | Nộp 10 triệu đồng và giao dịch được xác nhận | Sổ phụ tăng 10 triệu; bút toán Nợ/Có cân bằng và liên kết được với mã giao dịch |
| DEP-02 | Rút tiền vượt số dư khả dụng | Từ chối nếu không có thấu chi hợp lệ; không phát sinh bút toán ghi nợ |
| DEP-03 | Tất toán tiền gửi có kỳ hạn trước ngày đáo hạn | Gốc và lãi được tính theo đúng điều khoản rút trước hạn; lưu phần lãi điều chỉnh và căn cứ |
| DEP-04 | Đến hạn nhưng tài khoản nhận tiền bị phong tỏa hoặc đóng | Không ghi có sai đối tượng; khoản tiền được đưa vào trạng thái chờ xử lý và có dấu vết |
| CRD-01 | Hồ sơ vay được duyệt nhưng chưa giải ngân | Thể hiện hạn mức theo quyết định; chưa ghi tăng dư nợ gốc |
| CRD-02 | Giải ngân trong hạn mức và đủ điều kiện | Dư nợ tăng đúng số tiền; hạn mức khả dụng giảm đúng cách tính; bút toán cân bằng |
| CRD-03 | Hai lần giải ngân đồng thời cùng sử dụng một hạn mức nhưng tổng vượt hạn mức | Chỉ các lần giải ngân còn nằm trong hạn mức mới được chấp nhận; không vượt tổng quyền đã duyệt |
| CRD-04 | Thu nợ gồm gốc, lãi và phí | Phân bổ đúng từng cấu phần; dư nợ gốc và khoản phải thu giảm đúng số tiền |
| PAY-01 | Cùng mã yêu cầu được gửi lại sau khi lần đầu đã ghi nợ | Trả lại trạng thái/kết quả giao dịch gốc; chỉ có một lần ghi nợ và một bộ bút toán tài chính |
| PAY-02 | Hai mã yêu cầu khác nhau, cùng tài khoản nguồn, người thụ hưởng và số tiền | Xử lý độc lập; cả hai được ghi nhận nếu đều hợp lệ và đủ số dư, không tự gộp hoặc chặn trùng |
| PAY-03 | Hai lệnh độc lập đồng thời cùng sử dụng số dư chỉ đủ cho một lệnh | Tối đa một lệnh được ghi nợ; lệnh còn lại bị từ chối/chờ theo quy tắc, không âm số dư ngoài thấu chi |
| PAY-04 | Hết thời gian chờ sau khi gửi lệnh sang đối tác, chưa rõ kết quả | Giữ mã tham chiếu và trạng thái chưa rõ; không tự gửi thành lệnh mới, không tự đảo khi chưa xác minh |
| REC-01 | Đối tác xác nhận giao dịch thành công sau giai đoạn chưa rõ kết quả | Hoàn tất đúng giao dịch gốc; không ghi nợ lần hai; trạng thái sổ phụ, sổ cái và đối tác khớp |
| REC-02 | Đối tác xác nhận thất bại hoặc hoàn trả | Giải phóng tiền giữ chỗ hoặc ghi nhận hoàn trả đúng số tiền; lưu tham chiếu và bút toán liên quan |
| PERF-01 | Tải đồng thời tăng theo mức tải đã thống nhất | Độ trễ p95/p99 theo SLA từng kênh; không có ghi nợ trùng, vượt số dư/hạn mức hoặc mất giao dịch |

Khi nghiệm thu, cần kiểm tra cả kết quả trên màn hình khách hàng, sổ phụ, bút toán sổ cái, hạn mức còn lại và báo cáo đối soát. Một giao dịch chỉ được xem là hoàn tất nghiệp vụ khi trạng thái, số dư và dấu vết kế toán thống nhất với nhau theo quy tắc của sản phẩm.

## 10. Những điểm cần nhớ

- CIF trả lời **khách hàng là ai**; tài khoản trả lời **tiền được theo dõi ở đâu và ai có quyền sử dụng**; hợp đồng tiền gửi xác định **ngân hàng phải hoàn trả tiền theo điều kiện nào**; hồ sơ tín dụng xác định **ngân hàng được cấp vốn bao nhiêu và khách hàng phải trả nợ ra sao**.
- Số dư ghi sổ, số dư khả dụng, tiền phong tỏa, khoản giữ chỗ, hạn mức còn lại và dư nợ là các chỉ tiêu khác nhau. Không cộng trừ thay thế cho nhau.
- Mọi biến động số dư phải truy được về giao dịch và bút toán. Bút toán phải cân bằng, có tham chiếu và giữ được lịch sử điều chỉnh/đảo.
- Một lệnh gửi lại phải được nhận diện bằng định danh của chính yêu cầu đó. Hai lệnh có định danh riêng và được khách hàng xác nhận là hai giao dịch độc lập, kể cả khi thông tin thanh toán giống nhau.
- Khi tải cao hoặc kết quả chưa rõ, ngân hàng phải bảo toàn tính đúng của số dư và hạn mức, thể hiện trạng thái trung thực, tra cứu theo mã tham chiếu và đối soát trước khi kết luận hoặc hoàn trả tiền.
