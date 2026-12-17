# Phí, tổng tiền và kết quả được tổng hợp trên lô

Trong nghiệp vụ chuyển tiền theo lô, khách hàng gửi một tập hợp nhiều lệnh thanh toán trong cùng một hồ sơ hoặc tệp. Ngân hàng tiếp nhận và xử lý từng món theo quy tắc riêng, nhưng đồng thời phải tổng hợp số lượng, tổng tiền gốc, phí, số món thành công, số món thất bại và số tiền còn chờ. Kết quả tổng hợp giúp doanh nghiệp kiểm tra toàn bộ lô, nhưng không thay thế trạng thái và chứng từ của từng lệnh.

Điểm cốt lõi là phân biệt **phí của lô** với **phí của từng món**, **tổng tiền khách hàng yêu cầu** với **tổng tiền ngân hàng thực ghi nợ**, và **trạng thái của lô** với **trạng thái từng giao dịch**. Một lô có thể hoàn tất một phần: một số món được chuyển thành công, một số món bị từ chối, một số món còn chờ xác minh. Khi đó tổng hợp phải cộng đúng theo từng nhóm trạng thái, tránh báo cả lô thành công trong khi vẫn còn món thất bại hoặc chưa rõ kết quả.

## 1. Cấu trúc nghiệp vụ của một lô chuyển tiền

Một lô chuyển tiền thường có hai cấp dữ liệu:

| Cấp | Thông tin chính | Vai trò |
|---|---|---|
| **Lô (batch)** | Mã lô, khách hàng/tổ chức gửi, tài khoản nguồn, ngày tạo, loại dịch vụ, đồng tiền, tổng số món, tổng tiền, phí dự kiến, người lập, người duyệt, trạng thái chung. | Gom các lệnh có cùng hồ sơ xử lý, cho phép kiểm soát và báo cáo tổng hợp. |
| **Món (item/transaction)** | Mã món duy nhất, người thụ hưởng, ngân hàng/tài khoản nhận, số tiền, đồng tiền, nội dung, phí, trạng thái, mã tham chiếu thanh toán, bút toán. | Là đơn vị được kiểm tra, chấp nhận, ghi nợ, gửi thanh toán, ghi có hoặc hoàn trả. |

Một lô không phải là một giao dịch thanh toán duy nhất. Mỗi món vẫn có mã tham chiếu riêng và có thể có kết quả khác nhau. Lô chỉ cung cấp một lớp tổng hợp và điều phối.

Hồ sơ lô cần lưu:

- Mã lô và phiên bản tệp/lệnh.
- Tài khoản nguồn và chủ thể có quyền lập/duyệt lô.
- Ngày tạo, ngày dự kiến thực hiện và lịch xử lý.
- Đồng tiền của lô; nếu có nhiều đồng tiền thì phải tổng hợp riêng theo từng đồng tiền.
- Số lượng món dự kiến, số lượng món hợp lệ sau kiểm tra và số lượng món bị loại.
- Tổng tiền gốc, tổng phí dự kiến, tổng số tiền cần bảo đảm.
- Chính sách phí và phiên bản biểu phí áp dụng.
- Quy tắc phê duyệt, hạn mức lô và hạn mức từng món.
- Trạng thái lô và bảng trạng thái từng món.
- Tổng số tiền đã giữ, đã ghi nợ, đã gửi, đã quyết toán, đã hoàn trả và còn chờ.

## 2. Tình huống thực hành: lô chi lương ba món

Doanh nghiệp Minh Phát gửi một lô chi lương từ tài khoản thanh toán doanh nghiệp tại Ngân hàng A. Lô có ba món VND, cùng ngày thực hiện. Phí trong ví dụ được thu theo từng món thành công, không thu phí cho món bị từ chối. Không có phí cố định cho việc tải tệp.

| Dữ kiện | Giá trị giả định |
|---|---|
| Khách hàng tổ chức | Công ty Minh Phát |
| Tài khoản nguồn | CORP-001, VND |
| Số dư sổ cái/khả dụng trước lô | 50.000.000 VND |
| Mã lô | BATCH-20261215-007 |
| Ngày tạo lô | 15/12/2026 |
| Tổng số món gửi lên | 3 |
| Hạn mức lô | 10.000.000 VND tiền gốc |
| Hạn mức đã sử dụng trong ngày | 1.000.000 VND |
| Phí chuyển khoản | 2.000 VND/món thành công |
| Phí tải lô | 0 VND |
| Phương thức thu phí | Thu riêng từ tài khoản nguồn |

Chi tiết các món:

| Mã món | Người thụ hưởng | Ngân hàng nhận | Số tiền gốc | Kết quả kiểm tra ban đầu |
|---|---|---|---:|---|
| ITEM-001 | Lê Hoa | Ngân hàng B | 2.000.000 VND | Hợp lệ |
| ITEM-002 | Phạm Nam | Ngân hàng C | 3.500.000 VND | Hợp lệ |
| ITEM-003 | Đỗ Mai | Ngân hàng B | 1.500.000 VND | Tài khoản nhận đã đóng |
| **Tổng** |  |  | **7.000.000 VND** | **2 hợp lệ, 1 lỗi** |

