# Kết quả từng phần khi một chỉ định có nhiều thành phần

> **Trọng tâm bài học:** Theo dõi kết quả từng phần bằng tập thành phần kỳ vọng có phiên bản, các trục trạng thái độc lập và ảnh chụp tổng hợp truy vết được. **Nguyên tắc cốt lõi:** Quyền tổng hợp không thay thẩm quyền nguồn, quyền nhìn thấy không thay mẫu số gốc và tiến độ kết quả không thay chứng từ tài chính.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thành phần kỳ vọng, phiên bản thành phần, bản tổng hợp và bản hiển thị theo người nhận trong cùng một chỉ định.
2. Tính riêng số thành phần đã nhận hợp lệ, đã xác nhận và đã phát hành theo đúng phiên bản phạm vi, không đếm lặp thông điệp hoặc phiên bản.
3. Thiết kế ảnh chụp tổng hợp có tham chiếu phiên bản, bằng chứng thẩm quyền, mốc chốt và mốc phát hành tách biệt.
4. Xử lý nhánh hủy, dữ liệu đến muộn, thu hồi và sửa phiên bản mà không xóa lịch sử hoặc tự nâng trạng thái nguồn.
5. Kiểm chứng quyền trên nội dung lẫn siêu dữ liệu và đối soát phí, thực thu, hoàn, công nợ độc lập với tỷ lệ phát hành.

## 1. Phạm vi: tổng hợp đúng dữ liệu, không suy diễn nội dung

Một chỉ định có thể cần nhiều thành phần kết quả. Các thành phần không nhất thiết đến cùng lúc, cùng nguồn, cùng trạng thái hay cùng phạm vi được phép hiển thị. Hệ thống vận hành cần trả lời được bốn câu hỏi khác nhau:

1. Đang chờ những thành phần nào của đúng phạm vi đã được phê duyệt?
2. Thành phần nào đã nhận, đã được người có thẩm quyền xác nhận và đã được phát hành?
3. Bản tổng hợp này sử dụng chính xác những phiên bản nào, tại thời điểm nào?
4. Người đang xem được biết những gì và còn công việc hành chính nào chưa khép lại?

Bài học thuộc **Quản lý kết quả** của miền **BUSINESS_DOMAIN_HEALTHCARE**, trong chuỗi vận hành hồ sơ, lịch, lượt, chỉ định, kết quả và viện phí/bảo hiểm. Kiến thức BA nền tảng nằm trong BUSINESS_ANALYSIS; ở đây tập trung vào ý nghĩa nghiệp vụ của việc tổng hợp kết quả từng phần, trách nhiệm và chứng cứ vận hành.

**Toàn bộ mã, hồ sơ, nguồn và khoản tiền trong bài đều giả lập.** Các mã `TP-A`, `TP-B`, `TP-C`, `TP-D` chỉ là thành phần bản ghi; chuỗi `TOKEN-A1` chỉ là nội dung thay thế không mang ý nghĩa chuyên môn. Bài không sử dụng trị số hoặc ngưỡng lâm sàng, không mô tả vật liệu, tác nhân hay kỹ thuật xét nghiệm, không diễn giải kết quả và không hướng dẫn chẩn đoán hoặc điều trị. Hệ thống tổng hợp chỉ kiểm tra quan hệ, phiên bản, thẩm quyền, trạng thái và quyền hiển thị đã được nguồn có trách nhiệm cung cấp.

Vấn đề cần tránh không chỉ là hiển thị thiếu một dòng. Một nhãn “đã có kết quả” không rõ phạm vi có thể khiến bộ phận vận hành tưởng đã hoàn tất công việc, đóng lượt quá sớm, ngừng theo dõi phần còn thiếu hoặc đưa một bản không đúng quyền cho người nhận. Ngược lại, chờ đủ mọi phần rồi mới cho thấy bất cứ thông tin nào có thể che khuất những phần đã được phép phát hành. Thiết kế tốt phải biểu diễn được trạng thái ở giữa, thay vì ép mọi thứ vào hai ô “có” và “chưa có”.

## 2. Phân biệt các đối tượng trước khi đếm

| Đối tượng | Vai trò trong vận hành | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh giả lập `HS-041` | Neo nhận dạng đã được xác minh cho ca học tập | Một lịch hẹn hoặc một khoản phải thu |
| Lịch hẹn `LH-041` | Kế hoạch phục vụ và thông tin hẹn | Bằng chứng đã thực hiện hoặc có kết quả |
| Lượt `LUOT-041` | Ngữ cảnh hoạt động của lần phục vụ | Một chỉ định duy nhất hoặc một phiếu kết quả |
| Chỉ định `CD-041` | Yêu cầu nghiệp vụ có phạm vi và chủ thể chịu trách nhiệm | Bản tổng hợp kết quả |
| Lần thực hiện `TH-041-1` | Lần thực hiện gắn với chỉ định, nếu đơn vị có theo dõi đối tượng này | Phiên bản của một thành phần |
| Thành phần kỳ vọng | Một đơn vị cần theo dõi để xác định đã đủ phạm vi hay chưa | Một thông điệp nhận được hoặc một dòng phí |
| Phiên bản thành phần | Một trạng thái nội dung cụ thể của thành phần do nguồn phát hành | Một thành phần mới để cộng thêm vào mẫu số |
| Bản tổng hợp | Ảnh chụp có kiểm soát của tập thành phần và phiên bản được chọn | Nguồn tự tạo hoặc tự phê duyệt nội dung thành phần |
| Bản hiển thị theo người nhận | Phần thông tin được phép giao cho một đối tượng ở một mục đích cụ thể | Toàn bộ bản tổng hợp có thẩm quyền |
| Sổ tài chính | Phí, trách nhiệm chi trả, thực thu, hoàn và công nợ | Tiến độ nhận hoặc phát hành kết quả |

Một chỉ định có bốn thành phần không có nghĩa là phải có bốn tệp. Một tệp có thể chứa nhiều thành phần; một thành phần có thể có nhiều phiên bản hoặc nhiều cách trình bày. Hai thông điệp giống nhau chuyển lại qua đường tích hợp cũng không tạo thành hai thành phần.

Đơn vị đếm phải được quy định trước. Trong bài này, đơn vị đếm là **mã thành phần nghiệp vụ trong tập kỳ vọng có phiên bản**, không phải số tệp, số thông điệp, số dòng màn hình hoặc số khoản phí. Nếu quy trình thực tế phân rã theo một cấu trúc khác, chủ sở hữu nghiệp vụ phải phê duyệt cấu trúc đó; bộ phận tổng hợp không tự suy ra từ dữ liệu tình cờ nhận được.

## 3. Tập kỳ vọng là gốc của mẫu số

### 3.1. Đếm dựa trên cái phải có, không chỉ cái đã có

Nếu chỉ đếm các bản ghi đã nhận, hệ thống có thể hiển thị “3/3 hoàn tất” dù chỉ định thực sự yêu cầu bốn thành phần. Vì vậy, trước khi theo dõi kết quả cần có một tập kỳ vọng được xác lập và có người chịu trách nhiệm.

Ví dụ phạm vi ban đầu:

```text
CHỈ ĐỊNH: CD-041
PHIÊN BẢN PHẠM VI: E1
THÀNH PHẦN BẮT BUỘC: TP-A, TP-B, TP-C, TP-D
NGUỒN CHỊU TRÁCH NHIỆM:
  TP-A -> NGUON-X
  TP-B -> NGUON-X
  TP-C -> NGUON-Y
  TP-D -> NGUON-Z
THẨM QUYỀN PHÊ DUYỆT PHẠM VI: VAI-TRO-PV
BẰNG CHỨNG PHẠM VI: PD-PV-041-1
MẪU SỐ THEO E1: 4 thành phần
```

Việc `TP-C` chưa có bản ghi không làm nó biến mất khỏi `E1`. Việc `TP-B` bị hạn chế quyền xem cũng không làm mẫu số của phạm vi gốc giảm xuống. Một bản ghi từ `NGUON-Y` có mã lạ `TP-Q` không tự động được thêm vào phạm vi chỉ vì đã nhận được.

### 3.2. Những thông tin cần gắn với tập kỳ vọng

Tối thiểu cần biết chỉ định nào, phiên bản phạm vi nào, danh sách thành phần, thành phần bắt buộc hay tùy chọn, nguồn phụ trách, căn cứ phê duyệt và thời điểm hiệu lực. Nếu có nhóm thay thế hoặc điều kiện áp dụng, phải mô tả rõ cách nhóm đó đóng góp vào điều kiện hoàn tất. Không sử dụng quy tắc ngầm kiểu “có phần nào thì tính phần đó”.

Trong ví dụ chính, cả bốn thành phần đều bắt buộc để tránh trộn nhiều loại mẫu số. Với thành phần tùy chọn, hệ thống phải phân biệt rõ “không thuộc yêu cầu hiện hành” với “thuộc yêu cầu nhưng đang thiếu”. Không đặt tên phần tùy chọn là “đã hoàn thành” chỉ vì không cần thực hiện.

### 3.3. Thay đổi phạm vi không được xóa lịch sử

Nếu có quyết định hợp lệ bỏ `TP-D`, tạo phạm vi `E2` có liên kết tới `E1`, lý do và người phê duyệt. Lịch sử phải vẫn trả lời được rằng yêu cầu gốc có bốn thành phần, trong đó một thành phần được hủy theo quyết định nào.

Có thể cùng tồn tại hai góc nhìn hợp lệ:

- Theo `E1`: ba thành phần đã phát hành, một thành phần đã hủy có phê duyệt; không gọi cả bốn là “đã có kết quả”.
- Theo phạm vi hoạt động `E2`: ba trên ba thành phần còn hiệu lực đã phát hành, kèm chỉ báo phạm vi đã thay đổi nếu người xem được phép biết.

