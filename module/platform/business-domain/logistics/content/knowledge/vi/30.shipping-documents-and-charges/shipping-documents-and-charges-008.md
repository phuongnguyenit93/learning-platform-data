# Điều chỉnh cước khi cân đo lại hoặc thay đổi dịch vụ

> **Trọng tâm bài học:** Đặc tả điều chỉnh cước từ số đo hoặc yêu cầu đổi dịch vụ có bằng chứng, gắn đúng kiện, chặng và người trả tiền. **Nguyên tắc cốt lõi:** Tính lại trên bộ đầu vào hiệu lực, chỉ áp dụng một lần sau khi đủ điều kiện, và tách chênh lệch cước khỏi tiền thực thu cũng như tiền hàng COD để truy vết qua từng lần bàn giao.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đúng đối tượng bị điều chỉnh: kiện hàng, vận đơn, chặng dịch vụ hay nghĩa vụ thanh toán của một bên.
- Chuyển số đo có bằng chứng thành trọng lượng tính cước theo đúng phiên bản quy tắc.
- Phân biệt đề xuất cước, cước đã được chấp thuận, khoản đã ghi nhận phải thu và tiền thực tế đã thu.
- Đặc tả việc cân đo lại, đổi dịch vụ, cập nhật trùng và cập nhật sai thứ tự mà không thu tiền hai lần hoặc mất lịch sử.
- Dùng nhật ký quét mã, bằng chứng giao hàng và bảng kê COD để viết tiêu chí nghiệm thu cho giao một phần, thiết bị mất kết nối và lệch tiền.

## 1. Bối cảnh và phạm vi

Một kiện được khai báo nhẹ hơn số đo tại kho, khách đổi từ giao tiêu chuẩn sang giao nhanh, hoặc chỉ một phần hàng còn đủ điều kiện đổi dịch vụ đều có thể làm thay đổi cước. Khó khăn nghiệp vụ không chỉ là tính ra một số tiền mới. Hệ thống còn phải giải thích được số tiền đó dựa vào bằng chứng nào, thuộc kiện nào, áp dụng cho chặng nào, ai chấp thuận và đã được thu hay chưa.

Bài học tập trung vào việc phân tích luồng điều chỉnh cước trong kho và giao nhận, từ số đo hoặc yêu cầu đổi dịch vụ đến kết quả đối soát. Các mức giá, tên trạng thái, mã chứng từ và ngưỡng phê duyệt dưới đây là **giả định phục vụ học tập**, không phải biểu phí hay quy định pháp lý áp dụng chung. Hàng hóa trong ví dụ là hàng thông thường, không nguy hiểm. Mọi số đo, yêu cầu và chứng từ đều đến từ nguồn được phép truy cập trong tình huống.

## 2. Xác định đối tượng trước khi tính tiền

| Đối tượng | Ý nghĩa trong bài | Liên hệ với điều chỉnh cước |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc gửi hàng của khách | Một đơn có thể được tách thành nhiều vận đơn; không mặc định toàn đơn chịu một lần điều chỉnh |
| Kiện hàng | Đơn vị vật lý được đóng gói, cân, đo và quét mã | Số đo phải gắn với đúng kiện, đúng lần đóng gói và đúng điểm bàn giao |
| Vận đơn | Hồ sơ vận chuyển gắn các kiện và các bên liên quan | Tập hợp dòng cước, dịch vụ và người trả cước theo thỏa thuận |
| Chặng | Một phần hành trình có phạm vi dịch vụ xác định | Đổi dịch vụ chỉ cho chặng còn đủ điều kiện, không mặc định áp lại giá cho toàn hành trình |
| Lần giao | Một lần thực hiện nhiệm vụ giao nhận | Một vận đơn có thể có nhiều lần giao; quét lại hoặc giao lại không tự tạo thêm cước |
| Phiếu điều chỉnh cước | Hồ sơ giải thích một thay đổi tiền | Liên kết số liệu trước, sau, nguyên nhân, chứng cứ và phê duyệt |
| Bản ghi thu tiền | Sự kiện một người thực tế nhận hoặc hoàn tiền | Không được suy ra chỉ từ việc cước đã đổi hoặc hàng đã giao |

Ví dụ: đơn `DH-801` có hai kiện `K-A`, `K-B` cùng vận đơn `VD-801`. Tại lần giao `LG-01`, người nhận chỉ nhận `K-A`; `K-B` chờ giao tiếp. Việc cân lại `K-B` phải chỉ ra tác động đến dòng cước của `K-B`, không tự tăng lại cước `K-A`, không tạo vận đơn mới và không coi toàn đơn đã giao xong.

Nếu đổi bao bì hoặc chia lại kiện, phải lưu quan hệ kiện cũ và kiện mới. Một số đo sau chia kiện không được dùng để sửa đè số đo của kiện trước chia. Nếu nhà vận chuyển thu cước theo vận đơn thay vì theo kiện, cần mô tả rõ cách tổng hợp và phân bổ tiền trước khi áp dụng ví dụ của bài này.

## 3. Hai nhóm nguyên nhân, hai bộ bằng chứng

### 3.1. Cân đo lại

Cân đo lại xác nhận hoặc sửa thông tin vật lý. Hồ sơ tối thiểu nên có:

- Mã kiện đọc được tại điểm đo, mã vận đơn và phiên bản đóng gói.
- Khối lượng thực, dài, rộng, cao và đơn vị từng giá trị.
- Điểm đo, thiết bị, nhân viên hoặc trạm đo tự động có quyền ghi nhận.
- Thời điểm đo thực tế và thời điểm hệ thống nhận bản ghi.
- Ảnh số cân hoặc ảnh kích thước nếu quy trình yêu cầu; mã tham chiếu đủ để truy xuất, không cần sao chép hình ảnh vào mọi báo cáo.
- Lý do cân lại, kết quả kiểm tra bất thường và bản đo trước được thay thế khi có quyết định hợp lệ.

Quét mã chỉ chứng minh một sự kiện quét được ghi nhận. Nó chưa tự chứng minh số cân đúng. Phải xác nhận đúng kiện đang ở bàn cân, số đo nằm trong phạm vi hợp lệ và bằng chứng thuộc cùng sự kiện. Nếu ảnh là của `K-A` nhưng mã số đo là `K-B`, hồ sơ chờ xác minh, không tự chọn giá trị cao hơn để tính cước.

### 3.2. Thay đổi dịch vụ

Đổi dịch vụ thay đổi cam kết vận hành, chẳng hạn từ tiêu chuẩn sang nhanh. Hồ sơ cần làm rõ:

- Dịch vụ cũ, dịch vụ mới, kiện và chặng chịu tác động.
- Người yêu cầu, quyền yêu cầu và người trả phần chênh lệch.
- Trạng thái thực tế của kiện tại thời điểm yêu cầu, điểm hết khả năng đổi dịch vụ và chuyến dự kiến.
- Thời điểm bắt đầu hiệu lực, cam kết giao dự kiến mới và thời hạn chấp thuận báo giá.
- Giá mới, giá cũ được thay thế, phần nào đã thực hiện và điều kiện hoàn hoặc không hoàn phần đó.
- Bằng chứng chấp thuận của bên có nghĩa vụ thanh toán theo thỏa thuận.

Một thao tác đổi nhãn trên màn hình không đủ để xác nhận đã cung cấp dịch vụ nhanh. Kho hoặc bộ phận điều vận phải nhận được yêu cầu có hiệu lực và xác nhận khả năng thực hiện. Nếu kiện đã đi khỏi điểm cho phép chuyển chuyến, kết quả có thể là từ chối, đề xuất đổi ở chặng sau hoặc chờ xử lý thủ công theo quy tắc đã công bố.

**Không dùng cân đo lại để che một thay đổi dịch vụ**, và không dùng mã đổi dịch vụ để hợp thức hóa số đo thiếu bằng chứng. Nếu cả hai cùng xảy ra, lưu riêng nguyên nhân nhưng tính lại trên cùng một bộ đầu vào cuối cùng để tránh cộng chênh lệch hai lần.

## 4. Chốt bộ quy tắc tính cước có thể tái lập

### 4.1. Những câu hỏi phải có câu trả lời

Trước khi đặc tả phép tính, cần xác nhận với vận hành và bộ phận quản lý giá:

1. Cước tính theo từng kiện, tổng trọng lượng vận đơn, chặng hay mức tối thiểu của hợp đồng?
2. Đơn vị chuẩn là gì; kích thước được lấy ở đâu; hàng được đo trước hay sau đóng gói?
3. Khối lượng quy đổi dùng hệ số nào theo dịch vụ và phiên bản bảng giá?
4. Làm tròn ở bước nào, theo bước bao nhiêu; có trọng lượng tối thiểu không?
5. Biểu giá nào áp dụng: ngày tiếp nhận ban đầu hay ngày dịch vụ mới có hiệu lực?
6. Phụ phí, ưu đãi, giới hạn giá và thuế nếu có được xử lý theo thứ tự nào?
7. Khoản đã thực hiện có được hoàn không; phần chênh lệch do ai chịu?
8. Chênh lệch nào được tự duyệt, chênh lệch nào phải kiểm tra hoặc xin chấp thuận?