Tổng phí dự kiến nếu cả ba món thành công là 6.000 VND. Tuy nhiên, chính sách giả định chỉ thu 2.000 VND cho mỗi món được thực hiện thành công. Vì món ITEM-003 bị từ chối trước khi gửi thanh toán, phí cuối cùng chỉ là 4.000 VND.

Mục tiêu của ca thực hành là xử lý hai món hợp lệ, từ chối một món, ghi nợ đúng tổng tiền thành công và phí thực thu, giải phóng tiền giữ của món lỗi, sau đó tổng hợp kết quả lô thành công một phần.

## 3. Mô hình phí áp dụng cho lô

Phí chuyển tiền theo lô có thể được xác định theo nhiều mô hình. Điều khoản sản phẩm và biểu phí phải chỉ rõ cách tính, thời điểm phát sinh và trường hợp được miễn/hoàn.

| Mô hình phí | Cách tính | Điểm cần làm rõ |
|---|---|---|
| Phí theo lô | Một mức phí cho mỗi tệp/lô được tiếp nhận hoặc xử lý. | Thu khi tải lô, khi duyệt, khi gửi đi hay chỉ khi có ít nhất một món thành công? |
| Phí theo món | Mỗi lệnh thành công hoặc mỗi lệnh được xử lý chịu một khoản phí. | Món bị từ chối, bị hủy hoặc bị trả về có chịu phí không? |
| Phí theo giá trị | Phí tính theo tỷ lệ hoặc bậc trên tổng tiền. | Tính trên tổng tiền gửi lên, tổng tiền hợp lệ hay tổng tiền thực hiện thành công? Có mức tối thiểu/tối đa không? |
| Phí kết hợp | Có phí cố định cho lô và phí theo từng món hoặc theo giá trị. | Cách cộng phí, thuế, miễn giảm và làm tròn phải rõ ràng. |
| Phí theo gói doanh nghiệp | Miễn/giảm theo gói dịch vụ hoặc số lượng giao dịch. | Điều kiện đủ tư cách, ngưỡng sử dụng và thời điểm áp dụng ưu đãi. |

Không được mặc định phí theo món luôn tính trên mọi dòng trong tệp. Một biểu phí có thể thu phí khi tiếp nhận lệnh, khi ngân hàng gửi lệnh ra tuyến thanh toán hoặc khi giao dịch thành công. Sự kiện thu phí phải được định nghĩa rõ.

### Phí dự kiến và phí thực tế

Phí dự kiến được tính trước để kiểm tra khách hàng có đủ tiền hay không. Phí thực tế chỉ được chốt theo các món và sự kiện phát sinh theo biểu phí.

Với mô hình phí theo món thành công trong ví dụ:

\[
\text{Phí thực tế} = \text{Số món thành công} \times \text{Phí mỗi món}
\]

\[
2 \times 2.000 = 4.000\text{ VND}
\]

Nếu biểu phí quy định phí theo món được gửi vào hệ thống thanh toán, một món đã gửi rồi bị trả về có thể vẫn phát sinh phí; khi đó phải phân loại theo sự kiện gửi và quy tắc hoàn phí. Không tự dùng số món thành công cuối cùng để tính phí trong mọi mô hình.

### Thu phí riêng và khấu trừ vào tiền chuyển

Hai phương thức cần được phân biệt:

- **Thu phí riêng:** người gửi chịu tiền gốc cộng phí; người nhận nhận đủ số tiền trên lệnh.
- **Khấu trừ phí vào tiền chuyển:** người nhận nhận số tiền ròng sau khi trừ phí theo thỏa thuận.

Ví dụ món chuyển 2.000.000 VND và phí 2.000 VND:

| Phương thức | Người gửi bị ghi nợ | Người nhận được ghi có |
|---|---:|---:|
| Thu phí riêng | 2.002.000 VND | 2.000.000 VND |
| Khấu trừ vào tiền chuyển | 2.000.000 VND | 1.998.000 VND |

Không được hiển thị người nhận sẽ nhận 2.000.000 VND nếu cấu hình thực tế khấu trừ phí vào số tiền chuyển. Với chuyển tiền liên ngân hàng có phí trung gian, số tiền người nhận thực nhận còn phụ thuộc quy tắc chia phí của tuyến.

## 4. Tính tổng tiền gốc, phí và số tiền cần bảo đảm

Trước khi duyệt lô, ngân hàng tính tổng tiền gốc:

\[
2.000.000 + 3.500.000 + 1.500.000 = 7.000.000\text{ VND}
\]

Phí dự kiến tối đa nếu cả ba món thành công:

\[
3 \times 2.000 = 6.000\text{ VND}
\]

Tổng tiền cần bảo đảm ban đầu:

\[
7.000.000 + 6.000 = 7.006.000\text{ VND}
\]

Tài khoản nguồn có 50.000.000 VND, đủ tiền. Hạn mức lô còn lại là 9.000.000 VND; tổng tiền gốc 7.000.000 VND không vượt hạn mức.

Sau khi ngân hàng giữ tổng tiền gốc và phí dự kiến:

| Thành phần | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 50.000.000 VND | 50.000.000 VND |
| Khoản giữ cho lô | 0 VND | 7.006.000 VND |
| Số dư khả dụng | 50.000.000 VND | 42.994.000 VND |

Trong ví dụ, ngân hàng giữ phí tối đa cho cả ba món để bảo đảm đủ tiền khi xử lý. Khi ITEM-003 bị từ chối trước khi phát sinh phí, 1.502.000 VND gồm tiền gốc 1.500.000 và phí dự kiến 2.000 được giải phóng. Nếu sản phẩm chỉ giữ tiền cho món đã hợp lệ, khoản giữ ban đầu có thể chỉ là 5.504.000 VND. Quy tắc phải nhất quán với mô hình xử lý và cách thu phí.

### Tổng tiền theo từng nhóm trạng thái

Không chỉ có một con số “tổng lô”. Ngân hàng cần duy trì ít nhất các tổng sau:

| Chỉ tiêu | Ý nghĩa trong ví dụ |
|---|---:|
| Tổng tiền gốc gửi lên | 7.000.000 VND |
| Tổng phí dự kiến ban đầu | 6.000 VND |
| Tổng số tiền cần bảo đảm ban đầu | 7.006.000 VND |
| Tổng tiền gốc hợp lệ sau kiểm tra | 5.500.000 VND |
| Tổng tiền gốc bị từ chối trước gửi | 1.500.000 VND |
| Tổng tiền gốc thành công cuối cùng | 5.500.000 VND |
| Phí thực tế | 4.000 VND |
| Tổng tiền ghi nợ nguồn | 5.504.000 VND |
| Tiền gốc còn chờ | 0 VND sau khi hoàn tất cả hai món hợp lệ |

Các chỉ tiêu phải có nhãn rõ ràng: tiền gửi lên, tiền hợp lệ, tiền đã giữ, tiền đã ghi nợ, tiền đã gửi, tiền quyết toán, tiền bị từ chối, tiền hoàn và tiền còn chờ. Không dùng chung một trường tổng tiền cho các trạng thái khác nhau.

## 5. Kiểm tra từng món và kết quả kiểm tra lô

Ngân hàng kiểm tra dữ liệu lô ở hai cấp:

### Kiểm tra cấp lô

- Mã lô không trùng với lô đã tiếp nhận.
- Chủ thể gửi và tài khoản nguồn có quyền sử dụng dịch vụ chi lô.
- Tệp đúng định dạng, phiên bản và đồng tiền được hỗ trợ.
- Số lượng món không vượt giới hạn sản phẩm.
- Tổng tiền gốc khớp với tổng các dòng.
- Tổng phí dự kiến và tổng tiền cần bảo đảm được tính đúng.
- Lô đáp ứng hạn mức tổng và quy tắc phê duyệt.
- Chữ ký/chứng thực và người duyệt đúng thẩm quyền.

### Kiểm tra cấp món

- Mã món duy nhất trong lô và không trùng với món đã xử lý.
- Tên, ngân hàng, tài khoản người thụ hưởng hợp lệ theo tuyến.
- Số tiền dương, đồng tiền phù hợp.
- Nội dung chuyển và mã tham chiếu đáp ứng quy tắc.
- Hạn mức từng món và hạn mức ngày của khách hàng không bị vượt.
- Tài khoản nhận đang hoạt động và có thể nhận tiền.
- Món không vi phạm kiểm soát tuân thủ hoặc hạn chế giao dịch.

Kết quả kiểm tra có thể là:

| Mã món | Kết quả | Lý do | Số tiền được giữ |
|---|---|---|---:|
| ITEM-001 | Hợp lệ | Tài khoản nhận hoạt động, dữ liệu đủ | 2.002.000 VND |
| ITEM-002 | Hợp lệ | Tài khoản nhận hoạt động, dữ liệu đủ | 3.502.000 VND |
| ITEM-003 | Không hợp lệ | Tài khoản nhận đã đóng | 0 VND sau khi giải phóng |

Nếu ngân hàng giữ toàn lô trước khi kiểm tra chi tiết, khoản giữ ban đầu có thể bao gồm cả món chưa hợp lệ rồi được giải phóng khi kết quả kiểm tra được xác định. Nếu kiểm tra trước rồi mới giữ, chỉ các món hợp lệ mới bị giữ. Cả hai cách đều cần báo cáo rõ số tiền giữ và giải phóng.

## 6. Trạng thái lô và trạng thái từng món

Trạng thái lô là kết quả tổng hợp từ các món và các bước xử lý chung. Không được lấy trạng thái lô thay cho trạng thái của từng món.

| Trạng thái lô | Điều kiện điển hình |
|---|---|
| Draft | Lô đang được lập, chưa gửi ngân hàng. |
| Submitted | Ngân hàng đã nhận lô và cấp mã tiếp nhận. |
| Validating | Đang kiểm tra dữ liệu cấp lô và cấp món. |
| Validation failed | Lô không thể tiếp tục do lỗi cấu trúc hoặc điều kiện cấp lô. |
| Awaiting approval | Lô/một phần lô đang chờ phê duyệt theo thẩm quyền. |
| Reserved | Tiền đã được giữ cho các món đủ điều kiện hoặc toàn lô theo chính sách. |
| Processing | Các món đang được gửi và xử lý. |
| Partially completed | Có món hoàn tất và có món thất bại/chờ xử lý. |
| Completed | Tất cả món thuộc phạm vi lô đã đạt trạng thái cuối cùng thành công hoặc được xử lý theo quy tắc hoàn tất đã định nghĩa. |
| Failed/Rejected | Không có món nào được thực hiện hoặc lô bị từ chối toàn bộ. |
| Pending investigation | Có món chưa rõ kết quả cần tra soát; không thể kết luận toàn lô. |
| Cancelled | Lô được hủy hợp lệ trước khi các món không thể thu hồi. |