Đây không phải hai con số mâu thuẫn nếu chúng có nhãn và căn cứ rõ ràng. Sai sót xảy ra khi âm thầm thay `4` bằng `3`, rồi trình bày như thể chỉ định ban đầu vốn chỉ có ba thành phần.

## 4. Trạng thái thành phần phải tách thành các trục

Một trường duy nhất như `completed=true` không cho biết dữ liệu đã đến chưa, ai đã xác nhận, hay có được giao cho người nhận này không. Trong mô hình học tập này, cần ít nhất các trục sau:

| Trục | Ví dụ trạng thái nội bộ | Câu hỏi được trả lời |
|---|---|---|
| Tiếp nhận | Chưa nhận; đã nhận; cách ly chờ đối soát | Đã có bản ghi hợp lệ gắn đúng thành phần chưa? |
| Xác nhận tại nguồn | Chưa xác nhận; đã xác nhận; nguồn rút xác nhận | Nguồn có thẩm quyền chịu trách nhiệm cho phiên bản nào? |
| Phát hành | Chưa phát hành; đã phát hành; đã thu hồi | Phiên bản nào được phép đưa vào luồng phân phối? |
| Hiệu lực phiên bản | Hiện hành; bị thay thế; bị thu hồi; đang tranh chấp | Bản nào được dùng cho góc nhìn hiện tại? |
| Hiển thị cho người nhận | Được xem; không được xem; cần xác minh quyền | Đối tượng cụ thể được nhận thông tin gì? |
| Xử lý yêu cầu | Đang chờ; có kết quả; hủy có phê duyệt; ngoại lệ chưa giải quyết | Công việc còn tồn đọng vì nguyên nhân nào? |

Đây là từ vựng nội bộ để học và thiết kế nghiệp vụ, **không phải danh sách mã chuẩn FHIR**. Đơn vị triển khai phải có bảng định nghĩa và ánh xạ được phê duyệt nếu cần trao đổi theo chuẩn.

Một thành phần có thể đã được xác nhận tại nguồn nhưng chưa phát hành vì còn một bước phân phối được quy định. Nó cũng có thể đã phát hành nhưng người dùng hiện tại không được phép xem. Trong hai trường hợp đó, không nên hiển thị chung là “chưa có dữ liệu”.

Ngược lại, việc đã nhận một tệp hoặc đã xác thực chữ ký truyền nhận chỉ chứng minh điều đã được kiểm tra. Nó không tự chứng minh rằng đúng người có thẩm quyền đã xác nhận nội dung, rằng phiên bản còn hiệu lực, hay rằng người nhận được quyền truy cập.

### 4.1. Không biến thiếu thành phần thành lỗi toàn bộ một cách máy móc

Khi `TP-A` đủ điều kiện phát hành còn `TP-C` chưa nhận, chính sách có thể cho phép tạo bản tổng hợp từng phần chỉ chứa `TP-A`. Điều kiện là bản đó phải nêu rõ phạm vi, thời điểm và giới hạn; không được gắn nhãn hàm ý đã đủ mọi thành phần.

Một thành phần chưa sẵn sàng cũng không nhất thiết khiến mọi phần khác mất hiệu lực. Cơ chế giữ toàn bộ hay phát hành từng phần phải được người có trách nhiệm quyết định theo quy trình thực tế. Hệ thống không tự đưa ra quyết định thay cho thẩm quyền nguồn hoặc chủ sở hữu chính sách phát hành.

### 4.2. Không tự nâng trạng thái của nguồn

Vai trò tổng hợp có thể kiểm tra tính đầy đủ của chứng cứ và đánh dấu “chưa đủ điều kiện tổng hợp”. Vai trò này không được tự đổi một bản nguồn từ “chưa xác nhận” sang “đã xác nhận”, tự bỏ cờ thu hồi hay tự ký thay người chịu trách nhiệm.

Nếu nguồn X xác nhận `TP-A` nhưng không có thẩm quyền đối với `TP-C`, xác nhận của nguồn X không bao phủ `TP-C`. Một người có quyền phát hành bản tổng hợp cũng không mặc nhiên có quyền xác nhận nội dung của tất cả thành phần.

## 5. Đếm tiến độ bằng nhiều chỉ số có nhãn

Với tập `E1` gồm bốn thành phần bắt buộc, định nghĩa cho ví dụ như sau:

- **Đã nhận hợp lệ:** có ít nhất một bản ghi đã qua kiểm tra liên kết và nguồn; không đếm bản đang cách ly.
- **Đã được nguồn xác nhận hiện hành:** phiên bản đang được coi là hiện hành có xác nhận hợp lệ của thẩm quyền phù hợp.
- **Đã phát hành hiện hành:** phiên bản hiện hành đã được phép phát hành và chưa bị thu hồi.
- **Đã xử lý hết yêu cầu:** mỗi thành phần có một kết cục vận hành hợp lệ theo chính sách, ví dụ đã phát hành hoặc hủy có phê duyệt; chỉ số này không đồng nghĩa với đủ kết quả.

Mỗi tử số đếm **mã thành phần khác nhau**, không đếm số lần nhận hay số phiên bản. Các chỉ số đều ghi rõ phạm vi `E1`, mẫu số `4`, thời điểm chốt và chính sách tính. Một phiên bản nháp mới chưa thay thế bản hiện hành theo chính sách không tự làm mất xác nhận đang có; việc nguồn thu hồi bản hiện hành lại là một sự kiện khác phải được xử lý rõ.

Tại một thời điểm, hệ thống có thể ghi:

| Thành phần | Tiếp nhận | Xác nhận phiên bản hiện hành | Phát hành hiện hành |
|---|---|---|---|
| `TP-A` | Đã nhận `A-v1` | Hợp lệ | Đã phát hành |
| `TP-B` | Đã nhận `B-v1` | Hợp lệ | Chưa phát hành |
| `TP-C` | Chưa nhận | Chưa có | Chưa có |
| `TP-D` | Đã nhận `D-v1` | Chưa đủ xác nhận | Chưa phát hành |

Kết luận đúng là: **đã nhận 3/4; đã được nguồn xác nhận 2/4; đã phát hành 1/4 theo `E1`**. Không nên rút gọn thành “hoàn thành 75%”, vì con số đó không nói đang đo tiếp nhận, xác nhận hay phát hành.

Số liệu toàn chỉ định chỉ nên xuất hiện cho vai trò được phép xem số liệu đó. Với người nhận hạn chế, một thông báo như “bản hiển thị theo phạm vi được cấp, không xác nhận toàn bộ chỉ định” có thể phù hợp hơn. Không đưa mẫu số ra ngoài chỉ để làm giao diện có vẻ minh bạch nếu chính mẫu số cũng tiết lộ thông tin không được phép.

## 6. Bản tổng hợp là một ảnh chụp có phiên bản

### 6.1. Chọn chính xác bản nào, không trỏ vào “mới nhất” mơ hồ

Một bản tổng hợp được phát hành cần lưu ít nhất:

- Định danh bản tổng hợp và phiên bản của chính nó.
- Chỉ định, hồ sơ, lượt và lần thực hiện liên quan theo mô hình của đơn vị.
- Phiên bản tập kỳ vọng dùng làm căn cứ.
- Danh sách cặp **thành phần + phiên bản nguồn cụ thể** đã được đưa vào.
- Những phần đang chờ hoặc có kết cục khác, trong phạm vi được phép ghi nhận.
- Thời điểm chốt dữ liệu và thời điểm phát hành; hai thời điểm có thể khác nhau.
- Chính sách tổng hợp, chính sách phân phối và người phê duyệt phù hợp.
- Liên kết tới bằng chứng nguồn, xác nhận và quan hệ thay thế/thu hồi nếu có.

Ví dụ một bản tổng hợp nội bộ, không phải bản tin FHIR:

```text
BẢN TỔNG HỢP: TH-KQ-041 / R1
CHỈ ĐỊNH: CD-041
PHẠM VI: E1
TRẠNG THÁI NỘI BỘ: TỪNG PHẦN
CHỐT DỮ LIỆU: MỐC M1
THÀNH PHẦN ĐƯỢC ĐƯA VÀO:
  TP-A / A-v1 / NGUON-X / XAC-NHAN-X-01
CÒN THEO DÕI:
  TP-B: đã xác nhận, chưa phát hành
  TP-C: chưa nhận
  TP-D: chờ xác nhận có thẩm quyền
THẨM QUYỀN PHÁT HÀNH TỔNG HỢP: VAI-TRO-TH
CHÍNH SÁCH TỔNG HỢP: CS-TH-1
```

Bản `R1` không chứa một tham chiếu động kiểu “lấy phiên bản mới nhất của A bất cứ lúc nào”. Nếu sau này `A-v2` được phát hành, người kiểm tra lịch sử vẫn cần tái hiện chính xác nội dung và căn cứ của `R1` tại lúc nó được phát hành.

### 6.2. Nội dung nguồn thay đổi và quyền xem thay đổi là hai việc khác

Nếu chỉ thay đổi quyền người xem, không sửa ngược lịch sử nội dung của bản tổng hợp đã phát hành. Ghi sự kiện chính sách phân phối, thu hồi quyền truy cập hoặc tạo bản hiển thị phù hợp. Nếu nội dung nguồn được sửa, tạo quan hệ phiên bản và bản tổng hợp mới theo quy trình.

Việc lưu được ảnh chụp lịch sử không có nghĩa là mọi người tiếp tục được đọc nó mãi mãi. Khi truy cập lại bản cũ, hệ thống vẫn phải đánh giá quyền hiện tại và hạn chế áp dụng. Lưu vết không phải lý do để vượt qua kiểm soát truy cập.