Không thể suy ra các câu trả lời này chỉ từ tên dịch vụ. Một kết quả tính đúng công thức nhưng chọn sai phiên bản giá vẫn là sai nghiệp vụ.

### 4.2. Bộ quy tắc giả định dùng xuyên suốt ví dụ số

Để có thể tự kiểm tra các phép tính, bài dùng đúng các giả định sau:

- Đơn vị: kg và cm. Tiền: đồng Việt Nam, ký hiệu `đ`.
- Phạm vi giá: một tuyến nội địa giả định `A`, mỗi kiện tính riêng rồi cộng thành cước vận đơn.
- Bảng giá `BG-A-01` đã được các bên thống nhất. Trong ví dụ không có thuế, phụ phí, giảm giá hay phí thanh toán; không diễn giải đây là cách xử lý thuế ngoài thực tế.
- Khối lượng quy đổi = dài × rộng × cao / 5.000.
- Khối lượng cơ sở = giá trị lớn hơn giữa khối lượng thực và khối lượng quy đổi.
- Làm tròn khối lượng cơ sở lên bậc 0,5 kg, sau đó áp mức tính cước tối thiểu 1 kg cho từng kiện.
- Dịch vụ tiêu chuẩn: 22.000đ đến 1 kg; mỗi bậc 0,5 kg vượt 1 kg thêm 4.000đ.
- Dịch vụ nhanh: 32.000đ đến 1 kg; mỗi bậc 0,5 kg vượt 1 kg thêm 6.000đ.
- Số đo hợp lệ mới chỉ thay thế bản đo trước sau khi được xác minh. Không mặc định bản đến sau là bản đúng.

Công thức cho một kiện trong phạm vi giả định:

```text
W_quy_doi = dai_cm × rong_cm × cao_cm / 5000
W_co_so  = max(W_thuc_kg, W_quy_doi)
W_cuoc   = max(1, ceil(W_co_so / 0.5) × 0.5)
So_bac   = (W_cuoc - 1) / 0.5
Cuoc_tieu_chuan = 22000 + So_bac × 4000
Cuoc_nhanh      = 32000 + So_bac × 6000
```

`ceil` nghĩa là làm tròn lên đến số nguyên gần nhất. Giữ đủ độ chính xác ở các bước trung gian; không làm tròn 1,01 kg thành 1,0 kg trước khi xác định bậc. Trong cấu hình này, 1,00 kg tính 1 kg còn 1,01 kg tính 1,5 kg.

Đổi đơn vị phải diễn ra trước phép tính. Một giá trị `500 g` là `0,5 kg`, không phải `500 kg`. Nếu thiếu đơn vị, kích thước âm, một cạnh bằng 0 hoặc giá trị vượt phạm vi kiểm tra của thiết bị, không tạo cước chính thức từ dữ liệu đó.

## 5. Luồng nghiệp vụ từ phát hiện đến đối soát

### 5.1. Các bước và trách nhiệm

| Bước | Người hoặc bộ phận chịu trách nhiệm | Kết quả cần lưu |
|---|---|---|
| 1. Ghi nhận nguyên nhân | Kho khi cân lại, hoặc bộ phận tiếp nhận yêu cầu đổi dịch vụ | Sự kiện gốc, mã kiện, thời điểm, lý do, nguồn yêu cầu |
| 2. Kiểm tra điều kiện | Kho và điều vận | Đúng kiện, đúng chặng, bằng chứng đủ, dịch vụ mới thực hiện được |
| 3. Lập phương án cước | Bộ phận hoặc bộ tính giá được phân quyền | Bộ đầu vào, phiên bản giá, cước cũ, cước mới, chênh lệch và người trả |
| 4. Phê duyệt, chấp thuận | Người có thẩm quyền nội bộ và bên chịu tiền theo thỏa thuận | Quyết định, phạm vi chấp thuận, thời hạn hiệu lực |
| 5. Áp dụng | Bộ phận vận hành và ghi nhận công nợ | Phiên bản dịch vụ có hiệu lực, dòng điều chỉnh, tài liệu bàn giao cập nhật |
| 6. Thu hoặc hoàn tiền | Bộ phận được giao thu, hoàn | Giao dịch tiền riêng, tham chiếu điều chỉnh, phương thức và chứng từ |
| 7. Đối soát | Bộ phận đối soát | Khớp cước, thu tiền và COD; ngoại lệ còn mở nếu có |

Phê duyệt nội bộ xác nhận doanh nghiệp chấp nhận điều chỉnh. Chấp thuận của người trả xác nhận nghĩa vụ thanh toán mới trong những trường hợp hợp đồng yêu cầu. Hai việc này không thay thế nhau. Có hợp đồng đã cho phép tự điều chỉnh theo kết quả cân tại kho; khi đó phải lưu điều khoản làm căn cứ, thông báo theo thỏa thuận và giữ cơ chế khiếu nại, thay vì tạo một lần chấp thuận giả.

### 5.2. Tách trạng thái vận chuyển khỏi trạng thái điều chỉnh

Một hồ sơ điều chỉnh có thể đi qua chuỗi minh họa:

```mermaid
flowchart TD
    A["NHAP: ghi nhận cân đo hoặc yêu cầu đổi dịch vụ"] --> B["CHO_XAC_MINH: kiểm tra kiện, chứng cứ và khả năng vận hành"]
    B -->|Đủ căn cứ| C["Lập phương án theo đầu vào và bảng giá có phiên bản"]
    B -->|Không hợp lệ| X["TU_CHOI: lưu lý do và chứng cứ"]
    C --> D["CHO_CHAP_THUAN: duyệt nội bộ và chấp thuận theo thỏa thuận"]
    D -->|Đủ chấp thuận| E["DUOC_DUYET: kiểm tra lại phiên bản và điểm đổi dịch vụ"]
    D -->|Không chấp thuận| X
    D -->|Rút yêu cầu trước áp dụng| Y["HUY_TRUOC_AP_DUNG: không ghi tiền"]
    E -->|Đầu vào đã thay đổi| C
    E -->|Còn hiệu lực| F["DA_AP_DUNG: ghi dòng điều chỉnh và xác nhận bàn giao"]
    F --> G["Theo dõi thu hoặc hoàn tiền riêng"]
    G --> H["Đối soát cước, tiền thực thu và COD"]
```

Các trạng thái từ chối hoặc hủy phải gắn với bước phát sinh quyết định. Nếu một bước không cần thiết theo thỏa thuận, lưu căn cứ bỏ qua. Nếu đã áp dụng rồi mới phát hiện sai, tạo điều chỉnh đảo hoặc thay thế có liên kết, không đổi hồ sơ cũ thành “chưa từng áp dụng”.

Đồng thời phải theo dõi riêng:

- Trạng thái hàng: đang ở kho, đang trung chuyển, đang giao, giao một phần, đã giao hoặc hoàn.
- Trạng thái thanh toán cước: chưa thu, thu một phần, đã thu, chờ hoàn hoặc đã hoàn.
- Trạng thái đối soát COD: chờ nộp, đã nộp, khớp hoặc có chênh lệch.

Một hồ sơ `DA_AP_DUNG` có thể vẫn chưa thu phần chênh lệch. Một vận đơn `DA_GIAO` có thể còn tranh chấp cước. Không cho phép màn hình “hoàn tất” xóa mất các nghĩa vụ còn tồn tại này.

### 5.3. Điểm khóa và xử lý đồng thời

Khi người dùng duyệt phương án, hệ thống phải kiểm tra lại phiên bản cước và trạng thái kiện mà phương án đã dựa vào. Nếu trong lúc chờ duyệt có số đo khác được xác minh hoặc kiện đã rời điểm đổi dịch vụ, phương án cũ phải chờ tính lại, không áp dụng mù quáng.

Với đổi dịch vụ có thay đổi tiền và chuyến giao, cần có điểm cam kết rõ ràng. Trước điểm đó, phương án chỉ là đề xuất. Sau điểm đó, phiên bản dịch vụ có hiệu lực phải liên kết được với dòng cước đã ghi nhận. Nếu bước cập nhật chuyến thất bại, hồ sơ phải hiển thị đang chờ xử lý, tránh báo đã đổi dịch vụ trong khi kho vẫn xử lý theo nhãn cũ. Việc giải phóng hoặc giữ kiện chờ xử lý phải tuân thủ chính sách vận hành đã thống nhất, không tự phát sinh từ một lỗi màn hình.

## 6. Sản phẩm mẫu: cân đo lại một kiện trong vận đơn nhiều kiện