Trạng thái từng món có thể gồm: hợp lệ, bị từ chối, chờ phê duyệt, đã giữ tiền, đã gửi, đang clearing, đã quyết toán, đã ghi có người nhận, bị trả về, đang tra soát hoặc đã hoàn tiền.

Trong ví dụ, hai món ITEM-001 và ITEM-002 được gửi và hoàn tất; ITEM-003 bị từ chối do tài khoản nhận đóng. Trạng thái lô là Partially completed hoặc “Hoàn tất một phần”, tùy quy ước sản phẩm. Báo cáo phải nói rõ hai món thành công, một món thất bại; không hiển thị đơn giản là “Completed” nếu từ này khiến khách hàng hiểu cả ba món đều thành công.

## 7. Kết quả tổng hợp của lô sau xử lý

Giả định:

- ITEM-001: chuyển thành công 2.000.000 VND, phí 2.000 VND.
- ITEM-002: chuyển thành công 3.500.000 VND, phí 2.000 VND.
- ITEM-003: bị từ chối trước khi gửi do tài khoản nhận đã đóng; không thu phí.

Kết quả:

| Chỉ tiêu | Số lượng | Số tiền |
|---|---:|---:|
| Tổng món gửi lên | 3 | 7.000.000 VND |
| Món thành công | 2 | 5.500.000 VND |
| Món bị từ chối | 1 | 1.500.000 VND |
| Món đang chờ | 0 | 0 VND |
| Phí dự kiến tối đa | — | 6.000 VND |
| Phí thực tế | 2 món × 2.000 | 4.000 VND |
| Tổng tiền gốc đã ghi nợ | 2 | 5.500.000 VND |
| Tổng phí đã ghi nợ | 2 | 4.000 VND |
| Tổng ghi nợ tài khoản nguồn | — | 5.504.000 VND |
| Tiền gốc được giải phóng | 1 | 1.500.000 VND |
| Phí dự kiến được giải phóng | 1 | 2.000 VND |

Phép kiểm tra tổng tiền gốc:

\[
7.000.000 = 5.500.000 + 1.500.000
\]

Phép kiểm tra tổng tiền cần bảo đảm:

\[
7.006.000 = 5.504.000 + 1.502.000
\]

Trong đó 5.504.000 VND là số tiền thực ghi nợ cho hai món thành công và 1.502.000 VND là phần hold được giải phóng của món bị từ chối. Tổng này chỉ đúng theo giả định ngân hàng đã giữ toàn bộ gốc và phí dự kiến ban đầu.

## 8. Bút toán cho lô có kết quả một phần

Với chuyển tiền liên ngân hàng, ngân hàng ghi nhận riêng từng món thành công. Tổng hợp lô là tổng các bút toán của từng món, không phải một bút toán ghi có gộp cho tất cả người nhận.

### Ghi nợ nguồn và ghi nhận phí cho hai món thành công

| Thành phần | Nợ | Có |
|---|---:|---:|
| Món ITEM-001: tiền gốc + phí | Tiền gửi thanh toán doanh nghiệp: 2.002.000 | — |
| Nghĩa vụ thanh toán ITEM-001 | — | Phải trả thanh toán/chuyển tiền đi: 2.000.000 |
| Doanh thu phí ITEM-001 | — | Thu nhập phí dịch vụ: 2.000 |
| Món ITEM-002: tiền gốc + phí | Tiền gửi thanh toán doanh nghiệp: 3.502.000 | — |
| Nghĩa vụ thanh toán ITEM-002 | — | Phải trả thanh toán/chuyển tiền đi: 3.500.000 |
| Doanh thu phí ITEM-002 | — | Thu nhập phí dịch vụ: 2.000 |
| **Tổng** | **5.504.000** | **5.504.000** |

### Quyết toán tiền gốc

Khi hệ thống thanh toán xác nhận quyết toán:

| Sự kiện | Nợ | Có |
|---|---|---|
| Xóa nghĩa vụ chuyển tiền đi của hai món | Phải trả thanh toán/chuyển tiền đi: 5.500.000 | — |
| Giảm tài khoản thanh toán/quyết toán của ngân hàng | — | Tài khoản quyết toán: 5.500.000 |

Nếu hệ thống thanh toán quyết toán ròng, số tiền trên tài khoản quyết toán có thể được tổng hợp cùng các lô khác. Ngân hàng vẫn phải giữ chi tiết 2.000.000 VND và 3.500.000 VND theo mã món để đối chiếu.

### Món bị từ chối