### 6.3. Bản từng phần có giới hạn rõ ràng

Nhãn của một bản từng phần nên giúp người nhận được phép hiểu: đây là thông tin chốt tại mốc nào, phạm vi được đề cập là gì, bản nào thay thế nó nếu có, và kênh xử lý hành chính khi có thắc mắc. Không dùng lời cảnh báo mơ hồ thay cho danh sách trạng thái có cấu trúc; cũng không tự viết kết luận chuyên môn để “bù” cho phần còn thiếu.

Trong mô hình FHIR R4, `DiagnosticReport` phân biệt tài nguyên báo cáo với các bản ghi kết quả được tham chiếu; bộ mã trạng thái có các mức như `partial`, `preliminary` và `final` với ý nghĩa khác nhau. Điều này hỗ trợ tư duy không gộp mọi mức sẵn sàng vào một nhãn. Tuy nhiên, các trạng thái nội bộ trong bài không tự động ánh xạ một-một sang mã FHIR, và không thể chỉ dựa vào phép đếm để tự cấp trạng thái `final`. Cần kiểm tra định nghĩa và hồ sơ triển khai được thống nhất. Tham khảo [cấu trúc DiagnosticReport R4](https://hl7.org/fhir/R4/diagnosticreport.html) và [định nghĩa trạng thái DiagnosticReport R4](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html).

### 6.4. Luồng tổng hợp và các mốc cần tách

```mermaid
flowchart TD
    E["Phạm vi kỳ vọng đã duyệt và có phiên bản"] --> K["Đối chiếu hồ sơ, lượt, chỉ định và nguồn"]
    N["Bản ghi cùng bằng chứng từ nguồn"] --> K
    K --> D{"Liên kết và thẩm quyền hợp lệ?"}
    D -->|Không| Q["Cách ly, giao đầu mối đối soát và ghi sự kiện"]
    D -->|Có| V["Xác định phiên bản hiện hành và các trục trạng thái"]
    V --> P{"Chính sách cho phép phát hành phần này?"}
    P -->|Chưa| W["Giữ theo dõi phần còn mở và căn cứ chờ"]
    P -->|Có| S["Chốt ảnh chụp và phê duyệt bản tổng hợp mới"]
    S --> A["Kiểm tra quyền người nhận và siêu dữ liệu"]
    A --> G["Giao bản hiển thị được cấp quyền và ghi kết quả giao"]
    S --> H["Lưu nguồn gốc cùng các phiên bản đã dùng"]
    S -.-> F["Đối soát tài chính bằng chứng từ riêng"]
```

Sơ đồ là luồng dữ liệu hành chính, không phải quy trình tạo hay diễn giải nội dung chuyên môn. Nút “đã giao” chỉ đạt khi có bằng chứng giao tương ứng, không suy từ việc đã tạo ảnh chụp. Nhánh tài chính nét đứt biểu diễn nhu cầu đối chiếu, không phải lệnh thu, giảm phí hoặc hoàn tự động.

Mỗi sự kiện cần phân biệt **mốc hiệu lực tại nguồn**, **mốc hệ thống tiếp nhận**, **mốc chốt tập dữ liệu**, **mốc phê duyệt/phát hành tổng hợp** và **mốc giao nhận theo kênh**. Các mốc có thể khác nhau; bằng chứng nguồn quyết định quan hệ hiệu lực, còn mốc tiếp nhận giúp tái hiện hệ thống đã biết gì tại lúc chốt. Không ghi một mốc “hoàn tất” thay cho cả năm, và không suy thứ tự hiệu lực chỉ từ thứ tự thông điệp đến.

## 7. Phân công thẩm quyền: không có một nút duyệt thay cho mọi trách nhiệm

| Vai trò giả lập | Được chịu trách nhiệm | Không tự được làm |
|---|---|---|
| Chủ sở hữu phạm vi | Phê duyệt tập kỳ vọng và thay đổi phạm vi | Xác nhận thay nội dung từng nguồn |
| Đầu mối nguồn X/Y/Z | Chứng minh xuất xứ, cung cấp phiên bản và trạng thái từ nguồn phụ trách | Ghi đè thành phần của nguồn khác |
| Người xác nhận nguồn | Xác nhận phiên bản trong đúng thẩm quyền được giao | Mở rộng quyền xem cho mọi đối tượng |
| Điều phối tổng hợp | Đối chiếu đủ thành phần, phiên bản và chứng cứ; theo dõi phần còn thiếu | Tự xác nhận hoặc sửa nội dung nguồn |
| Thẩm quyền phát hành tổng hợp | Phê duyệt việc phát hành bản tổng hợp theo chính sách | Bỏ qua xác nhận nguồn còn thiếu để đạt tiến độ |
| Bộ phận phân phối | Áp dụng danh tính, mục đích, phạm vi quyền và chứng cứ giao nhận | Coi một lần gửi thành quyền truy cập vĩnh viễn |
| Bộ phận tài chính | Quản lý khoản phí, bên trả, thu, hoàn và công nợ theo chứng từ | Dùng quyền tài chính để xem toàn bộ nội dung kết quả |
| Kiểm tra tuân thủ được phân quyền | Rà soát sự kiện và chuỗi chứng cứ đúng phạm vi | Xem mọi dữ liệu chỉ vì có tên trong nhóm kiểm tra |

Một người có thể đảm nhiệm nhiều vai trò nếu chính sách cho phép, nhưng bằng chứng vẫn phải cho biết người đó hành động ở vai trò nào. Nếu đơn vị yêu cầu phân tách người lập và người phê duyệt, quyền rộng về kỹ thuật không được dùng để bỏ qua yêu cầu đó.

Cần có đầu mối cụ thể cho phần chưa hoàn tất. “Đang chờ” mà không biết chờ ai dễ trở thành một hố đen vận hành. Bản ghi theo dõi nên có nguyên nhân hành chính, bên chịu trách nhiệm, mốc rà soát theo cam kết nội bộ và kênh chuyển cấp. Những mốc này là cam kết phục vụ giả lập, không phải hướng dẫn mức độ khẩn cấp hoặc xử trí chuyên môn.

## 8. Quyền hiển thị có thể nhỏ hơn phạm vi tổng hợp

### 8.1. Tách sự thật vận hành khỏi góc nhìn của một người nhận

Giả sử bản tổng hợp nội bộ `R2` có ba thành phần đã phát hành là `A-v1`, `B-v1`, `C-v1`; `TP-D` vẫn chờ xác nhận. Một người nhận được phép xem A và C nhưng không được xem B.

Hai cách làm sau đều sai:

- Xóa B khỏi mô hình tổng hợp rồi tuyên bố toàn chỉ định chỉ có A và C.
- Gửi đầy đủ B vì “B đã nằm trong cùng một chỉ định”.

Cách đúng là giữ mô hình có thẩm quyền và áp dụng chính sách tạo góc nhìn cho người nhận. Nếu chính sách cho phép tiết lộ giới hạn, bản hiển thị nói rõ chỉ gồm phần được cấp quyền và không khẳng định đã đủ toàn bộ chỉ định. Nếu việc lộ sự tồn tại của phần bị hạn chế cũng không được phép, không liệt kê mã, nguồn, số lượng hay lý do của phần đó ra ngoài.

Không được tính “2/2 đầy đủ” trên tập nhìn thấy rồi dùng nhãn đó như kết luận về toàn bộ chỉ định. Nếu cần một chỉ số trong phạm vi người nhận, phải đặt tên rõ là chỉ số của phạm vi được cấp và chỉ hiển thị khi chính sách cho phép. Việc che dữ liệu không làm thay đổi mẫu số gốc `E1` trong hệ thống có thẩm quyền.

### 8.2. Kiểm tra mọi kênh phân phối

Quyền cần được kiểm tra không chỉ trên trang chi tiết mà cả danh sách, tìm kiếm, thông báo, tài liệu tải xuống, bản in, đường dẫn chia sẻ và bộ nhớ đệm. Một bản đã ẩn nội dung nhưng tên tệp, tiêu đề thông báo hoặc danh sách thành phần vẫn tiết lộ phần bị hạn chế chưa phải là phân phối đúng quyền.

Thông báo gửi đi nên tối thiểu hóa thông tin, ví dụ “có cập nhật trong phạm vi tài khoản được cấp”, nếu cách đó phù hợp với chính sách. Khi người dùng mở lại, kiểm tra danh tính và quyền tại thời điểm truy cập. Không nhúng toàn bộ nội dung vào thông báo chỉ vì hệ thống đã xác minh được người nhận ở một lần trước.

Nhãn bảo mật có thể cung cấp đầu vào cho quyết định truy cập, nhưng bản thân nhãn không thay thế toàn bộ chính sách, mục đích sử dụng hoặc căn cứ cấp quyền. Đây cũng là giới hạn được nêu trong [tài liệu Security Labels của FHIR R4](https://hl7.org/fhir/R4/security-labels.html). Những quy tắc hiển thị cụ thể của ví dụ vẫn là giả định nội bộ cần được đơn vị phê duyệt.

## 9. Sản phẩm mẫu: bốn thành phần, nhiều mốc tổng hợp

### 9.1. Dữ kiện gốc

Ca học tập dùng `HS-041`, `LUOT-041`, `CD-041`, lần thực hiện `TH-041-1` và phạm vi `E1` gồm bốn thành phần. Nguồn X chịu trách nhiệm A và B; nguồn Y chịu trách nhiệm C; nguồn Z chịu trách nhiệm D. Mỗi nguồn cung cấp định danh, phiên bản và bằng chứng xác nhận độc lập. Các mốc `M1` đến `M4` chỉ thể hiện thứ tự sự kiện giả lập.

Không có giá trị chuyên môn trong các bản ghi. Ví dụ `A-v1` mang chuỗi thay thế `TOKEN-A1`. Bộ phận tổng hợp không diễn giải chuỗi này, không so sánh với ngưỡng và không viết kết luận về người bệnh.

### 9.2. Mốc M1: đủ điều kiện phát hành một phần

Tình trạng tại M1 là bảng ở mục 5: A đã phát hành, B đã xác nhận nhưng chưa phát hành, C chưa nhận, D đã nhận nhưng thiếu xác nhận hợp lệ. Điều phối kiểm tra rằng các mã đều thuộc `E1`, không nhầm hồ sơ/lượt/lần thực hiện và không có bản đang bị thu hồi.

Thẩm quyền phát hành cho phép tạo `R1` chứa `A-v1` theo chính sách từng phần. Bản theo dõi nội bộ ghi rõ các phần còn thiếu và đầu mối. Sau khi kiểm tra quyền, phân phối tạo bản hiển thị cho từng đối tượng được phép. Nhật ký ghi căn cứ phát hành và giao nhận, không chỉ ghi chung “đã xong”.

Kết quả vận hành: đã nhận 3/4, xác nhận 2/4, phát hành 1/4. Chỉ định chưa được coi là đủ thành phần kết quả. Lịch hẹn và lượt không tự đổi trạng thái chỉ vì `R1` xuất hiện.

### 9.3. Mốc M2: thêm hai phần, vẫn chưa đủ toàn bộ

B được phép phát hành; C được nguồn Y gửi, xác nhận và phát hành hợp lệ. D vẫn chờ xác nhận. Trạng thái mới: đã nhận 4/4, xác nhận 3/4, phát hành 3/4 theo `E1`.

Tạo `R2` tham chiếu `A-v1`, `B-v1`, `C-v1`, liên kết tới `R1` và giữ thông tin rằng D còn mở. `R1` không bị sửa tại chỗ. Một người nhận chỉ được xem A và C được cấp góc nhìn phù hợp; bộ phận tài chính chỉ nhận dữ liệu hành chính/tài chính cần thiết theo quyền, không mặc nhiên nhận nội dung ba thành phần.

Sự kiện “đã nhận đủ 4/4” không đủ để đổi bản tổng hợp thành “đủ kết quả đã phát hành”. Nó chỉ chứng minh đã có dữ liệu tiếp nhận cho cả bốn thành phần theo định nghĩa được đặt ra.

### 9.4. Mốc M3: đủ thành phần hiện hành theo E1

Nguồn Z hoàn tất xác nhận và cho phép phát hành `D-v1`. Người có thẩm quyền kiểm tra toàn bộ điều kiện để phát hành `R3`, tham chiếu chính xác A-v1, B-v1, C-v1, D-v1.

Bảng theo dõi lúc này ghi đã nhận 4/4, xác nhận 4/4, phát hành 4/4 theo `E1`. Nhãn nội bộ có thể là “đủ thành phần đã phát hành theo E1”. Điều này vẫn không tự khẳng định đã hoàn tất mọi hoạt động phục vụ, đã đóng chỉ định, đã giao thành công cho mọi người nhận hoặc đã tất toán viện phí. Mỗi đối tượng có tiêu chí đóng và bằng chứng riêng.

### 9.5. Mốc M4: B có phiên bản sửa

Nguồn X gửi `B-v2`, nêu quan hệ thay thế `B-v1` và căn cứ cập nhật. Số thành phần vẫn là bốn, không thành năm. Cần xác định rõ thời điểm hiệu lực và trạng thái của hai phiên bản:

- Nếu `B-v2` mới là bản đang chuẩn bị và nguồn chưa thu hồi hoặc thay thế hiệu lực `B-v1`, không tự đoán rằng B-v1 mất hiệu lực chỉ vì đã nhận một bản mới.
- Nếu nguồn có thẩm quyền đã thu hồi B-v1 mà B-v2 chưa đủ điều kiện phát hành, góc nhìn hiện hành phải phản ánh B đang có khoảng trống hợp lệ; không tiếp tục dùng B-v1 như thể vẫn hiện hành.
- Khi B-v2 đủ điều kiện và được phát hành, bản tổng hợp mới `R4` tham chiếu B-v2 cùng các phiên bản thành phần còn phù hợp. R4 liên kết tới R3, lý do và bằng chứng thay đổi.

R3 vẫn được bảo tồn như lịch sử có kiểm soát, kèm quan hệ đã bị thay thế hoặc cảnh báo thích hợp theo quyền. Phải xác định những người nhận nào đã nhận R3 và nghĩa vụ thông báo cập nhật theo chính sách, nhưng không tự động gửi nội dung cho người không còn quyền. Việc có B-v2 không tự phát sinh một lượt thu phí thứ hai.

### 9.6. Bộ bàn giao và tiêu chí nghiệm thu đầu-cuối

**Sản phẩm đầu ra** là bộ quy tắc cùng các bản ghi bàn giao sau, dành cho vai trò nội bộ đã được cấp quyền. Nó nối từ phạm vi gốc, tiếp nhận, xác nhận, phát hành, phân phối đến đối soát; không phải mẫu bản tin chuẩn bắt buộc của FHIR.

| Mốc/nhánh | Ảnh chụp phải giữ | Chỉ số theo phạm vi | Công việc và bằng chứng không được bỏ |
|---|---|---|---|
| M1, nhánh chính | R1: E1; A-v1; căn cứ xác nhận/phát hành A; mốc chốt và mốc phát hành riêng | Nhận 3/4; xác nhận 2/4; phát hành 1/4 | B chờ phát hành; C chờ nguồn Y; D chờ xác nhận nguồn Z; lưu quyết định phát hành từng phần và kết quả giao theo người nhận |
| M2, nhánh chính | R2: E1; A-v1, B-v1, C-v1; liên kết R1 | Nhận 4/4; xác nhận 3/4; phát hành 3/4 | D còn mở; người nhận hạn chế chỉ thấy A/C theo chính sách; ghi căn cứ cấp quyền, không lộ siêu dữ liệu B/D nếu không được phép |
| M3, nhánh chính | R3: E1; A-v1, B-v1, C-v1, D-v1; liên kết R2 | Nhận 4/4; xác nhận 4/4; phát hành 4/4 | Giữ bằng chứng phê duyệt tổng hợp; kiểm tra giao nhận, đóng chỉ định/lượt và tài chính bằng các điều kiện riêng |
| M4, khi B-v2 đã được phép thay thế | R4: E1; A-v1, B-v2, C-v1, D-v1; quan hệ thay thế R3 và B-v1 | Vẫn 4 thành phần; phát hành 4/4 khi cả bốn bản hiện hành hợp lệ | R3 không bị sửa; lập danh sách người nhận R3 được phép xử lý cập nhật, ghi trạng thái thông báo/giao nhận; không tự thu thêm phí |
| Hủy D sau M2, nhánh độc lập | Bản hành chính R-H: E2=A/B/C; tham chiếu R2, E1 và quyết định hủy D | Theo E1: phát hành 3/4, hủy 1; theo E2: phát hành 3/3 | Không có M3/M4 của nhánh chính trong kết quả nhánh này; giữ hàng đợi bản D đến muộn và chứng từ điều chỉnh/hoàn riêng ở mục 11.2 |

Đối với từng ảnh chụp, bộ bàn giao còn có: người thực hiện và vai trò; chính sách/phiên bản chính sách; danh sách nguồn cùng bằng chứng; tập tham chiếu thành phần cố định; các mốc riêng; trạng thái hiệu lực; danh sách công việc còn mở; bằng chứng quyết định truy cập và giao nhận. Người xem chỉ được nhận phần của bộ bàn giao thuộc quyền của họ, không phải toàn bộ bảng nội bộ này.

**Bộ tiêu chí nghiệm thu dạng Given–When–Then:**

| Mã | Given — dữ kiện có trước | When — sự kiện được kiểm tra | Then — đầu ra phải chứng minh |
|---|---|---|---|
| AC-01 | E1 có A/B/C/D và tình trạng M1 | Điều phối chốt dữ liệu | Tính được 3/4, 2/4, 1/4 với nhãn tương ứng; R1 chỉ tham chiếu A-v1, có giới hạn từng phần và người phê duyệt |
| AC-02 | Đã có A-v1 hợp lệ và R1 | Nhận lại cùng A-v1 | Không tăng tử số, mẫu số hoặc tạo lần thu mới; giữ dấu vết tiếp nhận lặp để đối soát |
| AC-03 | R2 đã chứa A/B/C nhưng D chưa xác nhận | Vai trò tổng hợp yêu cầu đổi D sang đã xác nhận | Từ chối nâng trạng thái nguồn; D vẫn mở, người xử lý và lý do từ chối được ghi nhận |
| AC-04 | R2 có ba phần; người nhận chỉ được thấy A/C và không được biết siêu dữ liệu phần khác | Mở, tìm kiếm hoặc tải bản hiển thị | Chỉ giao phần được cấp; không lộ B/D hay số lượng tổng qua tên tệp, bộ đếm, thông báo; không gọi góc nhìn A/C là toàn chỉ định |
| AC-05 | B-v1 bị nguồn thu hồi còn B-v2 chưa được phát hành | Tính góc nhìn hiện hành sau M3 | Không tiếp tục coi B-v1 hiện hành; phát hành hiện hành là 3/4 theo E1, trạng thái khoảng trống có đầu mối; lịch sử R3 được giữ theo quyền |
| AC-06 | B-v2 đã được nguồn phù hợp xác nhận và cho phép thay thế | Phát hành R4 | Dùng đúng B-v2; giữ quan hệ tới R3/B-v1, mốc hiệu lực/nhận/chốt/phát hành/giao riêng; người nhận bản cũ được xử lý cập nhật theo quyền hiện tại |
| AC-07 | Nhánh hủy D đã được duyệt sau M2 và E2 có hiệu lực | Bản D-v1 đến muộn | Không tự mở lại hoặc sửa E1; giao đối soát, ghi lý do và chủ thể quyết định; không cộng bản đến muộn vào phát hành của E2 |
| AC-08 | Có chứng từ ban đầu và nhánh hủy hợp lệ | Đối soát khoản giảm/hoàn giả lập | Nhánh chính vẫn giữ nghĩa vụ 1.200.000, còn phải thu 420.000; riêng nhánh hủy có nghĩa vụ ròng 960.000, giữ lại 684.000 và còn phải thu 276.000 sau bằng chứng hoàn 96.000; không cộng hai nhánh |

**Bốn điểm phân tích thiết kế:**

1. **E1/E2 làm neo mẫu số:** Chọn phạm vi có phiên bản thay vì lấy các dòng đang thấy để một phần bị chờ, hủy hoặc che quyền không âm thầm biến mất khỏi lịch sử yêu cầu.
2. **Xác nhận nguồn và phê duyệt tổng hợp có bằng chứng khác nhau:** Điều phối có thể xác minh hồ sơ liên kết nhưng không thể dùng thao tác duyệt tổng hợp để tạo ra xác nhận còn thiếu của D.
3. **Tham chiếu cố định và góc nhìn theo quyền giải quyết hai vấn đề khác nhau:** R3 cố định các bản nguồn để tái hiện lịch sử; chính sách truy cập hiện tại vẫn quyết định ai được đọc R3 hoặc bản trích của nó.
4. **Tài chính là sổ chứng từ độc lập:** M2 đã nhận đủ nhưng chưa phát hành đủ; M3 phát hành đủ nhưng còn công nợ. Nhánh hủy phải có căn cứ điều chỉnh và bằng chứng hoàn riêng, không dùng tỷ lệ phần đã phát hành làm công thức tiền.

## 10. Nhánh độc lập: hủy một phần trước khi hoàn tất

Nhánh này tách khỏi diễn biến M3–M4. Giả sử tại M2 có quyết định hợp lệ hủy `TP-D` trước khi D được phát hành. Không được vừa dùng nhánh D đã hoàn tất ở M3, vừa cộng thêm hoàn tiền của nhánh D bị hủy vào cùng một kết quả tài chính.

Quy trình vận hành cần có các bước sau:

1. Ghi đề nghị và căn cứ hủy đúng `CD-041`, thành phần D, lần thực hiện và phiên bản phạm vi.
2. Người có thẩm quyền kiểm tra điều kiện và phê duyệt hoặc từ chối; điều phối không tự hủy để làm đẹp tiến độ.
3. Ghi kết cục D là hủy có phê duyệt, giữ bằng chứng và thông báo các đầu mối được phép biết.
4. Nếu quy trình cho phép, tạo `E2` cho tập còn hoạt động A/B/C, liên kết E1 và quyết định hủy.
5. Tạo bản tổng hợp hoặc thông báo hành chính mới nếu cần, không sửa lịch sử R2 để giả vờ D chưa từng được yêu cầu.
6. Chuyển yêu cầu xem xét phí tới bộ phận tài chính theo đúng chứng từ; không tự suy rằng hủy thành phần đồng nghĩa với được hoàn toàn bộ hay một phần tiền.

Trạng thái gốc có thể là “3 đã phát hành, 1 đã hủy có phê duyệt, không còn phần chờ theo quyết định”. Đây là kết cục đã xử lý hết yêu cầu, nhưng không phải “4/4 thành phần có kết quả”. Nếu nhìn theo E2, phải biết 3/3 được tính trên phạm vi đã sửa, không đánh tráo mẫu số.

Nếu bản ghi D đến muộn sau quyết định hủy, không xóa quyết định hoặc tự mở lại chỉ định. Cách ly hoặc chuyển hàng đợi đối soát, xác minh hiệu lực của sự kiện và xin xử lý theo đúng thẩm quyền. Thông điệp đến muộn không có quyền tự phủ định một quyết định đã được phê duyệt.

## 11. Phí, bên chi trả, thực thu và hoàn là sổ riêng

### 11.1. Không lấy tỷ lệ phát hành để tính tiền

Không có quy tắc chung rằng phát hành 3/4 thành phần thì thu 75% phí. Bảng phí có thể áp dụng cho cả gói, cho một đơn vị dịch vụ khác hoặc có quy tắc điều chỉnh riêng. Một thành phần kết quả cũng không đương nhiên tương ứng một dòng phí. Mỗi quyết định cần hợp đồng, bảng giá, chứng từ và thẩm quyền áp dụng phù hợp; bài này không mô tả chính sách bảo hiểm hay quy định pháp lý thực tế.

Để thấy sự độc lập đó, dùng bộ số liệu kế toán giả lập sau. Đơn vị học tập đã có chứng từ hợp lệ ghi tổng phí 1.200.000 đồng cho ca này và phân bổ nghĩa vụ như dưới đây; việc ghi nhận không suy ra từ số thành phần đã nhận:

| Khoản | Người bệnh giả lập | Bên bảo đảm giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ theo chứng từ ban đầu | 480.000 | 720.000 | 1.200.000 |
| Đã nhận tiền | 480.000 | 300.000 | 780.000 |
| Còn phải thu | 0 | 420.000 | 420.000 |

Tại M2, kết quả phát hành 3/4 không làm phí tự giảm còn 900.000 đồng, không làm khoản còn phải thu biến mất và không tạo nghĩa vụ hoàn tự động. Tại M3, đủ kết quả 4/4 cũng không biến 420.000 đồng công nợ thành tiền đã thu.

Các nhãn trên màn hình cần khác nhau: “đủ thành phần đã phát hành”, “đã giao bản cho người nhận”, “đã chốt chứng từ” và “đã tất toán”. Người chỉ có quyền tài chính không vì thế được xem nội dung kết quả; người được xem kết quả cũng không mặc nhiên được sửa trách nhiệm chi trả.

### 11.2. Điều chỉnh riêng cho nhánh hủy D

Chỉ trong nhánh độc lập ở mục 10, giả định bộ phận có thẩm quyền phê duyệt giảm 240.000 đồng bằng chứng từ điều chỉnh: giảm nghĩa vụ người bệnh 96.000 đồng và giảm nghĩa vụ bên bảo đảm 144.000 đồng. Đây là giả định của ca học tập, không phải công thức tính theo số thành phần.

Sau điều chỉnh:

| Khoản | Người bệnh giả lập | Bên bảo đảm giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ban đầu | 480.000 | 720.000 | 1.200.000 |
| Giảm được phê duyệt | 96.000 | 144.000 | 240.000 |
| Nghĩa vụ ròng mới | 384.000 | 576.000 | 960.000 |
| Đã nhận trước điều chỉnh | 480.000 | 300.000 | 780.000 |
| Đã hoàn thực tế theo chứng từ | 96.000 | 0 | 96.000 |
| Tiền giữ lại sau hoàn | 384.000 | 300.000 | 684.000 |
| Còn phải thu sau điều chỉnh | 0 | 276.000 | 276.000 |

Đối soát: 1.200.000 − 240.000 = 960.000; 780.000 − 96.000 = 684.000; 684.000 + 276.000 = 960.000. Khoản giảm 144.000 đồng của bên bảo đảm là giảm công nợ, không phải hoàn tiền đã nhận, vì khoản còn phải thu ban đầu của bên đó đủ để hấp thụ phần giảm.

Trong bảng, “đã hoàn thực tế” chỉ được ghi sau khi có bằng chứng hoàn tiền thành công. Trước đó phải phân biệt đề nghị hoàn, hoàn được duyệt, lệnh hoàn đang xử lý và hoàn đã thực hiện. Một sự kiện hủy hoặc một bản tổng hợp mới không thay thế chứng từ hoàn.

## 12. Ngoại lệ cần giữ trong mô hình thay vì xử lý bằng tay không dấu vết

| Ngoại lệ | Rủi ro nếu làm đơn giản | Cách xử lý hành chính có kiểm soát |
|---|---|---|
| Nhận lại B-v1 nhiều lần | Tử số tăng sai hoặc phát hành lặp | Đối chiếu định danh nguồn, thành phần và phiên bản; ghi nhận lần nhận lại nhưng không tạo thành phần mới |
| B-v1 đến sau B-v2 | Bản cũ ghi đè bản đang hiệu lực | Dựa vào quan hệ phiên bản và bằng chứng nguồn, không chọn theo thứ tự đến đơn thuần |
| Hai nguồn cùng nhận là chủ sở hữu C | Tổng hợp chọn nhầm thẩm quyền | Giữ ngoại lệ, xác minh phân công nguồn trong phạm vi; không tự ghép hai bản thành một |
| Mã thành phần không thuộc E1 | Mẫu số tự thay đổi | Cách ly để đối soát; chỉ thêm bằng quyết định đổi phạm vi hợp lệ |
| Đúng thành phần nhưng sai hồ sơ/lượt/lần thực hiện | Trộn dữ liệu giữa các ngữ cảnh | Dừng phân phối phần liên quan, xác minh liên kết và ghi xử lý; không sửa âm thầm khóa liên kết |
| Thông điệp nói đã phát hành nhưng thiếu bằng chứng xác nhận theo chính sách | Nâng trạng thái trái thẩm quyền | Giữ trạng thái chưa đủ điều kiện tổng hợp và yêu cầu nguồn bổ sung căn cứ |
| Bản tổng hợp đến trước thành phần được tham chiếu | Màn hình tuyên bố đủ dù không tái hiện được nội dung | Ghi thiếu phụ thuộc, không đoán nội dung; chỉ phát hành theo điều kiện đã được phê duyệt |
| Thành phần bị thu hồi sau khi có bản tổng hợp | Người dùng tiếp tục dựa vào bản đã mất hiệu lực | Cập nhật quan hệ hiệu lực, tạo hành động phân phối/thu hồi theo quyền, giữ lịch sử và bằng chứng |
| Người nhận mất quyền sau khi đã có thông báo | Đường dẫn cũ trở thành lối đọc trái phép | Kiểm tra quyền khi mở, vô hiệu quyền truy cập theo chính sách và lưu sự kiện |
| Nguồn mất kết nối | “Chưa nhận” bị hiểu nhầm thành “không có yêu cầu” | Giữ thành phần trong mẫu số; theo dõi ngoại lệ kết nối và đầu mối, không tự hủy |
| Gộp trùng hồ sơ sau khi đã phát hành từng phần | Đứt đường truy vết người nhận và phiên bản | Dùng quan hệ chuyển liên kết có phê duyệt; rà soát quyền và lịch sử, không xóa bản gốc |
| Điều chỉnh tài chính gửi lại nhiều lần | Giảm phí hoặc hoàn lặp | Đối chiếu định danh chứng từ và giao dịch; giữ trạng thái đối soát riêng với trạng thái kết quả |

Điểm chung là xử lý ngoại lệ phải có chủ thể, lý do, đối tượng tác động, quyết định và chứng cứ. Không dùng thao tác xóa hoặc đánh dấu hoàn tất hàng loạt chỉ để hàng đợi trở nên trống.

Khi sự kiện đến không theo thứ tự, cần phân biệt thời điểm sự kiện có hiệu lực tại nguồn, thời điểm hệ thống nhận và thời điểm tổng hợp. Không coi đồng hồ nhận là căn cứ duy nhất để xác định phiên bản hiện hành. Nếu các dữ kiện chưa đủ để quyết định, trạng thái “đang đối soát” có đầu mối rõ ràng tốt hơn một kết luận chắc chắn nhưng sai.

## 13. Lưu vết: biết bản này đến từ đâu và ai đã làm gì

Có hai lớp bằng chứng bổ sung nhau:

- **Nguồn gốc và chuỗi tạo lập:** bản tổng hợp R2 dùng phiên bản thành phần nào, nguồn nào, người nào xác nhận và hoạt động nào tạo ra bản tổng hợp.
- **Nhật ký sự kiện:** ai đã tiếp nhận, duyệt, phát hành, xem, tải, từ chối truy cập, thu hồi hoặc điều chỉnh; sự kiện thành công hay thất bại và theo chính sách nào.

Sự phân biệt này tương đồng với cách FHIR R4 mô tả `Provenance` cho hoạt động tạo hoặc sửa phiên bản và phân biệt nó với `AuditEvent` phục vụ theo dõi sự kiện. Khi cần chỉ rõ một phiên bản trong chuỗi nguồn gốc, tham chiếu phải đủ rõ để không nhầm với bản hiện tại thay đổi về sau. Tham khảo [Provenance R4](https://hl7.org/fhir/R4/provenance.html) và [AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html). Bài học dùng tư duy nguồn gốc và nhật ký, không yêu cầu hiện thực một giao diện trao đổi cụ thể.

Ví dụ trường thông tin hành chính cần lưu cho một lần phát hành từng phần:

```text
SỰ KIỆN: PHAT-HANH-TUNG-PHAN-041-2
ĐỐI TƯỢNG: TH-KQ-041 / R2
PHẠM VI: CD-041 / E1
THÀNH PHẦN: A-v1, B-v1, C-v1
PHẦN CÒN MỞ: TP-D
NGƯỜI THỰC HIỆN: TAI-KHOAN-TH-02
VAI TRÒ: PHAT-HANH-TONG-HOP
CĂN CỨ: CS-TH-1 và PD-TH-041-2
MỐC SỰ KIỆN: M2
KẾT QUẢ: thành công
LIÊN KẾT: bản trước R1; chứng cứ nguồn tương ứng
```

Đây là bản ghi minh họa nội bộ dành cho vai trò được phép. Nhật ký truy cập không cần sao chép toàn bộ nội dung thành phần. Chỉ lưu dữ liệu cần thiết, bảo vệ nhật ký theo quyền và chính sách lưu giữ của đơn vị. Nhật ký cũng có thể chứa thông tin nhạy cảm; không đưa chúng vào kênh hỗ trợ công khai.

Khi có thu hồi hoặc sửa phiên bản, cần trả lời được người nhận nào đã được giao bản cũ, bằng kênh nào, kết quả giao nhận ra sao và hành động tiếp theo nào đã được giao cho ai. “Đã gửi” không luôn đồng nghĩa với “đã nhận”, và “đã nhận” không luôn đồng nghĩa với đã đọc hay đã có hành động tiếp theo.

## 14. Những câu hỏi làm rõ yêu cầu trước khi thiết kế màn hình hoặc báo cáo

Không cần lặp lại kỹ thuật BA tổng quát, nhưng các câu hỏi đặc thù sau giúp tránh yêu cầu sai:

1. Ai phê duyệt tập thành phần kỳ vọng, và tập đó được chụp tại phiên bản nào?
2. Đơn vị đếm là thành phần nghiệp vụ, nhóm hay một đối tượng khác? Trường hợp tùy chọn và thay thế được tính ra sao?
3. Nguồn nào có thẩm quyền cho từng thành phần? Ai được sửa nguồn hoặc thay đổi phân công?
4. Đã nhận, đã xác nhận, đã phát hành và đã giao cho người nhận khác nhau ở điểm nào?
5. Khi nào được phát hành từng phần, khi nào cần giữ lại và ai phê duyệt?
6. Khi có phiên bản mới chưa sẵn sàng, bản cũ còn hiệu lực hay đã bị thu hồi theo thông tin nguồn?
7. Người nhận được phép biết nội dung, trạng thái, số lượng, nguồn và sự tồn tại của phần bị hạn chế đến mức nào?
8. Khi phạm vi thay đổi, bản cũ, mẫu số gốc và lý do thay đổi được bảo tồn ra sao?
9. Điều kiện khép lại theo dõi kết quả khác với đóng chỉ định, đóng lượt và tất toán ở điểm nào?
10. Ai chịu trách nhiệm từng ngoại lệ, cần chứng cứ gì để khép lại và kênh chuyển cấp nào được dùng?
11. Quy tắc phí liên quan tới gói dịch vụ hoặc chứng từ nào? Ai có quyền duyệt giảm, đổi bên trả và hoàn?
12. Có tái hiện được chính xác bản từng phần đã giao cho một người nhận tại một mốc cũ mà không vượt quyền hiện tại không?

Câu trả lời nên trở thành định nghĩa và quy tắc có chủ sở hữu, không chỉ là ghi chú giao diện. Nếu hai bộ phận hiểu “hoàn tất” khác nhau, nên dùng các nhãn riêng trước khi chốt báo cáo tổng hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ có một trạng thái cho cả chỉ định | Không biết phần nào đã nhận, xác nhận hay phát hành; dễ bỏ quên đầu mối còn mở | Giữ trục trạng thái theo thành phần, rồi tính các chỉ số có nhãn. Sai: “xong 75%” → Đúng: “nhận 3/4, xác nhận 2/4, phát hành 1/4 theo E1” |
| Lấy mẫu số từ số dòng được hiển thị | Phần bị che hoặc chưa nhận biến mất; “2/2” bị hiểu nhầm là toàn bộ | Lấy mẫu số từ phạm vi đã duyệt; góc nhìn theo quyền có nhãn riêng hoặc không có bộ đếm nếu bộ đếm làm lộ phần bị hạn chế |
| Chọn bản mới nhất theo giờ nhận | Bản cũ đến muộn có thể ghi đè bản đã thay thế; bản nháp mới có thể vô tình làm mất bản còn hiệu lực | Đối chiếu nguồn, định danh, quan hệ phiên bản và hiệu lực; xung đột vào hàng đợi đối soát, không tự chọn theo thứ tự đến |
| Người duyệt tổng hợp bị coi là đã xác nhận tất cả nguồn | Vượt thẩm quyền; D được nâng trạng thái dù chưa có chứng cứ | Kiểm tra xác nhận từng nguồn độc lập. Thiếu xác nhận D thì giữ D mở, không ký thay bằng quyền tổng hợp |
| Sửa ngay bản tổng hợp cũ khi B đổi | Không thể tái hiện bản đã giao; đường dẫn cũ đổi nghĩa âm thầm | Tạo R4 tham chiếu B-v2 và liên kết R3/B-v1, giữ R3 theo quyền; tách trạng thái giao bản mới khỏi việc phát hành bản mới |
| Hủy D bằng cách xóa D khỏi mọi nơi | Mất yêu cầu gốc và căn cứ điều chỉnh; dữ liệu đến muộn có thể làm D sống lại | Giữ E1 và kết cục hủy, tạo E2 theo quyết định, chuyển D đến muộn vào đối soát thay vì tự mở lại |
| Chỉ che nội dung mà vẫn gửi tên/số lượng phần hạn chế | Thông báo, tìm kiếm hoặc tệp xuất làm lộ siêu dữ liệu ngoài quyền | Kiểm tra cả danh sách, tiêu đề, bộ đếm, bộ nhớ đệm, bản in và tải xuống; tái kiểm tra quyền khi mở liên kết cũ |
| Coi đủ kết quả là đã thu đủ tiền hoặc hủy là đã hoàn | Nhầm nghĩa vụ với tiền thực nhận; giảm hoặc hoàn lặp khi nhận lại sự kiện | Đối soát phí, bên trả, thu, hoàn và công nợ bằng chứng từ/giao dịch riêng; chỉ ghi hoàn thực tế sau bằng chứng thành công |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ dùng dữ liệu hành chính giả lập; không cộng dồn số liệu hoặc quyết định giữa các bài. Tất cả “xác nhận” và “phát hành” đều nói về thẩm quyền bản ghi, không yêu cầu suy luận nội dung chuyên môn.

### Bài 1 — Đếm theo phạm vi và không đếm thông điệp lặp

Chỉ định giả `CD-BT1` có phạm vi `E-BT1` gồm năm thành phần bắt buộc K1/K2/K3/K4/K5. K1-v1 được nhận hợp lệ, xác nhận và phát hành; K2-v1 được nhận hợp lệ và xác nhận nhưng chưa phát hành; K3 chưa nhận; bản K4 đang cách ly vì chưa xác minh được liên kết; K5-v1 được nhận hợp lệ nhưng chưa xác nhận. Sau đó nguồn gửi lại đúng K1-v1, không thay đổi hiệu lực của bất kỳ bản nào. Vai trò làm bài được xem chỉ số toàn chỉ định.

**Yêu cầu đầu ra:** Lập ba tỷ lệ nhận hợp lệ/xác nhận hiện hành/phát hành hiện hành trước và sau lần gửi lại, ghi rõ mẫu số và phạm vi. Nêu bản nào được chọn cho ảnh chụp từng phần nếu chính sách cho phép và liệt kê công việc còn mở của K2–K5.

### Bài 2 — Hủy có phê duyệt và bản ghi đến muộn

Chỉ định giả `CD-BT2` có `E-BT2-1={A,B,C}`. A-v1 và B-v1 đã nhận, xác nhận, phát hành hợp lệ; C chưa nhận. Chủ sở hữu phạm vi sau đó phê duyệt hủy C, tạo `E-BT2-2={A,B}` và liên kết quyết định `HUY-BT2`. Bản tổng hợp cũ `R-BT2-1` đã phát hành trước quyết định hủy. Sau khi E-BT2-2 có hiệu lực, một bản C-v1 tới nhưng chưa được đối soát. Không có quyết định giảm phí hoặc hoàn tiền trong đề.

**Yêu cầu đầu ra:** Viết nhãn phát hành theo từng phạm vi, nhãn kết cục xử lý yêu cầu theo phạm vi gốc và năm thông tin bắt buộc của bản hành chính mới. Nêu cách xử lý C-v1 đến muộn, ai được quyết định tiếp theo và vì sao chưa thể kết luận đã giảm/hoàn tiền.

### Bài 3 — Thu hồi phiên bản không đồng nghĩa thu hồi lịch sử

Chỉ định giả `CD-BT3` có `E-BT3={X,Y,Z}`. Ở mốc T1, ảnh chụp `Q1` đã được phát hành, cố định X-v1/Y-v1/Z-v1, tất cả đều được nguồn có thẩm quyền cho phép. Ở T2, nguồn thu hồi Y-v1; Y-v2 mới nhận và chưa được phép phát hành. Ở T3, Y-v2 được nguồn xác nhận và cho phép thay thế Y-v1. Một người nhận chỉ có quyền xem X; chính sách cấm tiết lộ sự tồn tại hoặc số lượng Y/Z. Đến T4 quyền xem X cũng bị thu hồi. Không có sự kiện tài chính.

**Yêu cầu đầu ra:** Lập trạng thái phát hành hiện hành toàn chỉ định tại T1/T2/T3 cho điều phối nội bộ được phép. Mô tả bản tổng hợp mới sau T3, hai loại bằng chứng cần giữ, bản hiển thị cho người nhận và kết quả mở lại đường dẫn Q1 tại T4. Chỉ rõ những gì không được suy ra về phí.

### Bài 4 — Thiết kế bộ nghiệm thu và đối soát nhánh hủy độc lập

Chỉ định giả `CD-BT4` có phạm vi `E-BT4-1={U,V,W,X}`. Cả bốn đã nhận hợp lệ; U/V/W đã xác nhận, phát hành; X chưa xác nhận, chưa phát hành. Tại S1, ảnh chụp P1 cố định U-v1/V-v1/W-v1. Tại S2, có quyết định hợp lệ hủy X và đổi phạm vi sang `E-BT4-2={U,V,W}`; không có nhánh X hoàn tất. Người nhận N chỉ được xem U/V, không được biết siêu dữ liệu W/X.

Chứng từ giả ban đầu: tổng phí 800.000 đồng, nghĩa vụ người dùng 320.000 và bên bảo đảm 480.000; đã nhận tương ứng 320.000 và 200.000. Chứng từ điều chỉnh sau hủy giảm 160.000: người dùng giảm 64.000, bên bảo đảm giảm 96.000. Có bằng chứng đã hoàn thành công 64.000 cho người dùng và chưa nhận thêm khoản nào khác.

**Yêu cầu đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then phủ phạm vi/phiên bản, quyền, dữ liệu X đến muộn và tài chính. Lập bảng nghĩa vụ ròng/tiền giữ lại/còn phải thu theo từng bên, chứng minh tổng đối soát; liệt kê các mốc và bằng chứng phải tách riêng khi nghiệm thu. Không dùng tỷ lệ thành phần để suy ra khoản giảm.

## Câu hỏi tự kiểm tra

1. Vì sao tập kỳ vọng không được dựng lại bằng tập các thành phần đã nhận?
2. Xác nhận của nguồn, phê duyệt tổng hợp và giao thành công cho người nhận chứng minh ba việc khác nhau thế nào?
3. Khi nhận B-v2 đang chuẩn bị, có luôn phải loại B-v1 khỏi góc nhìn hiện hành không? Điều gì quyết định?
4. Vì sao “được phép xem hai thành phần” không cho phép hiển thị “2/2, toàn bộ chỉ định đã đủ”?
5. Khi nào “đã xử lý hết yêu cầu” có thể đúng nhưng “đã có đủ kết quả theo yêu cầu gốc” vẫn sai?
6. Nguồn gốc tạo lập và nhật ký sự kiện bổ sung nhau ra sao khi một bản cũ đã được giao rồi bị thay thế?
7. Vì sao đã có quyết định hoàn không đủ để ghi tiền đã hoàn, và vì sao phát hành đủ không đủ để ghi tất toán?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Trước và sau lần gửi lại, nhận hợp lệ **3/5**, xác nhận hiện hành **2/5**, phát hành hiện hành **1/5**, đều theo E-BT1. Tử số nhận là K1/K2/K5; K4 bị cách ly không được tính nhận hợp lệ và K3 vẫn thuộc mẫu số. Ảnh chụp từng phần chỉ chọn K1-v1 đã đủ điều kiện; K2 chờ thẩm quyền phát hành, K3 chờ nguồn gửi, K4 chờ xác minh liên kết/đối soát, K5 chờ xác nhận nguồn. Lần gửi lại được ghi dấu vết nhưng không tạo thành phần hay phiên bản mới, nên không tăng chỉ số.

**Bài 2.** Theo E-BT2-1: **phát hành 2/3, hủy có phê duyệt 1**, không gọi 3/3 có kết quả; theo E-BT2-2: **phát hành 2/2 trong phạm vi hoạt động đã sửa**. Theo phạm vi gốc, ba yêu cầu đã có kết cục vận hành hợp lệ: hai phát hành, một hủy. Bản hành chính mới cần ít nhất: định danh/phiên bản mới; liên kết R-BT2-1; E-BT2-2 cùng liên kết E-BT2-1; quyết định HUY-BT2 cùng người phê duyệt/mốc hiệu lực; tập A-v1/B-v1 và kết cục C. Mốc chốt/phát hành, chính sách và giao nhận cũng phải lưu theo mô hình. C-v1 đến muộn vào hàng đợi đối soát: điều phối ghi nhận, nguồn làm rõ hiệu lực, chủ sở hữu phạm vi có thẩm quyền quyết định có cần thay đổi mới hay không. Không xóa quyết định hủy hay tự mở lại. Chưa có chứng từ điều chỉnh, quyết định và bằng chứng giao dịch nên chưa thể kết luận giảm phí hoặc hoàn tiền.

**Bài 3.** Điều phối nội bộ thấy phát hành hiện hành T1=**3/3**, T2=**2/3**, T3=**3/3** theo E-BT3. T2 có khoảng trống Y vì Y-v1 đã bị nguồn thu hồi còn Y-v2 chưa được phép phát hành; không lấy Y-v1 để lấp. Sau T3 tạo Q2 cố định X-v1/Y-v2/Z-v1, liên kết Q1 và quan hệ thay thế Y-v1; không sửa Q1. Giữ nguồn gốc tạo lập (phiên bản nào, nguồn nào, hoạt động/ai tạo hoặc duyệt) và nhật ký sự kiện (thu hồi, truy cập, từ chối, phân phối, kết quả giao). Người nhận trước T4 chỉ thấy phần X được phép với nhãn giới hạn phù hợp, không thấy tên/số lượng Y/Z hoặc tỷ lệ toàn chỉ định. Tại T4 phải kiểm tra quyền hiện tại và từ chối mở Q1 đối với người này, đồng thời giữ lịch sử dưới quyền phù hợp. Không có chứng từ tài chính mới nên không suy ra khoản thu thêm, giảm phí, hoàn hoặc tất toán từ việc sửa Y.

**Bài 4.** Một bộ nghiệm thu phù hợp gồm:

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-AC1 | P1 theo E-BT4-1 có U/V/W, X còn chờ | Hủy X được duyệt tại S2 | Giữ P1; tạo bản hành chính mới theo E-BT4-2 có liên kết phạm vi gốc/quyết định; theo gốc phát hành 3/4 và hủy 1, xử lý yêu cầu 4/4; theo mới phát hành 3/3 |
| BT4-AC2 | N chỉ được xem U/V, không được biết siêu dữ liệu W/X | N mở hoặc tải bản hiển thị | Chỉ U/V được giao; không lộ tên/số lượng W/X hoặc bộ đếm toàn chỉ định; lưu căn cứ truy cập và kết quả giao |
| BT4-AC3 | Quyết định hủy X đã hiệu lực | Bản X đến muộn | Cách ly/chuyển đối soát, ghi nguồn và hiệu lực, không tự mở lại hay ghi đè phạm vi; chủ thể có thẩm quyền xử lý tiếp |
| BT4-AC4 | Có chứng từ giảm 160.000 và bằng chứng hoàn 64.000 | Đối soát sau S2 | Nghĩa vụ ròng 640.000, giữ lại 456.000 và phải thu 184.000; giao dịch/chứng từ nhận lại không được giảm hoặc hoàn lần nữa |

| Khoản giả lập (đồng) | Người dùng | Bên bảo đảm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ròng | 256.000 | 384.000 | 640.000 |
| Tiền đã nhận trước điều chỉnh | 320.000 | 200.000 | 520.000 |
| Đã hoàn thành công | 64.000 | 0 | 64.000 |
| Tiền giữ lại sau hoàn | 256.000 | 200.000 | 456.000 |
| Còn phải thu | 0 | 184.000 | 184.000 |

Đối soát: 800.000 − 160.000 = 640.000; 520.000 − 64.000 = 456.000; 456.000 + 184.000 = 640.000. Khoản giảm 96.000 của bên bảo đảm làm giảm công nợ, không phải tiền hoàn. Cần tách mốc hiệu lực tại nguồn, nhận bản ghi, chốt dữ liệu, phê duyệt/phát hành và giao nhận; đồng thời giữ mốc duyệt hủy/đổi phạm vi, duyệt điều chỉnh và giao dịch hoàn thành công. Bằng chứng nguồn và bản tổng hợp không thay thế quyết định hủy, chính sách truy cập hay chứng từ kế toán. Phép giảm dùng chứng từ được giao trong đề, không xuất phát từ 1/4 thành phần bị hủy.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. Tập đã nhận không biểu diễn được phần đang thiếu. Nếu dựng lại từ đó, phần chưa đến tự biến mất khỏi mẫu số và số liệu có thể báo đủ sai; phải dùng phạm vi đã duyệt có phiên bản.
2. Xác nhận nguồn chứng minh thẩm quyền đối với bản nguồn cụ thể; phê duyệt tổng hợp chứng minh việc chọn và phát hành ảnh chụp theo chính sách; giao thành công cần bằng chứng theo kênh/người nhận. Không bước nào tự thay bằng chứng của bước khác.
3. Không luôn loại. Phải kiểm tra nguồn có thẩm quyền đã thay thế hoặc thu hồi hiệu lực B-v1 chưa và chính sách tương ứng; bản nháp mới nhận không tự chấm dứt hiệu lực bản cũ, nhưng lệnh thu hồi hợp lệ thì phải được phản ánh.
4. Hai thành phần nhìn thấy là phạm vi quyền, không phải tập kỳ vọng gốc. Nhãn 2/2 toàn chỉ định làm sai nghĩa và còn có thể tiết lộ siêu dữ liệu; chỉ dùng nhãn phạm vi được cấp khi chính sách cho phép.
5. Khi mọi yêu cầu có kết cục hợp lệ gồm cả hủy được phê duyệt. Thành phần hủy đã được xử lý về vận hành nhưng không trở thành thành phần có kết quả, nên hai nhãn khác nhau.
6. Nguồn gốc chỉ ra bản tổng hợp được tạo từ phiên bản và hoạt động nào; nhật ký cho biết ai đã phát hành, truy cập, nhận, bị từ chối hay xử lý cập nhật. Cần cả hai để tái hiện bản cũ và theo dõi phân phối mà không vượt quyền hiện tại.
7. Quyết định hoàn chỉ cho phép xử lý, không chứng minh tiền đã rời đi thành công. Tương tự, phát hành đủ không chứng minh đã thu phần công nợ còn lại; phải đối soát bằng chứng giao dịch và sổ tài chính riêng.

</details>

## Checklist nghiệm thu

- [ ] Tập kỳ vọng có mã/phiên bản, nguồn phụ trách, thẩm quyền, bằng chứng phê duyệt và mốc hiệu lực; phần chưa nhận vẫn nằm trong phạm vi.
- [ ] Đơn vị đếm là mã thành phần khác nhau; thông điệp lặp, nhiều tệp hoặc nhiều phiên bản không làm tăng mẫu số/tử số sai.
- [ ] Tách nhận hợp lệ, xác nhận, phát hành, hiệu lực, quyền hiển thị và kết cục xử lý; mọi chỉ số ghi rõ phạm vi và mốc chốt.
- [ ] Người tổng hợp không được nâng trạng thái hoặc xác nhận thay nguồn; thiếu căn cứ thì có đầu mối/ngoại lệ rõ ràng.
- [ ] Ảnh chụp cố định các phiên bản nguồn, chính sách, bằng chứng phê duyệt và quan hệ với bản trước; không trỏ động vào “mới nhất”.
- [ ] Phân biệt mốc hiệu lực, tiếp nhận, chốt dữ liệu, phê duyệt/phát hành và giao nhận; không lấy giờ nhận quyết định phiên bản một cách máy móc.
- [ ] Quyền áp dụng trên nội dung lẫn siêu dữ liệu ở danh sách, tìm kiếm, thông báo, liên kết, bản in, tệp tải và bộ nhớ đệm; mở bản cũ vẫn kiểm tra quyền hiện tại.
- [ ] Thu hồi/sửa bản nguồn tạo quan hệ phiên bản và hành động cập nhật theo quyền; bản cũ không bị viết lại hoặc dùng lấp khoảng trống hiện hành.
- [ ] Nhánh hủy có quyết định, phạm vi mới liên kết phạm vi cũ, nhãn hủy khác nhãn có kết quả và cơ chế đối soát bản đến muộn; không trộn nhánh hoàn tất với nhánh hủy.
- [ ] Sổ phí, bên trả, thực thu, hoàn và công nợ đối soát được bằng chứng từ/giao dịch; không suy tiền từ tỷ lệ phát hành hoặc ghi hoàn trước bằng chứng thành công.
- [ ] Nguồn gốc và nhật ký đủ tái hiện phiên bản, vai trò, căn cứ, kết quả giao/truy cập và xử lý ngoại lệ; nhật ký cũng được bảo vệ theo quyền.
- [ ] Ca mẫu, bài tập và đầu ra chỉ chứa định danh, trạng thái, quan hệ và khoản tiền giả lập; không có nội dung hay suy luận chuyên môn y tế.

## Tổng kết

Kết quả từng phần là một trạng thái nghiệp vụ có kiểm soát, không phải bản thiếu tạm thời được trình bày tùy ý. Muốn quản lý đúng cần giữ được ba thứ song song: **phạm vi kỳ vọng có phiên bản**, **hiệu lực và thẩm quyền độc lập của từng thành phần**, **bản tổng hợp và góc nhìn được phân phối theo đúng quyền**.

Một bản tổng hợp tốt cho biết nó dựa trên phạm vi nào, gồm những phiên bản nào và còn giới hạn gì mà người nhận được phép biết. Nó không tự tạo kết quả còn thiếu, không nâng trạng thái của nguồn, không biến phần bị che thành phần không tồn tại và không suy diễn phí từ tỷ lệ hoàn tất.

Các tài liệu chuẩn được viện dẫn chỉ hỗ trợ phân biệt báo cáo, trạng thái, nguồn gốc và kiểm soát truy cập. Tập mã giả, cách chia thẩm quyền, chính sách phát hành, phép đếm và khoản tiền của ca học tập là mô hình nội bộ minh họa, cần được chủ sở hữu nghiệp vụ phê duyệt trước khi áp dụng trong một hệ thống thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức **FHIR R4, phiên bản 4.0.1**, được dùng cho mô hình dữ liệu và ý nghĩa trạng thái, không phải nguồn cho quy tắc tài chính hoặc thẩm quyền nội bộ của ca giả lập. Đây là phiên bản chuẩn được chọn để đối chiếu, không khẳng định là phiên bản FHIR mới nhất.

1. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra cứu ranh giới giữa báo cáo và các bản ghi được tham chiếu, giúp không đồng nhất bản tổng hợp với từng thành phần nguồn.
2. [HL7 FHIR R4 — DiagnosticReportStatus](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html): Tra cứu định nghĩa các trạng thái báo cáo; không gán mã trạng thái chuẩn chỉ bằng tỷ lệ đã nhận hoặc phát hành.
3. [HL7 FHIR R4 — Security Labels](https://hl7.org/fhir/R4/security-labels.html): Tra cứu vai trò của nhãn bảo mật trong khung chính sách; nhãn không tự thay thế quy tắc truy cập và nghĩa vụ xử lý.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc tạo/sửa phiên bản, tác nhân, hoạt động và tham chiếu phiên bản để tái hiện ảnh chụp.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu bản ghi sự kiện và mục đích nhật ký an ninh, hỗ trợ phân biệt truy vết tạo lập với lịch sử truy cập/phân phối.