Đơn `DH-801`, vận đơn `VD-801` có hai kiện. Người gửi trả cước, áp dụng dịch vụ tiêu chuẩn và `BG-A-01`. Đây là tình huống độc lập; các bản đo mới trong ví dụ không được hiểu là dữ liệu thực tế của doanh nghiệp nào.

### 6.1. Cước trước khi cân lại

| Kiện | Khối lượng thực | Dài × rộng × cao | Khối lượng quy đổi | Khối lượng tính cước | Cước |
|---|---:|---:|---:|---:|---:|
| K-A | 1,2 kg | 20 × 15 × 10 cm | 0,6 kg | 1,5 kg | 26.000đ |
| K-B | 0,8 kg | 20 × 20 × 10 cm | 0,8 kg | 1,0 kg | 22.000đ |
| **Tổng** | | | | | **48.000đ** |

Cước `K-A` = 22.000 + 1 × 4.000 = 26.000đ. `K-B` áp mức tối thiểu 1 kg.

### 6.2. Số đo được xác minh tại kho

Nhật ký tại trạm cân ghi `K-A` có khối lượng thực 1,3 kg và kích thước 40 × 25 × 20 cm. Bộ phận kho xác nhận bản khai kích thước trước bị nhập sai; kiện chưa thay bao bì. Ảnh và mã trạm đo khớp với `K-A`. `K-B` không thay đổi.

```text
K-A:
W_quy_doi = 40 × 25 × 20 / 5000 = 4 kg
W_cuoc   = max(1, làm tròn lên 0,5 của max(1,3; 4)) = 4 kg
So_bac   = (4 - 1) / 0,5 = 6
Cuoc_moi = 22000 + 6 × 4000 = 46000đ

Tổng cước mới VD-801 = 46000 + 22000 = 68000đ
Chênh lệch          = 68000 - 48000 = +20000đ
```

Phiếu `DC-801-01` phải liên kết bản đo cũ, bản đo mới, bằng chứng xác minh và dòng cước `K-A`. Theo giả định hợp đồng của tình huống này, người gửi chấp thuận khoản tăng 20.000đ trước khi áp dụng. Nếu chưa có chấp thuận, cước mới chỉ là phương án, không phải khoản tiền được giao cho nhân viên thu từ người nhận.

### 6.3. Ghi nhận tiền sau điều chỉnh

| Tình trạng cước trước đó | Xử lý sau khi áp dụng DC-801-01 |
|---|---|
| Chưa thu khoản nào | Tổng cước người gửi còn phải trả là 68.000đ |
| Đã thu đủ 48.000đ | Phát sinh còn phải thu thêm 20.000đ từ người gửi |
| Chỉ mới thu 30.000đ | Còn phải thu 68.000 − 30.000 = 38.000đ, không chỉ 20.000đ |

Đây là ba khả năng thay thế nhau, không phải ba khoản phải cộng. Người học cần phân biệt **chênh lệch cước** và **số dư còn phải thanh toán**.

Sổ dòng cước lưu bản gốc 48.000đ và dòng điều chỉnh +20.000đ. Màn hình có thể trình bày “cước hiện hành 68.000đ”, nhưng vẫn truy xuất được cách hình thành con số đó. Nếu cần chứng từ thanh toán hoặc kế toán riêng, yêu cầu phải xác định loại chứng từ và quy trình của đơn vị; phiếu điều chỉnh vận hành trong bài không tự thay thế mọi chứng từ khác.

### 6.4. Phiếu đầu ra hoàn chỉnh và quyết định thiết kế

Chọn **nhánh đã thu đủ 48.000đ** ở bảng trên để hoàn tất một luồng đầu-cuối; hai nhánh còn lại không cộng vào nhánh này. Trong nhánh được chọn, không có COD; kiện vẫn ở kho, không đổi dịch vụ. Các mã tham chiếu sau là mã minh họa nội bộ của tình huống, không phải đường dẫn chứng từ thật.

| Trường trên phiếu DC-801-01 | Giá trị và kết quả đã xác nhận |
|---|---|
| Phạm vi | DH-801 / VD-801 / K-A, phiên bản đóng gói 1; K-B không đổi |
| Căn cứ trước | Bản đo DO-801-A-01: 1,2 kg; 20 × 15 × 10 cm; cước K-A 26.000đ |
| Căn cứ sau | Bản đo DO-801-A-02: 1,3 kg; 40 × 25 × 20 cm; mã sự kiện EV-801-A-02 từ trạm CAN-01 |
| Xác minh | Nhân viên kho được phân quyền xác nhận ảnh ANH-801-A-02 khớp kiện, số đo và cùng lần cân; bản đo trước sai kích thước, không đổi bao bì |
| Phạm vi giá | BG-A-01, tiêu chuẩn, từng kiện; K-A tính 4 kg, cước đích 46.000đ |
| Tiền vận đơn | Trước 48.000đ; đích 68.000đ; điều chỉnh +20.000đ; người gửi chịu tiền |
| Phê duyệt | Người có quyền duyệt nội bộ và người gửi chấp thuận đúng phương án +20.000đ; bằng chứng CHAP-801-01 gắn với đầu vào này |
| Điều kiện áp dụng | Cước hiện hành vẫn phiên bản 1, bản đo sau vẫn hiệu lực; phiếu chưa từng được áp dụng |
| Dòng cước được ghi | Giữ bản gốc 48.000đ; ghi một dòng DC-801-01 +20.000đ; cước thành phiên bản 2, tổng 68.000đ |
| Bàn giao | Kho xác nhận bảng kê BK-801 phiên bản 2 ghi người gửi còn trả 20.000đ; không giao nhân viên thu khoản này từ người nhận |
| Thu tiền | Biên nhận TC-801-02 xác nhận người gửi trả thêm 20.000đ, tham chiếu DC-801-01; cộng khoản cũ 48.000đ thành đã thu 68.000đ |
| Kết thúc nhánh | DC-801-01 ở DA_AP_DUNG; cước đã thu đủ, số dư 0; đối soát khớp phiếu, hai khoản thu và bảng kê; hàng vẫn ở kho, chưa suy ra đã giao |

Ba lựa chọn thiết kế cần giải thích khi bàn giao đặc tả:

1. **Điều chỉnh ở K-A nhưng tổng hợp ở vận đơn:** giữ dòng K-B 22.000đ để nhân viên kiểm tra ngay tác động đúng phạm vi; không phân bổ lại tăng cước sang kiện không có thay đổi.
2. **Giữ bản gốc và dòng +20.000đ:** giúp tính lại cước hiện hành lẫn số dư, đồng thời xử lý được việc phát hiện sai sau áp dụng bằng một khoản đảo có liên kết, không xóa dấu vết thu tiền.
3. **Tách duyệt, bàn giao và thu tiền:** người gửi đồng ý chưa có nghĩa đã trả, máy chủ đổi cước chưa có nghĩa kho đã nhận bản kê mới. Các xác nhận riêng bảo vệ người thu khỏi phải giải trình một mức tiền chưa được bàn giao.

Nhánh ngoại lệ: nếu EV-801-A-02 được gửi lại do mất phản hồi, trả lại kết quả DC-801-01 đã xử lý, không tạo thêm +20.000đ hoặc biên nhận mới. Nếu ảnh không khớp K-A ngay tại bước xác minh, giữ CHO_XAC_MINH, chưa ghi dòng tiền; phiếu chỉ tiếp tục sau khi có bằng chứng đúng. Hai nhánh này không làm biến đổi tiền thực thu đã được xác nhận trong lịch sử.

## 7. Ví dụ đổi dịch vụ và thay đổi nhiều đầu vào

### 7.1. Đổi dịch vụ trước khi thực hiện chặng bị ảnh hưởng

Vận đơn độc lập `VD-902` có một kiện, khối lượng tính cước đã xác minh là 2 kg. Hàng đang ở kho xuất phát và chưa bắt đầu chặng vận chuyển. Khách gửi yêu cầu đổi tiêu chuẩn sang nhanh cho toàn hành trình. Kho xác nhận còn chuyến phù hợp, người gửi đồng ý thời gian dự kiến mới và phần chênh lệch. Tình huống giả định cho phép thay thế toàn bộ giá tiêu chuẩn chưa thực hiện bằng giá nhanh.

```text
Số bậc vượt 1 kg = (2 - 1) / 0,5 = 2
Cước tiêu chuẩn = 22000 + 2 × 4000 = 30000đ
Cước nhanh      = 32000 + 2 × 6000 = 44000đ
Chênh lệch      = +14000đ
```

Nếu đã thu 30.000đ thì còn thu 14.000đ. Không cộng cả 44.000đ vào khoản cũ, vì trong tình huống này giá nhanh thay thế giá tiêu chuẩn, không phải dịch vụ bổ sung độc lập.

Nếu yêu cầu đến khi hàng đã bắt đầu hành trình, không tự dùng phép tính trên. Cần quy tắc riêng cho phần đã thực hiện và phần còn lại, bao gồm khả năng cung cấp dịch vụ mới. Không thể chỉ đổi tên dịch vụ để tạo một cam kết giao mà mạng vận hành không đáp ứng được.