ITEM-003 bị từ chối trước khi ghi nợ và trước khi phát sinh phí. Nếu hold được quản lý ngoài sổ cái, ngân hàng chỉ giải phóng 1.502.000 VND khỏi khoản giữ; không tạo bút toán ghi nợ/ghi có tiền gửi cho món này. Số dư sổ cái của doanh nghiệp không bị giảm bởi món bị từ chối.

Nếu ngân hàng đã ghi nợ món rồi mới nhận được trả về, phải ghi nhận khoản tiền hoàn theo sự kiện thực tế và bút toán có tham chiếu món gốc; không xử lý như trường hợp chưa từng ghi nợ.

## 9. Biến động số dư tài khoản nguồn

Giả sử tài khoản nguồn có 50.000.000 VND trước lô và ngân hàng giữ 7.006.000 VND:

| Mốc | Số dư sổ cái | Hold còn mở | Số dư khả dụng |
|---|---:|---:|---:|
| Trước khi gửi lô | 50.000.000 VND | 0 VND | 50.000.000 VND |
| Sau khi giữ toàn bộ lô | 50.000.000 VND | 7.006.000 VND | 42.994.000 VND |
| Sau khi hai món thành công được ghi nợ, món lỗi được giải phóng | 44.496.000 VND | 0 VND | 44.496.000 VND |

Biến động sổ cái cuối cùng:

\[
50.000.000 - 5.500.000 - 4.000 = 44.496.000\text{ VND}
\]

Số dư khả dụng sau khi xử lý bằng số dư sổ cái trong giả định không còn khoản giữ khác. Không được vừa ghi nợ 5.504.000 VND vừa để nguyên hold 7.006.000 VND; cách làm đó sẽ làm giảm khả dụng hai lần.

Nếu ngân hàng giữ riêng theo từng món, có thể chỉ giữ 2.002.000 VND và 3.502.000 VND cho hai món hợp lệ; món lỗi không cần giữ. Kết quả cuối cùng của số dư vẫn phải là 44.496.000 VND nếu hai món thành công và phí được thu như giả định.

## 10. Phê duyệt lô và hạn mức

Lô có thể chịu nhiều lớp giới hạn:

- Hạn mức tổng giá trị lô.
- Hạn mức số lượng món trong lô.
- Hạn mức mỗi món.
- Hạn mức ngày của khách hàng/tài khoản.
- Hạn mức theo người lập, người duyệt hoặc cấp phê duyệt.
- Hạn mức theo loại người thụ hưởng, ngân hàng nhận hoặc mục đích thanh toán.

Ngân hàng phải quy định hạn mức được kiểm tra trên tổng tiền gốc, tổng tiền gồm phí hay giá trị ròng sau khấu trừ. Trong ví dụ, hạn mức ngày tính trên tiền gốc: đã dùng 1.000.000 VND, lô có 7.000.000 VND nên tổng sử dụng là 8.000.000 VND, còn dưới hạn mức 25.000.000 VND.

Nếu một món bị từ chối trước khi gửi, hạn mức đã giữ cho món đó cần được giải phóng theo quy tắc. Nếu món đã được gửi và quyết toán, hạn mức sử dụng thường không được trả lại chỉ vì sau đó có yêu cầu hoàn tiền, trừ khi chính sách hạn mức quy định khác.

Với lô cần hai cấp phê duyệt, ngân hàng cần xác định người lập có được sửa dữ liệu sau khi duyệt không. Nếu bất kỳ món, tổng tiền hoặc tài khoản thụ hưởng nào thay đổi sau phê duyệt, phải xác định có cần duyệt lại toàn lô hay chỉ món thay đổi. Không được cho phép sửa số tiền hoặc người nhận sau khi duyệt mà vẫn giữ nguyên dấu vết phê duyệt cũ như thể dữ liệu không đổi.

## 11. Sửa, hủy và gửi lại lô

Lô có thể được gửi lại do khách hàng không nhận được phản hồi, nhưng cần phân biệt với một lô mới.

### Gửi lại cùng một lô

Nếu khách hàng tải lại cùng tệp hoặc gửi lại yêu cầu có cùng mã lô và cùng phiên bản, ngân hàng phải tra cứu trạng thái hiện tại. Không được tạo thêm các món, giữ tiền hoặc ghi nợ lần thứ hai. Nếu lô đã được xử lý một phần, hệ thống phải trả lại kết quả từng món đã có và chỉ tiếp tục xử lý các món còn ở trạng thái hợp lệ/chưa gửi theo quy tắc.

### Tạo lô mới

Một lô mới có mã riêng, được khách hàng chủ động xác nhận và phê duyệt độc lập có thể chứa các món giống lô trước. Nếu các món đủ điều kiện, chúng có thể là giao dịch mới. Ngân hàng cần kiểm tra nguy cơ trùng lặp và cảnh báo khách hàng nếu cùng danh sách người nhận/số tiền được gửi lại trong thời gian gần nhau; không tự động gộp hai lô độc lập chỉ vì nội dung giống nhau.

### Sửa một món trong lô

Nếu món bị sai tài khoản hoặc số tiền:

- Trước khi duyệt: cho phép sửa theo quyền của người lập; cập nhật tổng tiền và phí dự kiến.
- Sau khi duyệt nhưng trước khi gửi: yêu cầu phê duyệt lại theo phạm vi thay đổi.
- Sau khi đã gửi: không sửa trực tiếp lệnh gốc; cần yêu cầu hủy/recall hoặc giao dịch điều chỉnh mới theo quy tắc tuyến.

Khi sửa hoặc loại một món, tổng tiền lô và phí phải được tính lại; số tiền giữ và hạn mức phải được cập nhật tương ứng. Bản cũ của tệp và lịch sử thay đổi vẫn phải truy xuất được.

## 12. Phân biệt retry một món với hai món hợp lệ cùng lô

Một món có thể được gửi lại do timeout ở cấp giao dịch. Nếu cùng mã món và cùng mã tham chiếu gốc, ngân hàng phải tra cứu kết quả và không tạo thêm lần ghi nợ/ghi có/phí.

Hai món độc lập trong cùng một lô có thể có cùng số tiền và cùng người thụ hưởng nếu doanh nghiệp chủ động lập hai khoản thanh toán hợp lệ, ví dụ thanh toán hai hóa đơn khác nhau cho cùng nhà cung cấp. Mỗi món phải có mã riêng, nội dung/mã hóa đơn hoặc căn cứ riêng và được duyệt theo quy tắc.

| Tiêu chí | Retry cùng món | Hai món độc lập |
|---|---|---|
| Mã lô | Cùng lô và phiên bản | Có thể cùng lô hoặc hai lô khác nhau |
| Mã món | Cùng mã món gốc | Hai mã món riêng |
| Ý chí doanh nghiệp | Gửi lại vì chưa nhận kết quả | Có hai nghĩa vụ thanh toán riêng |
| Ghi nợ/phí | Tối đa một lần cho món gốc | Mỗi món có thể phát sinh tiền gốc và phí riêng |
| Kết quả tổng hợp | Không tăng số món hoặc tổng tiền | Tăng số lượng và tổng tiền theo hai món |

Nếu tệp có hai dòng giống nhau nhưng mã món khác nhau, ngân hàng không được tự kết luận là hợp lệ chỉ vì mã khác nhau. Cần áp dụng quy tắc phát hiện trùng, kiểm tra mã hóa đơn/chứng từ và yêu cầu xác nhận theo chính sách. Mục tiêu là phân biệt một dòng bị gửi lại với hai nghĩa vụ thực sự khác nhau.

## 13. Xử lý món chưa rõ kết quả và đối soát

Nếu ngân hàng gửi món ra hệ thống thanh toán nhưng timeout trước khi nhận kết quả, không được đánh dấu món thất bại ngay. Món phải chuyển sang trạng thái chưa rõ kết quả và được tra cứu theo mã tham chiếu thanh toán.

Các dữ liệu cần đối chiếu:

- Mã lô, mã món và phiên bản tệp.
- Mã giao dịch nội bộ và mã tham chiếu trên tuyến thanh toán.
- Số tiền gốc, đồng tiền, phí và tổng tiền ghi nợ dự kiến.
- Bút toán tài khoản nguồn và khoản giữ.
- Trạng thái gửi, clearing, settlement và phản hồi từ ngân hàng nhận.
- Số tiền đã ghi có người thụ hưởng nếu có xác nhận.
- Trạng thái hoàn/trả về và phí liên quan.

Kết quả tra cứu:

- Nếu món đã quyết toán: cập nhật thành công, không gửi lại.
- Nếu tuyến chưa nhận món: gửi lại cùng mã tham chiếu theo quy tắc retry.
- Nếu tuyến đã nhận nhưng đang xử lý: tiếp tục chờ, không tạo giao dịch mới.
- Nếu món bị từ chối: giải phóng hold/hạn mức và xử lý phí theo biểu phí.
- Nếu tiền đã bị ghi nợ nhưng bị trả về: ghi nhận khoản hoàn và cập nhật số tiền thực tế.

Không chốt lô là hoàn tất nếu còn món chưa rõ kết quả mà chưa có quy tắc cho phép tách kết quả. Báo cáo lô có thể hiển thị “Hoàn tất một phần – còn 1 món đang tra soát” hoặc trạng thái tương đương.

## 14. Báo cáo tổng hợp lô

Báo cáo lô cần cung cấp cả số liệu tổng hợp và khả năng xem chi tiết từng món.

### Thông tin tổng quan

- Mã lô, tên tổ chức, tài khoản nguồn và ngày thực hiện.
- Tổng số món gửi lên.
- Tổng tiền gốc gửi lên.
- Tổng số món hợp lệ, bị từ chối, thành công, đang chờ và bị trả về.
- Tổng tiền gốc theo từng trạng thái.
- Phí dự kiến, phí thực tế, phí được miễn/hoàn.
- Tổng tiền đã giữ, đã ghi nợ, đã quyết toán và đã hoàn.
- Tổng số tiền còn chờ xử lý.
- Trạng thái chung và thời điểm cập nhật gần nhất.

### Chi tiết từng món

Mỗi dòng cần có mã món, người nhận, ngân hàng nhận, số tài khoản được che theo chính sách, số tiền, phí, trạng thái, lý do lỗi, mã tham chiếu thanh toán, ngày gửi, ngày quyết toán và ngày ghi có nếu có dữ liệu.

### Công thức tổng hợp

Tổng số tiền gốc của lô:

\[
\text{Tổng tiền gốc} = \sum_{i=1}^{n}\text{Số tiền gốc của món }i
\]

Tổng tiền ghi nợ tài khoản nguồn:

\[
\text{Tổng ghi nợ} = \text{Tổng gốc đã ghi nợ} + \text{Phí thực thu} + \text{Thuế/phí khác hợp lệ}
\]

Tổng tiền gốc phải được phân rã theo trạng thái:

\[
\text{Tổng gốc gửi lên} =
\text{Gốc thành công} +
\text{Gốc bị từ chối} +
\text{Gốc đang chờ} +
\text{Gốc đã hoàn/trả}
\]

Phép cộng phải dùng các nhóm trạng thái loại trừ lẫn nhau tại cùng một thời điểm chốt. Nếu món đã thành công rồi bị trả về, báo cáo phải quy định trạng thái cuối cùng và lịch sử chuyển trạng thái để không vừa tính món vào nhóm thành công vừa tính vào nhóm hoàn.

## 15. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Tệp sai định dạng hoặc tổng tiền trong header không khớp các dòng | Từ chối toàn lô hoặc yêu cầu gửi lại theo quy tắc; không xử lý một phần nếu cấu trúc không đáng tin cậy. |
| Một số món sai tài khoản nhưng các món khác hợp lệ | Xử lý từng món nếu sản phẩm cho phép partial processing; tách rõ món lỗi và món hợp lệ. |
| Tổng phí dự kiến vượt số dư khả dụng | Từ chối hoặc yêu cầu bổ sung tiền; không ghi nợ một phần ngoài quy tắc đã công bố. |
| Tổng lô vượt hạn mức nhưng từng món đều dưới hạn mức món | Áp dụng hạn mức lô; không tự bỏ qua giới hạn tổng. |
| Một món vượt hạn mức riêng | Từ chối món hoặc chuyển phê duyệt theo chính sách; cập nhật lại tổng hợp. |
| Một món bị từ chối trước khi gửi | Giải phóng gốc/phí đã giữ cho món đó; thu phí theo đúng sự kiện phát sinh. |
| Món đã gửi nhưng bị ngân hàng nhận trả về | Ghi nhận kết quả trả về, hoàn tiền và xử lý phí theo quy tắc; giữ tham chiếu món gốc. |
| Lô bị gửi lại sau timeout | Tra cứu mã lô/phiên bản và trạng thái từng món; không tạo lô hoặc giao dịch trùng. |
| Hai món có cùng người nhận và số tiền | Kiểm tra mã món, hóa đơn/căn cứ thanh toán và cảnh báo trùng; không tự gộp hoặc tự loại. |
| Một món đang tra soát trong khi các món khác đã thành công | Giữ kết quả từng món; trạng thái lô phản ánh hoàn tất một phần/chờ xử lý. |
| Phí thay đổi sau khi lô được duyệt nhưng trước khi gửi | Áp dụng quy tắc khóa phí/báo giá; nếu phí thay đổi làm tăng tổng ghi nợ, cần xác nhận/phê duyệt lại khi điều khoản yêu cầu. |
| Tài khoản nguồn bị phong tỏa sau khi giữ lô | Kiểm tra phạm vi và thời điểm phong tỏa; dừng các món chưa gửi nếu cần, không tự giải phóng/ghi nợ trái quyết định. |
| Tài khoản nhận đóng sau kiểm tra nhưng trước khi gửi | Kiểm tra lại trạng thái tại mốc xử lý; từ chối món nếu không còn đủ điều kiện. |
| Chênh lệch giữa tổng lô và tổng các món | Không chốt lô; đối chiếu dữ liệu tệp, món bị loại, phí, thuế và bút toán. |

## 16. Tải cao, độ trễ và tính đúng của tổng hợp

Khi doanh nghiệp gửi lô có hàng nghìn hoặc hàng chục nghìn món, ngân hàng cần xác định mục tiêu độ trễ cho tiếp nhận tệp, kiểm tra cấu trúc, xác minh từng món, tính phí, giữ tiền, phê duyệt, gửi thanh toán và cập nhật kết quả. Theo dõi p95/p99 riêng cho từng chặng giúp nhận biết thời gian phản hồi của việc nhận lô khác với thời gian xử lý toàn bộ món.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Tổng số món và tổng tiền trong header phải khớp với dữ liệu chi tiết sau khi chuẩn hóa.
- Mỗi món có định danh riêng; một retry cùng mã không làm tăng số món, tổng tiền hoặc phí.
- Hai món độc lập được xử lý riêng, ngay cả khi có cùng số tiền/người nhận.
- Tổng tiền giữ không vượt số dư khả dụng; việc giữ phải được kiểm soát khi nhiều lô chạy đồng thời trên một tài khoản.
- Phí dự kiến và phí thực tế phải được tách riêng, tính theo đúng phiên bản biểu phí và sự kiện thu.
- Ghi nợ nguồn, ghi nhận phí và gửi thanh toán phải truy vết theo từng món; tổng lô chỉ là phép tổng hợp từ các món.
- Kết quả một phần phải hiển thị rõ số lượng/giá trị thành công, thất bại và đang chờ; không dùng trạng thái thành công chung khi còn món chưa rõ.
- Bút toán ghi nợ/ghi có và khoản phải trả phải cân bằng; không để một món ghi nợ hai lần hoặc ghi có hai lần.
- Khi một món timeout, việc tra cứu phải dùng mã món/mã thanh toán gốc; không gửi lại cả lô bằng mã mới nếu các món khác đã thành công.
- Báo cáo tổng hợp phải được tính từ trạng thái giao dịch đã chốt tại một mốc xác định; khi có thay đổi sau đó phải cập nhật phiên bản và lịch sử.