### 7.2. Cân lại và đổi dịch vụ trong cùng một yêu cầu

Vẫn dùng một kiện độc lập với cước gốc tiêu chuẩn 2 kg là 30.000đ. Sau xác minh, khối lượng tính cước là 2,5 kg và khách đồng thời chọn dịch vụ nhanh. Phương án cuối cùng phải tính trên **2,5 kg và dịch vụ nhanh**:

```text
Cước đích = 32000 + ((2,5 - 1) / 0,5) × 6000 = 50000đ
Chênh lệch so với cước hiện hành 30000đ = +20000đ
```

Không cộng máy móc “tăng cân tiêu chuẩn 4.000đ” với “đổi nhanh ở 2 kg tăng 14.000đ” thành 18.000đ. Cách đó bỏ sót tác động của bậc cân tăng theo đơn giá dịch vụ nhanh.

Có thể giải thích 20.000đ thành hai bước hợp lệ: từ tiêu chuẩn 2 kg lên tiêu chuẩn 2,5 kg tăng 4.000đ; từ tiêu chuẩn 2,5 kg sang nhanh 2,5 kg tăng 16.000đ. Tuy nhiên tổng áp dụng chỉ được là một kết quả đích hoặc chuỗi phiên bản có liên kết rõ ràng, không ghi cả kết quả tổng và các bước giải thích thành các khoản thu riêng.

### 7.3. Giảm cước và chênh lệch bằng không

- Nếu cân lại hợp lệ làm cước giảm, phải tạo khoản giảm theo cùng nguyên tắc truy vết, không chỉ tự động áp dụng khi số tiền tăng.
- Nếu đã thu nhiều hơn cước sau điều chỉnh, ghi nghĩa vụ hoàn hoặc bù trừ theo thỏa thuận; trạng thái “chờ hoàn” chưa có nghĩa là đã hoàn tiền.
- Nếu cân đo thay đổi nhưng vẫn trong cùng bậc cước, chênh lệch có thể bằng 0. Vẫn giữ lịch sử số đo và quyết định; không tạo khoản phải thu bằng 0 như một giao dịch tiền thật.
- Khách chọn dịch vụ thấp hơn không mặc định được hoàn toàn bộ chênh lệch bảng giá nếu một phần dịch vụ đã được thực hiện. Phải xác định điều kiện trước khi báo số tiền hoàn.

## 8. Chứng từ và dữ liệu cần mang theo qua bàn giao

### 8.1. Phiếu điều chỉnh phải trả lời được điều gì?

| Nhóm | Dữ liệu đề xuất | Mục đích vận hành |
|---|---|---|
| Định danh | Mã điều chỉnh, vận đơn, kiện, chặng, mã đơn liên quan | Tránh áp nhầm sang kiện hoặc chặng khác |
| Nguyên nhân | Cân lại, sửa dữ liệu nhập, đổi dịch vụ hoặc kết hợp | Phân biệt việc sửa sự thật vật lý và đổi cam kết |
| Trước và sau | Số đo, đơn vị, dịch vụ, người trả, phiên bản cước | Tái dựng đầy đủ kết quả, không chỉ giữ số chênh lệch |
| Căn cứ giá | Mã bảng giá, ngày hiệu lực, quy tắc làm tròn, quy tắc phí liên quan | Tính lại cho ra cùng kết quả |
| Chứng cứ | Mã sự kiện quét, mã lần đo, tham chiếu ảnh, yêu cầu và chấp thuận | Kiểm tra nguồn, thời điểm và quyền thực hiện |
| Tiền | Cước hiện hành trước, cước đích, chênh lệch, loại tiền | Tách thay đổi giá khỏi việc đã thu bao nhiêu |
| Quyết định | Người duyệt, người chấp thuận, thời điểm, căn cứ hợp đồng nếu có | Xác định ai chịu trách nhiệm |
| Áp dụng | Phiên bản kỳ vọng, phiên bản mới, trạng thái xử lý | Ngăn ghi đè thay đổi đồng thời |
| Thu, hoàn và đối soát | Tham chiếu giao dịch, số còn phải thu hoặc hoàn, mã bảng kê | Theo dõi đến lúc tiền thực sự khớp |

Quyền xem và sửa nên theo công việc: kho ghi số đo, điều vận xác nhận khả năng đổi chuyến, người được phân quyền duyệt tiền, bộ phận thu ghi tiền thực nhận. Không dùng quyền quét mã thông thường để sửa trực tiếp số cước đã áp dụng. Chỉ cung cấp cho nhân viên giao nhận thông tin cần thu và hướng dẫn cần thực hiện, không mở toàn bộ hồ sơ hợp đồng hay dữ liệu thanh toán không liên quan.

### 8.2. Khi cước thay đổi sau khi in bảng kê

Bảng kê xuất kho hoặc giao hàng phải có phiên bản. Nếu phiếu điều chỉnh được áp dụng sau khi bảng kê được phát hành:

1. Xác định các kiện và nhân viên đang giữ bản kê cũ.
2. Tạo bản cập nhật hoặc chứng từ bổ sung có tham chiếu, không sửa lặng lẽ bản đã bàn giao.
3. Yêu cầu điểm nhận xác nhận đã nhận thay đổi trước khi thu số tiền mới theo quy trình đã thống nhất.
4. Giữ bản cũ và bản mới để đối chiếu khi nhân viên nộp tiền.
5. Nếu chưa thể xác nhận việc nhận thay đổi, đưa vào luồng ngoại lệ. Không mặc định nhân viên đã biết chỉ vì máy chủ có giá mới.

Thông tin “đã gửi cập nhật” khác với “thiết bị đã nhận”, và khác với “người có trách nhiệm đã xác nhận”. Sự khác biệt này đặc biệt quan trọng khi nhân viên mất kết nối.

## 9. Nhật ký quét, số đo đến trễ và chống áp dụng trùng

### 9.1. Một sự kiện nên mang theo hai mốc thời gian

- `occurred_at`: thời điểm đo hoặc thao tác thực tế tại thiết bị.
- `received_at`: thời điểm máy chủ nhận được.

Thời điểm thiết bị có thể sai nếu đồng hồ lệch. Không sắp xếp mọi thay đổi chỉ theo thời gian do thiết bị tự khai. Cần kết hợp mã sự kiện, điểm bàn giao, thứ tự của thiết bị nếu có, trạng thái kiện và quan hệ bản đo được thay thế.

Ví dụ, trạm kho gửi bản đo hợp lệ `DO-12` sau khi kết nối được khôi phục. Máy chủ đã nhận một bản đo kiểm tra `DO-13` ở điểm bàn giao sau đó. `DO-12` đến muộn không được tự động thay `DO-13` chỉ vì `received_at` mới hơn. Hệ thống giữ sự kiện, đánh dấu xung đột nếu cần và chỉ lập phương án từ bản đo đã được quyết định là có hiệu lực.

### 9.2. Quét trùng không phải lần cân mới

Cần phân biệt:

- Cùng mã sự kiện gửi lại do thiết bị chưa nhận phản hồi: xử lý một lần, trả lại kết quả đã xử lý.
- Quét cùng mã kiện hai lần ở cùng bàn cân: có thể là thao tác trùng, chưa đủ căn cứ coi là số đo mới.
- Cân lại thật có số đo hoặc điều kiện đóng gói mới: tạo mã lần đo mới, liên kết lần đo trước và nêu lý do.

Khóa chống xử lý trùng phải dựa trên định danh nguồn đủ rõ, ví dụ mã thiết bị kết hợp mã sự kiện, còn dòng áp dụng tiền phải gắn duy nhất với mã điều chỉnh và phiên bản được duyệt. Không dùng riêng mã vận đơn làm khóa cho mọi lần đo vì một vận đơn có nhiều kiện và nhiều lần cân hợp lệ.

### 9.3. Mất kết nối ở bàn cân hoặc khi giao hàng

Khi ngoại tuyến, thiết bị có thể lưu số đo và yêu cầu chờ đồng bộ. Dữ liệu đó cần được thể hiện là chưa được hệ thống trung tâm xác minh. Không cho phép một giá dự kiến trên thiết bị cũ tự biến thành khoản phải thu mới.

Khi kết nối lại:

1. Nhận sự kiện một lần theo khóa chống trùng, giữ nguyên dấu thời gian nguồn và dấu thời gian nhận.
2. Xác minh kiện, phiên bản đóng gói và quyền ghi của thiết bị.
3. Kiểm tra xung đột với dịch vụ, số đo và cước đang có hiệu lực.
4. Tính hoặc tính lại phương án; yêu cầu chấp thuận lại nếu giá hay phạm vi thay đổi vượt nội dung đã được đồng ý.
5. Chỉ phát lệnh thu hoặc cập nhật bảng kê khi phương án đã có hiệu lực theo quy trình.

Nếu thiết bị đã ghi nhận thu tiền theo bản kê cũ, phải tiếp nhận đúng tiền thực thu rồi đối soát phần thiếu hoặc thừa. Không sửa lịch sử thành “đã thu đủ giá mới” chỉ để làm khớp tổng trên hệ thống.

## 10. Giao một phần, bằng chứng giao hàng và COD

### 10.1. Không kéo trạng thái toàn đơn từ một lần giao

Với vận đơn hai kiện, bằng chứng giao hàng phải cho biết kiện nào được nhận, nhận lúc nào, bằng cách nào và thuộc lần giao nào. Một chữ ký cho `K-A` không tự xác nhận đã giao `K-B`. Nếu chỉ `K-B` đổi dịch vụ cho lần giao sau, phải xác định lại điều kiện và giá của phạm vi đó, không áp giá mới cho kiện đã hoàn thành.

Bằng chứng giao hàng là căn cứ cho kết quả giao. Nó không tự là bằng chứng khách đã đồng ý một cước tăng mới, trừ khi quy trình chấp thuận hợp lệ có ghi rõ nội dung đó và liên kết được với bằng chứng. Một ảnh đặt hàng trước cửa cũng không tự chứng minh số tiền đã được thu.

### 10.2. Tách tiền hàng COD khỏi tiền cước

COD là tiền thu hộ theo chỉ dẫn đã được phép của bên gửi hoặc chủ hàng. Cước là khoản cho dịch vụ vận chuyển. Dù cùng một người giao thu trong một lần, hai khoản vẫn cần được đối soát riêng theo người thụ hưởng và nghĩa vụ thanh toán.

Tình huống độc lập `VD-903`:

- Hai kiện `K-C`, `K-D`; tổng tiền hàng COD 600.000đ.
- Chỉ dẫn đã được xác nhận cho phép giao một phần; COD phân bổ `K-C` là 360.000đ, `K-D` là 240.000đ.
- Người gửi trả toàn bộ cước. Một điều chỉnh cước hợp lệ tăng 20.000đ đang được ghi cho người gửi.
- Lần giao `LG-01` chỉ giao `K-C`. Bằng chứng giao hàng xác nhận đúng kiện này. Nhân viên thực thu 360.000đ tiền hàng, không thu cước.

Kết quả đúng: COD đã thu 360.000đ, COD chưa thu 240.000đ gắn `K-D`; người gửi vẫn chịu khoản tăng cước 20.000đ. Không yêu cầu người nhận trả 380.000đ, không ghi COD đã thu 600.000đ và không tự trừ 20.000đ vào tiền hàng.

Nếu `K-D` cuối cùng bị trả lại, phải kết thúc nghĩa vụ thu COD của kiện đó bằng quyết định được phép theo quy trình hoàn, không đổi thành “đã thu 240.000đ”. Cước hoàn nếu có là một quy tắc và dòng tiền riêng, không suy ra từ việc phát sinh lần giao thứ hai.

### 10.3. Đối soát khi lệch tiền

Giả sử trong cùng tình huống, bảng kê ghi COD phải nộp cho `K-C` là 360.000đ nhưng số tiền được xác nhận nộp chỉ 350.000đ. Chênh lệch thiếu là 10.000đ. Hồ sơ cần:

- Giữ nguyên số tiền thực tế đã ghi nhận từ khách và bằng chứng tương ứng.
- Đối chiếu biên nhận khách, giao dịch thanh toán nếu có, tiền nhân viên nộp và bảng kê phiên bản đã dùng.
- Mở ngoại lệ đối soát 10.000đ, giao trách nhiệm xác minh theo quy trình; không tự kết luận bên nào chiếm dụng hoặc phải bồi hoàn.
- Không sửa cước tăng 20.000đ thành 10.000đ để bù thiếu COD.
- Nếu có thỏa thuận bù trừ giữa các nghĩa vụ, lưu chứng từ và quyền phê duyệt riêng; bảng kê vẫn phải nhìn thấy số gốc và khoản bù trừ.

Nếu chưa xác định khách đã trả 360.000đ hay chỉ 350.000đ, đây là thiếu căn cứ thu tiền, không được mặc định toàn bộ chênh lệch là thiếu nộp của nhân viên. Mỗi kết luận cần nguồn chứng minh phù hợp.

## 11. Bảng quyết định cho các điểm dễ sai

| Điều kiện quan sát được | Kết quả nghiệp vụ mong muốn |
|---|---|
| Số đo mới hợp lệ, đúng kiện, cùng bậc cước | Lưu bản đo và lịch sử; chênh lệch 0; không tạo khoản thu mới |
| Số đo có kích thước thiếu đơn vị hoặc bằng chứng không khớp | Chờ xác minh; không tự áp dụng giá cao hơn |
| Hệ số quy đổi của dịch vụ mới khác dịch vụ cũ | Tính lại theo cấu hình dịch vụ đích, không chỉ đổi đơn giá trên cân cũ |
| Chấp thuận giá dựa trên phiên bản đã bị thay thế | Chặn áp dụng cũ; tính lại và xin chấp thuận lại khi cần |
| Cùng sự kiện cân gửi lại nhiều lần | Một sự kiện hiệu lực, tối đa một dòng tiền tương ứng; có dấu vết nhận lại |
| Bản đo cũ đến sau bản đo mới đã xác minh | Giữ lịch sử; không tự hạ phiên bản cước hoặc thay bản đo hiệu lực |
| Đổi dịch vụ nhưng chặng liên quan đã vượt điểm được phép | Từ chối hoặc lập phương án phạm vi còn thực hiện được; không hứa cam kết cũ |
| Một trong nhiều kiện đã giao | Chỉ xét kiện và chặng còn đủ điều kiện; không kéo trạng thái toàn vận đơn từ một POD |
| Cước đã thu bị điều chỉnh giảm | Tạo khoản giảm, xác định số phải hoàn hoặc bù trừ; theo dõi đến khi thực hiện xong |
| Không xác định được người phải trả chênh lệch | Chờ làm rõ; không mặc định chuyển cho người nhận hoặc khấu trừ COD |

## 12. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí sau dùng cấu hình giả định của bài. Khi triển khai, cần thay bằng quy tắc đã được phê duyệt của đơn vị.

### AC-01. Tính lại theo từng kiện và có thể giải thích

**Cho trước** `VD-801` có tổng cước 48.000đ, các số đo như mục 6 và bản đo mới `K-A` đã được xác minh. **Khi** lập phương án điều chỉnh theo `BG-A-01`, **thì** cước đích phải là 68.000đ, chênh lệch +20.000đ; dòng `K-B` vẫn 22.000đ. Người kiểm tra truy xuất được kích thước 40 × 25 × 20 cm, 4 kg quy đổi và 6 bậc vượt mức đầu.

### AC-02. Chấp thuận không còn khớp đầu vào

**Cho trước** khách đồng ý phương án `PA-1` dựa trên phiên bản cước 3. **Khi** trước lúc áp dụng, phiên bản hiện hành đã thành 4 do một thay đổi hợp lệ khác, **thì** hệ thống không áp `PA-1` trên phiên bản 4. Hồ sơ báo cần tính lại, giữ nguyên bằng chứng khách đã đồng ý nội dung nào, không gắn chấp thuận cũ sang giá mới.

### AC-03. Quét trùng và đồng bộ lại

**Cho trước** thiết bị gửi cùng sự kiện `EV-15` ba lần do mất phản hồi. **Khi** máy chủ tiếp nhận các lần gửi, **thì** chỉ có một bản ghi nghiệp vụ hiệu lực cho sự kiện đó và tối đa một lần áp dụng của cùng điều chỉnh đã duyệt. Các lần gửi lại không tạo ba khoản chênh lệch.

### AC-04. Sự kiện đến sai thứ tự

**Cho trước** `DO-13` là bản đo hiệu lực đã được xác minh ở điểm bàn giao sau. **Khi** `DO-12` từ điểm trước được đồng bộ muộn, **thì** hệ thống giữ bản đo đến muộn để kiểm tra nhưng không tự thay `DO-13` hoặc tạo khoản đảo tiền. Nếu có xung đột chưa giải quyết được, hồ sơ chuyển chờ xác minh với người phụ trách rõ ràng.

### AC-05. Đổi dịch vụ thực hiện được và chỉ tính chênh lệch

**Cho trước** `VD-902` chưa thực hiện chặng, giá tiêu chuẩn 30.000đ đã thu đủ và yêu cầu đổi nhanh hợp lệ. **Khi** khách chấp thuận và kho xác nhận còn khả năng đổi chuyến, **thì** cước hiện hành là 44.000đ, còn phải thu 14.000đ, dịch vụ mới liên kết đúng phiếu điều chỉnh. Nếu kho chưa xác nhận được chuyến, không hiển thị đã đổi dịch vụ hoàn tất.

### AC-06. Giao một phần không làm sai COD