### Đối soát cuối ngày

Cuối ngày, ngân hàng cần đối chiếu:

1. Tổng số món và tổng tiền trên tệp gốc với số món đã tiếp nhận.
2. Món bị loại trong kiểm tra với tổng tiền không được giữ/được giải phóng.
3. Tổng hold với số tiền đã ghi nợ, phần hold đã giải phóng và phần còn mở.
4. Tổng gốc đã ghi nợ với các khoản phải trả chuyển tiền đi.
5. Tổng phí thực thu với số món/sự kiện chịu phí theo biểu phí.
6. Tổng quyết toán với các món đã được hệ thống thanh toán xác nhận.
7. Tổng tiền hoàn/trả với bút toán ghi có lại cho tài khoản nguồn.
8. Trạng thái từng món với trạng thái tổng hợp lô.
9. Các món chưa rõ kết quả với danh sách tra soát, tuổi tồn và người chịu trách nhiệm.

Nếu tổng lô không khớp, cần phân loại sai lệch: món trùng, món bị loại, phí tính sai, món chưa rõ kết quả, giao dịch trả về, sai đồng tiền hoặc chênh lệch do quyết toán ròng. Không điều chỉnh tổng lô bằng một bút toán chung mà không xác định được món gây chênh lệch.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Gửi lô có 3 món 2.000.000, 3.500.000 và 1.500.000 VND | Tổng tiền gốc hiển thị 7.000.000 VND và số món là 3. |
| Phí 2.000 VND/món thành công, giữ tối đa cho cả ba món | Phí dự kiến 6.000 VND; tổng tiền cần giữ 7.006.000 VND. |
| Hai món thành công, một món bị từ chối trước khi gửi | Tổng gốc thành công 5.500.000 VND; gốc bị từ chối 1.500.000 VND; phí thực tế 4.000 VND. |
| Thu phí riêng từ tài khoản nguồn | Tài khoản nguồn ghi nợ 5.504.000 VND; người nhận nhận đủ 5.500.000 VND cộng theo từng món. |
| Món bị từ chối sau khi đã giữ | Giải phóng 1.502.000 VND gồm gốc và phí dự kiến; không ghi nợ món lỗi nếu chưa phát sinh bút toán. |
| Lô có hai món thành công và một món thất bại | Trạng thái lô là hoàn tất một phần; trạng thái từng món được hiển thị riêng. |
| Gửi lại cùng mã lô và cùng phiên bản sau timeout | Trả trạng thái lô và từng món đã xử lý; không tạo thêm món, hold, bút toán hoặc phí. |
| Hai món độc lập có cùng người nhận/số tiền nhưng mã riêng | Kiểm tra căn cứ từng món; ghi nhận riêng nếu cả hai hợp lệ, không tự gộp. |
| Một món đã gửi nhưng chưa rõ kết quả | Giữ trạng thái chờ/tra soát; không gửi lại cả lô hoặc ghi nhận thất bại khi chưa có căn cứ. |
| Một món bị trả về sau khi đã ghi nợ | Ghi nhận hoàn trả theo mã món gốc; cập nhật số tiền thực tế và phí theo điều khoản. |
| Tổng lô vượt hạn mức nhưng từng món dưới hạn mức | Áp dụng hạn mức tổng lô; từ chối hoặc yêu cầu phê duyệt theo quy tắc. |
| Phí thay đổi giữa lúc duyệt và lúc gửi | Áp dụng quy tắc khóa phí; yêu cầu xác nhận/phê duyệt lại nếu tổng ghi nợ thay đổi vượt điều kiện đã chấp thuận. |
| Đối soát cuối ngày | Tổng gốc, phí, hold, ghi nợ, quyết toán, hoàn trả và trạng thái từng món khớp hoặc có sai lệch được phân công xử lý. |

Một lô chuyển tiền được tổng hợp đúng khi ngân hàng giải thích được tổng tiền gửi lên, tổng tiền hợp lệ, tổng tiền giữ, số tiền gốc thành công, phí dự kiến, phí thực tế, số tiền ghi nợ và phần bị từ chối/hoàn/chờ. Mọi tổng số phải truy ngược được về từng món và bút toán tương ứng. Trạng thái chung của lô phải phản ánh đúng kết quả của các món; retry cùng mã không được nhân đôi giao dịch, trong khi hai món độc lập hợp lệ vẫn phải được ghi nhận riêng.