**Cho trước** tình huống `VD-903` tại mục 10, **khi** chỉ `K-C` được xác nhận giao và thu 360.000đ, **thì** bảng kê ghi COD đã thu 360.000đ, còn 240.000đ gắn kiện chưa giao và không cộng 20.000đ cước của người gửi vào khoản thu người nhận. POD và lần giao phải liên kết được với `K-C`.

### AC-07. Giá mới đến khi nhân viên ngoại tuyến

**Cho trước** nhân viên đang dùng bảng kê phiên bản 1 ngoại tuyến; phiên bản 2 có thay đổi tiền nhưng chưa được thiết bị xác nhận nhận. **Khi** nhân viên đồng bộ khoản thực thu theo bản 1, **thì** hệ thống lưu đúng số tiền thực thu và phiên bản đã dùng, không tự đổi con số thành khoản phải thu theo bản 2. Phần chênh lệch được đưa vào xử lý riêng theo người trả đã được xác định.

### AC-08. Hoàn cước và thiếu tiền là hai hồ sơ khác nhau

**Cho trước** có khoản giảm cước được duyệt và một bảng kê COD đang thiếu tiền, **khi** bộ phận đối soát xử lý, **thì** mỗi khoản có tham chiếu và số tiền riêng. Không tự khấu trừ lẫn nhau nếu chưa có căn cứ được phép. Khoản hoàn chỉ mang trạng thái đã hoàn sau khi có giao dịch hoàn được xác nhận.

### AC-09. Phát hiện lỗi sau khi áp dụng

**Cho trước** một điều chỉnh đã ghi +20.000đ nhưng sau đó được xác nhận chỉ nên tăng +12.000đ, **khi** người có thẩm quyền duyệt sửa, **thì** hệ thống giữ dòng +20.000đ và ghi điều chỉnh liên kết −8.000đ, hoặc thực hiện cơ chế đảo và ghi lại có kết quả ròng tương đương. Lịch sử phải giải thích được tổng tăng cuối cùng 12.000đ và số dư phải thu hoặc hoàn tương ứng với tiền đã thu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Làm tròn 1,01 kg xuống 1 kg trước khi áp bậc | Nhầm quy tắc làm tròn số hiển thị với quy tắc tính cước, làm thiếu một bậc | Giữ số gốc, chuẩn hóa đơn vị rồi làm tròn lên 0,5 kg; theo BG-A-01, 1,01 kg thành 1,5 kg, không thành 1 kg |
| Sau đổi tiêu chuẩn sang nhanh, cộng nguyên giá nhanh vào cước cũ | Nhầm giá thay thế với dịch vụ cộng thêm, dẫn đến thu trùng | Với VD-902 chưa thực hiện chặng: sai 30.000 + 44.000; đúng cước đích 44.000đ, tăng 14.000đ |
| Tăng 20.000đ và cho rằng luôn chỉ còn thu 20.000đ | Bỏ qua công nợ hoặc tiền đã thu trước điều chỉnh | Nếu cước đích 68.000đ và mới thu 30.000đ, số dư là 38.000đ; hiển thị riêng chênh lệch +20.000đ và số còn thu |
| Lấy bản đo có received_at mới nhất làm bản hiệu lực | Bỏ qua ngoại tuyến và thứ tự bàn giao; bản cũ có thể đến sau, kéo sai giá về phiên bản cũ | Lưu cả hai mốc thời gian và quan hệ thay thế; giữ DO-13 đã xác minh, đưa DO-12 đến muộn vào kiểm tra thay vì tự ghi giảm cước |
| Cùng EV-15 gửi ba lần tạo ba phiếu tăng cước | Dùng lần nhận dữ liệu làm định danh nghiệp vụ, khiến kho hoặc người thu bị giao khoản trùng | Nhận diện bằng thiết bị và mã sự kiện; mỗi điều chỉnh/phiên bản được duyệt chỉ có một lần áp dụng hiệu lực, lần gửi lại trả kết quả cũ |
| Giao một kiện rồi ghi toàn vận đơn đã giao và khấu trừ cước vào COD | Nhầm bằng chứng giao hàng với bằng chứng thu hoặc chấp thuận, khiến thiếu tiền hàng và sai người trả | Gắn POD với kiện/lần giao; VD-903 chỉ thu COD K-C 360.000đ, để 240.000đ ở K-D và +20.000đ cước ở người gửi |
| Đánh dấu đã thu đủ ngay khi phiếu ở DA_AP_DUNG hoặc máy chủ phát bảng kê mới | Gộp ghi nhận nghĩa vụ với giao tiền, không biết thiết bị còn dùng bản cũ | Chỉ ghi đã thu bằng giao dịch xác nhận; lưu phiên bản bảng kê thực dùng và số thực thu, mở ngoại lệ thiếu/thừa để đối soát riêng |

## Bài thực hành

Bốn bài độc lập, không cộng dồn số tiền hoặc sự kiện giữa các bài. Bài 1 và 2 dùng BG-A-01; bài 3 và 4 cung cấp sẵn giá hợp lệ để tập trung xử lý bằng chứng và bàn giao. Tất cả dùng hàng thông thường, nguồn dữ liệu được phép và không có thuế, phụ phí hay ưu đãi ngoài những khoản nêu rõ.

### Bài 1. Tính phương án cân lại và đổi dịch vụ

Dùng duy nhất cấu hình `BG-A-01` trong mục 4. Một vận đơn độc lập `VD-BT-01` có một kiện, khối lượng khai báo 0,9 kg, kích thước 20 × 20 × 10 cm, dịch vụ tiêu chuẩn. Người gửi đã thanh toán đủ cước ban đầu. Tại kho, số đo mới hợp lệ là 1,1 kg và 30 × 20 × 20 cm, không thay bao bì. Sau đó người gửi muốn đổi sang nhanh trước khi bắt đầu hành trình; điều vận xác nhận thực hiện được. Người gửi là bên trả toàn bộ cước và đã chấp thuận đúng phương án cuối cùng. Không có COD, thuế, phụ phí hay ưu đãi trong bài tập.

Thiết bị cân gửi lại cùng một sự kiện hai lần do mất kết nối. Hãy trả lời:

1. Cước ban đầu, trọng lượng tính cước sau cân lại, giá tiêu chuẩn sau cân lại và giá nhanh cuối cùng là bao nhiêu?
2. Nếu cả cân lại và đổi dịch vụ được duyệt trong một phương án, phải ghi chênh lệch cuối cùng bao nhiêu?
3. Nếu khoản tăng do cân lại đã được áp dụng và thu đủ trước khi khách đổi nhanh, còn phải thu thêm bao nhiêu ở bước đổi dịch vụ?
4. Cần những bằng chứng nào để không nhầm thao tác gửi lại với một lần cân mới?
5. Nếu khách rút yêu cầu đổi nhanh trước khi nó được áp dụng nhưng bản đo mới vẫn hợp lệ, phần nào của cước cần giữ?

### Bài 2. Ngưỡng làm tròn và giảm cước đã thu

Vận đơn độc lập VD-BT-02 có một kiện, dịch vụ tiêu chuẩn. Bản đo ban đầu là 1,01 kg, 20 × 10 × 10 cm; cước ban đầu tính đúng BG-A-01 đã được người gửi trả đủ. Bản kiểm tra mới xác minh khối lượng đúng là 1,00 kg, kích thước không đổi; đây là sửa sai số đo, không thay bao bì. Người có thẩm quyền đã duyệt giảm cước và người gửi chọn nhận hoàn tiền, nhưng chưa có giao dịch hoàn.

Yêu cầu đầu ra: lập bảng trọng lượng quy đổi, trọng lượng tính cước và cước trước/sau; tính khoản giảm, số phải hoàn; ghi các dòng cước và trạng thái tiền ngay sau duyệt, rồi nêu bằng chứng cần có để chuyển sang đã hoàn. Không tự làm tròn 1,01 thành 1,0 ở bước trung gian.

### Bài 3. Số đo đến muộn, gửi trùng và tiền thực thu ngoại tuyến

Vận đơn độc lập VD-BT-03 có một kiện, chưa thay bao bì. Nhật ký của trạm CAN-03 gồm các dòng sau; mỗi dòng có cùng mã sự kiện khi gửi lại phải giữ nguyên nội dung:

| Sự kiện | Bản đo | Thời điểm thực hiện | Thời điểm nhận | Nội dung |
|---|---|---|---|---|
| EV-32 | DO-32 | 09:00 | 09:05 | Tính cước 2 kg; điểm kiểm tra sau đã xác minh, thay DO-31 |
| EV-31 | DO-31 | 08:30 | 09:10 | Tính cước 1,5 kg; số đo ở điểm bàn giao trước |
| EV-32 gửi lại | DO-32 | 09:00 | 09:12 | Giống hoàn toàn EV-32 nhận lúc 09:05 |

Sau xác minh DO-32, cước tiêu chuẩn phiên bản 3 là 30.000đ đã được duyệt và áp dụng hợp lệ. Thiết bị thu tiền tại kho mất kết nối, vẫn dùng bảng kê phiên bản 2 ghi 26.000đ. Biên nhận TC-BT-03 và xác nhận của người gửi chứng minh đã trả 26.000đ; sự kiện thu chỉ được đồng bộ lúc 09:15. Không có khoản thu khác; người gửi chịu toàn bộ cước.

Yêu cầu đầu ra: xác định số sự kiện đo khác nhau và số lần gửi lại; chọn bản đo/cước hiệu lực sau 09:15 với lý do; tính số còn thu. Viết ba quy tắc xử lý tương ứng bản cũ đến muộn, EV-32 gửi lại và biên nhận dùng bản kê cũ. Nêu người/bộ phận nhận xử lý số còn thu, không tự sửa biên nhận thành giá phiên bản 3.

### Bài 4. Thiết kế nghiệm thu giao một phần và lệch COD

Đơn DH-BT-04 có vận đơn VD-BT-04 gồm K-X, K-Y. Chỉ dẫn hợp lệ cho phép giao từng phần và phân bổ COD K-X 300.000đ, K-Y 200.000đ. Người gửi trả cước gốc 60.000đ đã thanh toán đủ. K-Y còn ở kho, điều vận xác nhận chặng còn đổi dịch vụ được; phương án chỉ cho K-Y tăng 8.000đ đã được người gửi chấp thuận, duyệt và áp dụng, kho xác nhận nhận chỉ dẫn mới. Không điều chỉnh K-X.

Lần giao LG-BT-01 chỉ giao K-X; POD-X và biên nhận COD-X xác nhận người nhận nhận K-X và trả 300.000đ tiền hàng, không trả cước. Bảng kê BK-BT-04 ghi phải nộp 300.000đ, chứng từ nộp tiền chỉ xác nhận 290.000đ. K-Y chưa giao, chưa thu COD. Chưa có kết luận nguyên nhân thiếu nộp và không có quyền bù trừ.

Yêu cầu đầu ra: lập bảng kết quả theo kiện, trạng thái vận đơn, cước hiện hành và số người gửi còn trả, COD đã thu/chưa thu/đã nộp/chênh lệch. Viết ít nhất bốn tiêu chí Cho trước–Khi–Thì kiểm tra đúng phạm vi đổi dịch vụ, giao một phần, đúng người trả cước và lệch COD. Nêu chứng từ cần giữ và cách xử lý nếu K-Y sau đó có quyết định hoàn hợp lệ mà chưa thu COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

#### Bài 1

1. Khối lượng quy đổi ban đầu là 0,8 kg; khối lượng tính cước ban đầu 1 kg, cước 22.000đ. Bản đo mới có khối lượng quy đổi 2,4 kg; lớn hơn 1,1 kg thực cân và làm tròn lên 2,5 kg. Cước tiêu chuẩn mới = 22.000 + 3 × 4.000 = 34.000đ. Cước nhanh cuối cùng = 32.000 + 3 × 6.000 = 50.000đ.
2. So với 22.000đ hiện hành ban đầu, phương án cuối cùng tăng 28.000đ. Chỉ ghi khoản tăng này nếu chưa có bước tăng nào khác được áp dụng, không ghi thêm cả hai chênh lệch giải thích vào số phải thu.
3. Bước cân lại tăng 12.000đ đã thu, tổng tiền đã thu lúc đó là 34.000đ. Bước đổi nhanh tăng tiếp 16.000đ, không phải 28.000đ. Hai bước có tổng tăng 28.000đ nhưng chỉ còn thu 16.000đ tại thời điểm đổi dịch vụ.
4. Cần mã thiết bị, mã sự kiện, mã lần đo, mã kiện, thời điểm thực hiện và nhận, kết quả số đo cùng tham chiếu bằng chứng. Cùng mã sự kiện gửi lại được nhận biết là cùng một nghiệp vụ; một lần cân lại thật phải có định danh mới và lý do, không chỉ một thời điểm nhận mới.
5. Hủy phần đề xuất đổi nhanh chưa áp dụng, giữ quyết định cân lại hợp lệ. Cước tiêu chuẩn sau cân lại vẫn là 34.000đ; số còn thu phụ thuộc khoản thực tế đã thu. Không quay lại 22.000đ chỉ vì khách không đổi nhanh nữa.

#### Bài 2

| Kết quả | Trước | Sau |
|---|---:|---:|
| Khối lượng quy đổi | 0,4 kg | 0,4 kg |
| Khối lượng cơ sở | 1,01 kg | 1,00 kg |
| Khối lượng tính cước | 1,5 kg | 1,0 kg |
| Cước tiêu chuẩn | 26.000đ | 22.000đ |

Giảm 4.000đ vì số đo đi qua ranh giới một bậc 0,5 kg. Khi mới duyệt mà chưa áp dụng, lưu phương án −4.000đ, chưa đổi sổ cước. Sau áp dụng, giữ dòng gốc 26.000đ và thêm dòng −4.000đ có liên kết; đã thu 26.000đ, cước hiện hành 22.000đ nên phải hoàn 4.000đ, trạng thái chờ hoàn. Chỉ chuyển đã hoàn khi giao dịch hoàn 4.000đ cho đúng người gửi được xác nhận và liên kết với phiếu giảm; quyết định duyệt không thay bằng chứng tiền đã ra.

#### Bài 3

Có hai sự kiện đo khác nhau EV-31, EV-32 và một lần gửi lại EV-32. DO-32 vẫn hiệu lực, cước phiên bản 3 vẫn 30.000đ, vì điểm kiểm tra sau đã xác minh và có quan hệ thay DO-31; thời điểm nhận muộn của DO-31 không đảo quan hệ đó. Tiền đã thu là 26.000đ, số còn thu người gửi là 4.000đ, không phải một khoản COD hay một lần cân mới.

- Với EV-31: giữ lịch sử cả thời điểm gốc và nhận, không tự thay DO-32 hoặc sinh điều chỉnh giảm; nếu có khiếu nại thì giao kho kiểm tra căn cứ thay thế.
- Với EV-32 gửi lại: nhận diện khóa CAN-03/EV-32 và nội dung giống nhau, trả lại kết quả, không thêm bản đo hay dòng áp dụng tiền; khác nội dung với cùng khóa phải thành ngoại lệ dữ liệu, không âm thầm ghi đè.
- Với TC-BT-03: ghi thực thu 26.000đ cùng bảng kê phiên bản 2, không sửa thành 30.000đ. Bộ phận thu cước/đối soát nhận ngoại lệ 4.000đ và bàn giao yêu cầu thu bổ sung cho người có trách nhiệm sau khi xác nhận bản kê mới. Biên nhận cũ và việc không nhận được bản kê mới giúp phân biệt thiếu thu với lỗi ghi nhận.

#### Bài 4

| Đối tượng | Kết quả đúng |
|---|---|
| K-X / LG-BT-01 | Đã giao, POD-X xác nhận; COD đã thu 300.000đ; không thay dịch vụ hoặc cước của kiện này |
| K-Y | Còn ở kho, dịch vụ mới có hiệu lực theo phương án riêng; COD 200.000đ chưa thu |
| VD-BT-04 | Giao một phần, không phải đã giao toàn bộ; không tạo vận đơn hoặc lần thu mới vì POD của K-X |
| Cước | Hiện hành 68.000đ = 60.000 + 8.000; đã thu người gửi 60.000đ, còn thu người gửi 8.000đ |
| COD | Đã thu 300.000đ; chưa thu 200.000đ; đã nộp 290.000đ; thiếu nộp đang xác minh 10.000đ |

Bốn tiêu chí nghiệm thu mẫu:

1. **Cho trước** chỉ K-Y đủ điều kiện đổi dịch vụ và phương án +8.000đ đã có hiệu lực, **khi** cập nhật chỉ dẫn kho, **thì** giữ K-X không đổi, cước vận đơn 68.000đ và truy được xác nhận bàn giao cho K-Y.
2. **Cho trước** POD-X chỉ xác nhận K-X trong LG-BT-01, **khi** chốt kết quả lần giao, **thì** chỉ K-X đã giao, K-Y chưa giao và vận đơn giao một phần; không ghi COD K-Y là đã thu.
3. **Cho trước** người gửi chịu +8.000đ, **khi** lập khoản thu cho người nhận K-X, **thì** chỉ thu COD 300.000đ, không nâng thành 308.000đ hay khấu trừ 8.000đ khỏi tiền hàng.
4. **Cho trước** COD-X chứng minh đã thu 300.000đ và chứng từ nộp chỉ có 290.000đ, **khi** đối soát BK-BT-04, **thì** mở chênh lệch 10.000đ cho bộ phận đối soát xác minh, giữ +8.000đ cước độc lập và không kết luận trách nhiệm khi chưa đủ căn cứ.

Giữ phương án/chấp thuận +8.000đ, xác nhận kho, POD-X, COD-X, bảng kê và chứng từ nộp, tất cả gắn đúng kiện và lần giao. Nếu K-Y được hoàn hợp lệ khi chưa thu tiền hàng, kết thúc nghĩa vụ thu COD 200.000đ theo quyết định hoàn và giữ dấu vết chưa thu, không giả lập một khoản đã thu/đã hoàn. Cước hoàn nếu có cần quy tắc riêng; không tự suy ra hay cộng vào số bài đã cho.

</details>

## Câu hỏi tự kiểm tra

1. Điều gì phân biệt một số đo mới được ghi nhận với một số đo đã được chọn làm căn cứ cước?
2. Vì sao chênh lệch cước và số dư phải thanh toán phải là hai giá trị riêng?
3. POD có mặc nhiên thay thế bằng chứng chấp thuận tăng cước hoặc bằng chứng thu tiền không?
4. Duyệt nội bộ và chấp thuận của bên trả tiền bảo vệ hai quyết định nào khác nhau?
5. Nếu dòng cước đã ghi nhưng kho chưa xác nhận đổi chuyến, có thể báo đổi dịch vụ hoàn tất không? Cần nhìn thấy điều gì để tiếp tục xử lý?
6. Vì sao vẫn cần lưu bản cân đã xác minh khi chênh lệch tiền bằng 0?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ghi nhận chỉ xác nhận dữ liệu đã đến từ một nguồn; chọn làm căn cứ còn cần kiểm tra đúng kiện, đơn vị, phiên bản đóng gói, bằng chứng và quan hệ với bản đo trước. Vì vậy bản đến sau hoặc có cân nặng lớn hơn không tự có hiệu lực.
2. Chênh lệch so cước đích với cước hiện hành trước điều chỉnh; số dư so nghĩa vụ hiện hành với tiền thực thu/hoàn và khoản bù trừ hợp lệ. Tách hai giá trị tránh bỏ nợ cũ hoặc thu lại tiền đã trả.
3. Không. POD chứng minh kết quả giao theo kiện/lần giao; chấp thuận phải nêu đúng nội dung tiền và người có quyền, còn thu tiền cần giao dịch thực tế. Một chứng từ chỉ có thể phục vụ nhiều mục đích nếu từng nội dung và quyền xác nhận được ghi rõ theo quy trình hợp lệ.
4. Duyệt nội bộ xác nhận doanh nghiệp cho phép phương án, còn chấp thuận bên trả xác nhận nội dung họ chịu theo thỏa thuận. Nếu hợp đồng cho tự điều chỉnh, lưu căn cứ đó và thông báo theo thỏa thuận thay vì tạo một chấp thuận giả.
5. Không. Phải thấy hồ sơ đang chờ xử lý, dòng cước nào đã ghi, chỉ dẫn nào chưa được kho/điều vận xác nhận và ai chịu trách nhiệm khắc phục hoặc đảo điều chỉnh theo quyết định hợp lệ. Cách này tránh báo đã chuyển nhanh trong khi kiện vẫn theo chuyến tiêu chuẩn.
6. Bản đo giải thích vì sao cước không đổi do cùng bậc và làm căn cứ cho bước bàn giao hoặc khiếu nại sau này. Chênh lệch 0 không xóa giá trị của chứng cứ, nhưng cũng không phải một khoản tiền mới được thu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điều chỉnh chỉ ra đơn, vận đơn, kiện, phiên bản đóng gói và chặng chịu tác động; kiện ngoài phạm vi giữ nguyên cước.
- [ ] Số đo có đơn vị, thời điểm thực hiện/nhận, trạm đo và chứng cứ khớp đúng kiện; thiếu căn cứ không được áp dụng cước mới.
- [ ] Tính lại được khối lượng quy đổi, bước làm tròn, mức tối thiểu và cước đích bằng đúng phiên bản giá đã chốt.
- [ ] Bộ kiểm thử phân biệt 1,00 kg với 1,01 kg, dữ liệu sai đơn vị và số đo khác nhưng cùng bậc cước.
- [ ] Đổi dịch vụ có phạm vi chặng, điểm hết khả năng đổi và xác nhận kho/điều vận; màn hình không báo hoàn tất nếu chỉ dẫn vận hành chưa được xác nhận.
- [ ] Người trả và căn cứ duyệt/chấp thuận được lưu đúng nội dung; phương án có đầu vào bị thay thế phải được kiểm tra lại trước áp dụng.
- [ ] Gửi lại cùng sự kiện không thêm lần cân hay dòng áp dụng tiền; bản đo đến muộn không tự thay bản hiệu lực.
- [ ] Bản gốc, dòng tăng/giảm, số đã thu và số còn thu/hoàn truy vết được; không ghi đã hoàn khi mới duyệt khoản giảm.
- [ ] Thiết bị ngoại tuyến lưu đúng phiên bản bảng kê và số thực thu; có người nhận xử lý chênh lệch khi đồng bộ.
- [ ] POD chỉ cập nhật kiện/lần giao được xác nhận; giao một phần không làm toàn vận đơn thành đã giao hoặc toàn COD thành đã thu.
- [ ] COD có phân bổ được phép, tiền thực thu và tiền đã nộp riêng; lệch COD mở ngoại lệ, không tự bù vào cước hay kết luận trách nhiệm.
- [ ] Quyền xem/sửa theo công việc; người giao chỉ nhận dữ liệu cần thu và thực hiện, không được sửa cước đã áp dụng hoặc xem hồ sơ thanh toán ngoài phạm vi.

## 13. Những dấu hiệu yêu cầu còn thiếu

Một đặc tả điều chỉnh cước chưa đủ dùng nếu chỉ nói “lấy cân mới tính lại tiền”. Cần dừng để làm rõ khi chưa biết người trả chênh lệch, không xác định được số đo thuộc kiện nào, chưa chốt làm tròn theo kiện hay vận đơn, hoặc giá mới chỉ tồn tại trên máy chủ nhưng người thu tiền vẫn giữ bản kê cũ.

Các điểm kiểm tra cuối cùng cho người phân tích nghiệp vụ logistics:

- Mỗi khoản tăng hoặc giảm có thể lần ngược đến bản đo hay yêu cầu đổi dịch vụ cụ thể không?
- Cước đích đã tính trên cùng một bộ đầu vào hiệu lực, thay vì cộng các chênh lệch không cùng nền chưa?
- Kho và giao nhận có biết phải làm khác điều gì sau điều chỉnh, từ đổi chuyến đến cập nhật khoản cần thu không?
- Người trả đã được xác định đúng, và cước có được tách khỏi tiền hàng COD không?
- Giao một phần, quét trùng, cập nhật muộn và ngoại tuyến có giữ được sự thật hàng hóa và tiền thực thu không?
- Có thể giải thích tổng cước hiện hành, số đã thu và số còn phải thu hoặc hoàn mà không sửa đè lịch sử không?

Một luồng điều chỉnh tốt cho phép thay đổi giá khi có căn cứ, đồng thời giữ nguyên khả năng kiểm tra trách nhiệm qua từng lần bàn giao. Mục tiêu nghiệm thu là cước đúng, hàng được xử lý theo đúng dịch vụ đã có hiệu lực và tiền được đối soát đến đúng nghĩa vụ, không chỉ là màn hình hiển thị một tổng tiền mới.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và cách kiểm tra yêu cầu. Hệ số 5.000, giá BG-A-01, bước làm tròn và luồng phê duyệt trong bài vẫn là giả định học tập, không phải quy tắc áp dụng chung của các hãng hay của GS1.

1. [UPS Việt Nam – Cách tránh hiệu chỉnh phí vận chuyển](https://www.ups.com/vn/vi/support/shipping-support/shipping-dimensions-weight/avoid-additional-shipping-fees)
   Tra cứu các sai lệch trọng lượng, kích thước và khai báo gây hiệu chỉnh cước để xác định dữ liệu cần kiểm tra trước khi gửi hàng.
2. [FedEx – Dimensional Weight Calculator](https://page.message.fedex.com/weight_calculator)
   Tra cứu cách đối chiếu trọng lượng quy đổi và việc kiểm tra lại cân đo; kết quả tính phí chính thức cần đối chiếu hướng dẫn dịch vụ và hợp đồng tương ứng.
3. [FedEx – How much does a shipment cost?](https://www.fedex.com/en-vi/customer-support/faq/sending/booking-shipment/fedex-shipping-costs.html)
   Tra cứu các đầu vào ảnh hưởng giá gồm trọng lượng, kích thước, tuyến và dịch vụ đã chọn, cùng khả năng điều chỉnh hóa đơn khi thông tin ban đầu sai.
4. [GS1 – EPCIS and CBV Linked Data Model](https://ref.gs1.org/epcis/)
   Tra cứu ngữ nghĩa sự kiện truy xuất hàng hóa, thời gian, vị trí và bối cảnh nghiệp vụ để tổ chức bằng chứng cân đo/bàn giao; tài liệu không quy định biểu cước hay nghĩa vụ COD trong bài.
