# Phân biệt giá niêm yết, giá hợp đồng và mức được bên chi trả chấp nhận

> **Trọng tâm bài học:** Tách giá niêm yết, giá hợp đồng và cơ sở phân bổ được bên chi trả chấp nhận, rồi truy từ từng lớp giá đến trách nhiệm từng bên và công nợ. **Nguyên tắc cốt lõi:** Mỗi giá phải có nguồn, phiên bản và mốc hiệu lực; phản hồi chấp nhận không chứng minh đã nhận tiền. Chênh lệch chưa có kết luận phải được giữ riêng, không tự chuyển sang người bệnh hoặc xóa lịch sử để ép số dư khớp.

## Mục tiêu học tập

- Phân biệt ba lớp giá bằng nguồn, đơn vị, phạm vi áp dụng và thời điểm xác định.
- Thiết kế các trường riêng cho cơ sở chấp nhận, trách nhiệm từng bên, khoản chưa phân bổ và tiền đã khớp.
- Tính đúng cầu nối giá của A, B, C và kiểm chứng đẳng thức trách nhiệm bằng tiền ròng cộng công nợ.
- Xử lý hủy dịch vụ đã tạm thu mà vẫn truy được dòng phí gốc, phê duyệt và khoản hoàn.
- Kiểm chứng phản hồi trùng, phản hồi thay thế và sửa kết quả không làm nhân đôi nghĩa vụ hoặc khoản tiền.
- Viết tiêu chí nghiệm thu cho chốt giá, phân bổ trách nhiệm và phân quyền xem thông tin giá/hồ sơ.

## 1. Ba con số phục vụ ba quyết định khác nhau

Một cơ sở y tế có thể niêm yết một dịch vụ với giá 500.000 đồng, áp dụng đơn giá 420.000 đồng theo một hợp đồng giả lập và nhận phản hồi rằng bên chi trả chỉ chấp nhận 360.000 đồng làm cơ sở phân bổ. Cả ba con số đều có thể đúng trong cùng một lượt sử dụng dịch vụ. Vấn đề nghiệp vụ là phải biết mỗi con số xuất hiện từ đâu, có hiệu lực khi nào và được dùng vào bước nào.

Nếu dùng 500.000 đồng để yêu cầu thanh toán dù hợp đồng áp dụng 420.000 đồng, hồ sơ đối chiếu sẽ sai căn cứ. Nếu coi 360.000 đồng là số tiền bên chi trả chắc chắn chuyển vào tài khoản, cơ sở có thể bỏ quên phần người bệnh chịu hoặc công nợ chưa thu. Nếu tự chuyển mọi khoản không được chấp nhận sang người bệnh, hệ thống có thể tạo một khoản phải thu chưa có căn cứ.

Bài học thuộc chương **Danh mục giá**, tập trung vào mô hình giá và đối chiếu trách nhiệm tài chính trong vận hành cơ sở y tế. Không bàn lại các kỹ thuật BA tổng quát, không xác định dịch vụ nào cần thực hiện về chuyên môn.

**Phạm vi của toàn bộ ví dụ:** mọi cơ sở, người bệnh, dịch vụ, hợp đồng, tỷ lệ, ngày tháng và số tiền dưới đây đều giả lập. Các quy tắc chia tiền được định nghĩa riêng để học và kiểm thử phần mềm. Chúng không đại diện biểu giá, luật, điều kiện bảo hiểm, quyền lợi thực tế hoặc hướng dẫn lập chứng từ pháp định. Ví dụ không hướng dẫn chẩn đoán, điều trị, tư vấn pháp lý hay thực hiện giao dịch thanh toán.

## 2. Định nghĩa rõ trước khi thiết kế trường dữ liệu

### 2.1. Giá niêm yết

Giá niêm yết là mức giá cơ sở công bố trong một bảng giá, cho một dịch vụ, đơn vị tính, địa điểm và khoảng hiệu lực xác định. Nó phục vụ tra cứu, thông tin giá và làm một căn cứ đối chiếu. Trong hệ thống giả lập của bài, bảng giá niêm yết không tự quyết định bên nào có trách nhiệm thanh toán.

Một dòng giá tối thiểu cần phân biệt:

- Dịch vụ nào, bằng mã nội bộ và phiên bản danh mục.
- Đơn vị nào: một lần, một gói hoặc một đơn vị dịch vụ đã định nghĩa.
- Giá áp dụng tại cơ sở hoặc khu vực nào.
- Đơn vị tiền tệ, hiệu lực từ và đến thời điểm nào.
- Phiên bản được phê duyệt và trạng thái được phép sử dụng.

Cùng tên hiển thị chưa chắc là cùng dịch vụ. Ngược lại, đổi tên hiển thị không phải lý do tự tạo một nghĩa vụ tài chính mới.

### 2.2. Giá hợp đồng

Giá hợp đồng là đơn giá áp dụng khi giao dịch thỏa điều kiện của một thỏa thuận đã xác định: bên tham gia, phạm vi dịch vụ, cơ sở cung cấp, thời điểm, đối tượng và đơn vị tính. Đó có thể là một bảng giá riêng, một mức cố định hoặc kết quả của công thức được hợp đồng cho phép.

Trong bài này, giá hợp đồng được cung cấp trực tiếp bằng số tiền cụ thể. Không suy ra giá đó bằng một tỷ lệ giảm chung từ bảng niêm yết. Chênh lệch giữa hai giá cần có tên và căn cứ riêng, không gọi chung là “phần bảo hiểm không trả”.

Ví dụ giá niêm yết 500.000 đồng và giá hợp đồng 420.000 đồng tạo ra chênh lệch 80.000 đồng. Theo giả định học tập, 80.000 đồng là điều chỉnh theo hợp đồng, không phải một khoản phải thu của người bệnh.

### 2.3. Mức được bên chi trả chấp nhận

“Mức chấp nhận” là một nhãn dễ gây hiểu sai. Trước khi tích hợp, phải thống nhất nó chỉ đại lượng nào:

| Đại lượng | Câu hỏi nó trả lời | Điều không được suy ra ngay |
|---|---|---|
| Số tiền yêu cầu đối chiếu | Cơ sở đề nghị xem xét bao nhiêu cho dòng dịch vụ? | Không đồng nghĩa toàn bộ được chấp nhận |
| Cơ sở phân bổ được chấp nhận | Bao nhiêu được dùng để tính trách nhiệm theo quy tắc đã thống nhất? | Không đồng nghĩa bên chi trả chịu toàn bộ |
| Trách nhiệm của bên chi trả đã xác nhận | Bên chi trả chịu bao nhiêu sau phân bổ? | Không đồng nghĩa đã thu tiền |
| Tiền thực nhận đã đối soát | Bao nhiêu tiền vào đã được khớp với khoản phải thu? | Không tự giải thích phần còn thiếu hoặc bị loại |

**Quy ước riêng của bài:** cụm “mức được chấp nhận” luôn là **cơ sở phân bổ được chấp nhận**, trước khi chia phần người bệnh và bên chi trả. Nếu một hệ thống đối tác dùng nhãn đó cho khoản được trả sau phân bổ, phải ánh xạ thành trường khác; không tái sử dụng trường chỉ vì tên giống nhau.

Phản hồi có thể đang dự kiến, chờ bổ sung, chấp nhận một phần, từ chối hoặc được thay thế bởi một phiên bản mới. Chưa có phản hồi là **chưa biết**, không phải chấp nhận bằng 0. Dữ liệu chấp nhận phải gắn với dòng dịch vụ, yêu cầu, nguồn phản hồi, trạng thái và phiên bản cụ thể.

### 2.4. Bảng so sánh dùng trong thiết kế

| Thuộc tính | Giá niêm yết | Giá hợp đồng | Mức được chấp nhận |
|---|---|---|---|
| Nguồn | Bảng giá cơ sở đã phê duyệt | Hợp đồng và phụ lục có hiệu lực | Phản hồi có nguồn và trạng thái của bên chi trả |
| Thời điểm biết | Có thể biết trước đặt lịch | Biết khi xác định được hợp đồng áp dụng | Có thể chỉ biết sau khi gửi yêu cầu |
| Dạng thường gặp | Đơn giá theo đơn vị | Đơn giá hoặc kết quả công thức | Số tiền trên một dòng hoặc phạm vi được phản hồi rõ |
| Phạm vi kiểm tra | Cơ sở, dịch vụ, đơn vị, hiệu lực | Thêm đối tượng, bên tham gia, điều kiện hợp đồng | Thêm yêu cầu, dòng dịch vụ, lý do và phiên bản xử lý |
| Có tự tạo khoản phải thu người bệnh? | Không | Không, cần quy tắc phân bổ | Không, cần trách nhiệm và căn cứ riêng |
| Có chứng minh tiền đã thu? | Không | Không | Không |

Các đơn giá chỉ so sánh trực tiếp được khi cùng dịch vụ, đơn vị, tiền tệ và điều kiện. Trước khi đối chiếu mức chấp nhận theo dòng với đơn giá, phải nhân đơn giá với số lượng hợp lệ và xét các điều chỉnh liên quan. Quan hệ “niêm yết ≥ hợp đồng ≥ chấp nhận” đúng với bộ số liệu dưới đây, không phải quy luật áp dụng cho mọi hệ thống.

## 3. Giữ đúng đối tượng xuyên suốt luồng vận hành

Mỗi tầng của hành trình có vai trò khác nhau:

| Đối tượng | Vai trò trong bài | Khóa liên kết cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người sử dụng dịch vụ | Mã hồ sơ và lịch sử liên kết định danh |
| Lịch hẹn | Giữ chỗ và thời điểm dự kiến | Mã lịch, cơ sở, khung giờ, trạng thái |
| Lượt khám | Ghi nhận lần tiếp nhận và vận hành thực tế | Mã lượt, mã hồ sơ, các lịch liên quan |
| Chỉ định dịch vụ | Yêu cầu cung cấp một dịch vụ cụ thể | Mã chỉ định, mã lượt, mã dịch vụ, số lượng |
| Kết quả | Đầu ra nghiệp vụ của dịch vụ, có thể có nhiều phiên bản | Mã kết quả, phiên bản, chỉ định gốc |
| Dòng tính phí | Đơn vị theo dõi giá và trách nhiệm tiền | Mã dòng tính phí, chỉ định, ảnh chụp giá áp dụng |
| Dòng yêu cầu bên chi trả | Đơn vị gửi đi để đối chiếu tài chính | Mã yêu cầu, mã dòng, dòng tính phí nguồn |
| Khoản thu hoặc hoàn | Sự kiện tiền được ghi nhận và khớp | Mã giao dịch, dòng phân bổ, tham chiếu gốc |

Lịch hẹn không mặc nhiên là một dịch vụ đã thực hiện. Tạo hai lịch trùng không phải căn cứ tạo hai dòng thu. Một lượt khám có nhiều chỉ định và nhiều dòng tính phí. Một kết quả sửa đổi có thể vẫn thuộc cùng một chỉ định và cùng một dòng tính phí. Dùng một mã chung cho tất cả các đối tượng sẽ làm mờ cả quyền truy cập lẫn trách nhiệm tài chính.

Trong bài, giá được chốt tại thời điểm dòng dịch vụ được xác nhận tính phí, theo quy tắc giả lập của hợp đồng. Giá báo khi đặt lịch là dự toán có ghi nguồn và thời hạn. Nếu giá thay đổi trước khi chốt, nhân viên có thẩm quyền phải xử lý chênh lệch và xác nhận thông tin theo quy trình mô phỏng; không âm thầm ghi đè dự toán cũ.

## 4. Luồng xác định giá và ghi nhận trách nhiệm

```mermaid
flowchart TD
    A["Chỉ định và dòng dịch vụ có định danh"] --> B["Kiểm tra mã dịch vụ, đơn vị và số lượng"]
    B --> C["Tra phiên bản giá niêm yết"]
    C --> D{"Có hợp đồng áp dụng rõ ràng?"}
    D -- Chưa rõ --> X["Chờ xác minh, không suy đoán giá hợp đồng"]
    D -- Có --> E["Chốt ảnh giá hợp đồng và căn cứ"]
    E --> F["Gửi yêu cầu đối chiếu phù hợp"]
    F --> G["Nhận phản hồi có mã và phiên bản"]
    G --> H["Phân biệt cơ sở chấp nhận với tiền bên chi trả chịu"]
    H --> I{"Chênh lệch đã có hướng xử lý?"}
    I -- Chưa --> Y["Treo phần tranh chấp hoặc chưa phân bổ"]
    I -- Có --> J["Ghi trách nhiệm từng bên và khoản điều chỉnh"]
    J --> K["Khớp khoản thu, khoản hoàn và công nợ còn lại"]
```

Tại mỗi nhánh chờ, cần lưu người phụ trách, lý do, dữ liệu thiếu và bước tiếp theo. Không đổi “chưa xác định” thành “người bệnh chịu” để làm tổng báo cáo bằng nhau.

Nếu có nhiều hợp đồng cùng có vẻ phù hợp, hệ thống áp dụng quy tắc ưu tiên đã phê duyệt hoặc chặn để xác minh. Không tự chọn giá thấp nhất, giá mới nhất hoặc giá niêm yết làm phương án cuối khi chưa có căn cứ.

### 4.1. Các trường nên tách biệt

Ví dụ mô hình dữ liệu cho một dòng dịch vụ, không phải mẫu chứng từ thật:

```text
charge_line_id                Định danh dòng tính phí
patient_record_id             Hồ sơ người bệnh được liên kết
encounter_id / order_id        Lượt khám / chỉ định nguồn
service_id / service_version  Mã và phiên bản dịch vụ
quantity / unit / currency    Số lượng / đơn vị / tiền tệ
price_anchor_at               Thời điểm được chọn để xác định giá
list_price_version            Phiên bản bảng giá niêm yết
listed_unit_price             Đơn giá niêm yết được chụp tại thời điểm chốt
contract_id / contract_version Hợp đồng và phiên bản áp dụng
contract_unit_price           Đơn giá hợp đồng được chụp tại thời điểm chốt
requested_amount              Số tiền yêu cầu đối chiếu
response_id / response_version Định danh và phiên bản phản hồi
accepted_basis_amount         Cơ sở phân bổ được chấp nhận, có thể chưa biết
payer_responsibility          Phần bên chi trả chịu đã được xác nhận
patient_responsibility        Phần người bệnh chịu có căn cứ
facility_adjustment           Khoản giảm do cơ sở chịu đã được phê duyệt
unresolved_difference         Khoản chênh lệch chưa có kết luận
allocation_rule_version       Phiên bản quy tắc chia trách nhiệm
status / reason / audit_ref   Trạng thái, lý do và tham chiếu lưu vết
```

Khoản thu, khoản hoàn và việc khớp tiền nằm ở các bản ghi riêng, liên kết về dòng tính phí. Không ghi đè `payer_responsibility` bằng số tiền bên chi trả vừa chuyển. Nếu chuyển thiếu, phần chưa khớp vẫn cần đối chiếu, trừ khi có một điều chỉnh trách nhiệm được phê duyệt riêng.

### 4.2. Ba nhóm trạng thái độc lập

- **Giá:** dự toán → đã chốt → được điều chỉnh bằng phiên bản hoặc bản ghi điều chỉnh.
- **Đối chiếu bên chi trả:** chưa gửi → đã gửi → chờ bổ sung / có phản hồi → kết luận hoặc phản hồi thay thế.
- **Tiền:** chưa thu → đã thu một phần / đã thu đủ → phát sinh hoàn → đã hoàn và khớp.

Một dòng có thể đã chốt giá, chưa có phản hồi và đã nhận một khoản tạm thu. Không ép tất cả thành trạng thái “đã thanh toán”. Trong toàn bài, “đã thu” và “đã hoàn” là dữ kiện mô phỏng dùng để kiểm tra sổ, không phải yêu cầu thực hiện thanh toán.

## 5. Ví dụ hoàn chỉnh: cùng lượt, ba lớp giá

### 5.1. Dữ kiện và giả định đóng

Cơ sở giả lập **An Bình Mô Phỏng**, người bệnh **NB-DEMO-026** và bên chi trả **PAY-DEMO-A** được dùng cho một lượt **LK-DEMO-026** ngày giả lập 10/04/2030. Các dịch vụ A, B, C chỉ là nhãn dữ liệu kiểm thử, không nêu nhu cầu hay chỉ dẫn chuyên môn.

Giả định của riêng bộ dữ liệu:

1. Đơn vị tiền là VND. Mỗi dòng có số lượng 1; các số đều là số nguyên đồng. Không xét thuế, phụ phí, tỷ giá hoặc quy tắc làm tròn phát sinh.
2. Bảng niêm yết `BG-NY-v3` và hợp đồng `HD-DEMO-v2` cùng có hiệu lực tại thời điểm chốt. Giá hợp đồng không thay đổi khi nhận phản hồi.
3. Số tiền yêu cầu đối chiếu bằng giá hợp đồng nhân số lượng đối với dòng còn hiệu lực.
4. Với dòng A và B, bên chi trả chịu 80% cơ sở phân bổ được chấp nhận; người bệnh chịu 20%. Đây chỉ là tỷ lệ giả lập, không phải tỷ lệ bảo hiểm ngoài đời.
5. Chênh lệch niêm yết so với hợp đồng không thu của người bệnh. Chênh lệch hợp đồng so với mức chấp nhận phải chờ xác minh. Trong kết luận cuối của riêng ca A, khoản đó được phê duyệt giảm do cơ sở chịu, không chuyển sang người bệnh.
6. Dịch vụ C bị hủy trước khi thực hiện, không phát sinh phí hủy theo giả định. C chưa được gửi yêu cầu cho bên chi trả và không có kết quả. Khoản tạm thu của người bệnh cho C là 250.000 đồng, chưa phân bổ cho A hoặc B.
7. Tại thời điểm chốt sổ ví dụ, khoản hoàn C đã được khớp; A và B không bị hủy, không bị giảm số lượng.

| Dòng dịch vụ | Niêm yết | Hợp đồng | Mức chấp nhận cuối | Trạng thái cuối |
|---|---:|---:|---:|---|
| A | 500.000 | 420.000 | 360.000 | Còn hiệu lực, đã có phản hồi |
| B | 800.000 | 700.000 | 700.000 | Còn hiệu lực, đã có phản hồi |
| C | 300.000 | 250.000 | Không áp dụng sau hủy | Hủy trước thực hiện, hoàn tạm thu |

“Không áp dụng sau hủy” khác với “bên chi trả từ chối, chấp nhận 0”. Không tạo một phản hồi từ chối giả cho C chỉ để điền đủ ô.

### 5.2. Dòng A: giải thích từng khoảng chênh

```text
Niêm yết một đơn vị                       500.000
Điều chỉnh theo hợp đồng                  -80.000
Số tiền theo hợp đồng                     420.000

Cơ sở phân bổ được chấp nhận              360.000
Phần còn chờ xử lý lúc nhận phản hồi       60.000

Bên chi trả chịu: 360.000 x 80%            288.000
Người bệnh chịu:  360.000 x 20%             72.000
```

Ngay khi nhận phản hồi, 60.000 đồng chưa được coi là khoản phải thu của bất kỳ bên nào chỉ từ việc phép trừ cho ra số dương. Hồ sơ xử lý phải trả lời: đây là lỗi ánh xạ, chứng từ thiếu, phần đang tranh chấp hay khoản giảm đã có căn cứ? Bài giả định kết luận cuối là cơ sở chịu 60.000 đồng và người có quyền đã phê duyệt điều chỉnh.

Kiểm tra cuối dòng A:

```text
420.000 = 288.000 + 72.000 + 60.000
          bên chi trả + người bệnh + điều chỉnh cơ sở chịu

500.000 = 80.000 + 60.000 + 288.000 + 72.000
          chênh niêm yết/hợp đồng + các thành phần sau đó
```

Khoản 80.000 và khoản 60.000 có hai căn cứ khác nhau. Gộp chúng thành “bảo hiểm thiếu 140.000” sẽ làm sai ý nghĩa hợp đồng và sai báo cáo đối chiếu.

### 5.3. Dòng B và C

Với B, mức chấp nhận bằng 700.000 đồng theo hợp đồng. Bên chi trả chịu 560.000 đồng, người bệnh chịu 140.000 đồng. Chênh lệch niêm yết 100.000 đồng là điều chỉnh theo hợp đồng; không có khoản chưa phân bổ cuối kỳ.

Với C, giữ bản ghi giá hợp đồng ban đầu 250.000 đồng và tạo nghiệp vụ hủy có lý do, người phê duyệt, thời điểm, tham chiếu dòng gốc. Theo giả định, toàn bộ nghĩa vụ của C được đảo về 0. Khoản tạm thu 250.000 đồng trở thành khoản phải hoàn cho người bệnh và sau đó được khớp với sự kiện hoàn giả lập 250.000 đồng.

Không xóa dòng C hoặc sửa số tạm thu cũ thành 0. Nếu chỉ sửa giá về 0 mà không xử lý khoản tiền đã nhận, báo cáo tiền vẫn thừa 250.000 đồng và không giải thích được cơ sở đang giữ tiền cho ai.

### 5.4. Cầu nối từ giá niêm yết đến trách nhiệm cuối

| Bước đối chiếu | Số tiền VND | Giải thích |
|---|---:|---|
| Tổng niêm yết A + B + C | 1.600.000 | 500.000 + 800.000 + 300.000 |
| Trừ chênh lệch niêm yết/hợp đồng | 230.000 | 80.000 + 100.000 + 50.000 |
| Tổng theo hợp đồng trước hủy | 1.370.000 | Tổng giá hợp đồng của ba dòng |
| Trừ giá trị hợp đồng của C đã hủy | 250.000 | Nghĩa vụ của C về 0 |
| Tổng theo hợp đồng còn hiệu lực | 1.120.000 | A 420.000 + B 700.000 |
| Trừ điều chỉnh cơ sở chịu của A | 60.000 | Đã có phê duyệt trong ví dụ |
| Tổng trách nhiệm tài chính cuối | 1.060.000 | Bên chi trả + người bệnh |

Ở bộ số liệu này, tổng trách nhiệm cuối tình cờ bằng tổng cơ sở phân bổ được chấp nhận của A và B. Không dùng sự trùng nhau đó để bỏ các trường riêng. Một trường hợp khác có phần ngoài cơ sở chấp nhận được phân bổ hợp lệ sẽ cho kết quả khác.

### 5.5. Sổ trách nhiệm và công nợ

Sau các phê duyệt giả lập, sổ trách nhiệm theo dòng phải giải thích được các thành phần sau:

| Dòng | Giá trị hợp đồng còn hiệu lực | Bên chi trả chịu | Người bệnh chịu | Cơ sở giảm đã duyệt | Chưa phân bổ |
|---|---:|---:|---:|---:|---:|
| A | 420.000 | 288.000 | 72.000 | 60.000 | 0 |
| B | 700.000 | 560.000 | 140.000 | 0 | 0 |
| C | 0 | 0 | 0 | 0 | 0 |
| **Tổng** | **1.120.000** | **848.000** | **212.000** | **60.000** | **0** |

Khoản hủy C là điều chỉnh đảo giá trị dịch vụ ban đầu, được trình bày ở cầu nối phía trên, không cộng lần nữa vào cột cơ sở giảm 60.000 đồng. Sổ này là mô hình đối chiếu nghiệp vụ; cách hạch toán kế toán và chứng từ thực tế nằm ngoài phạm vi bài.

Giả sử dữ liệu khớp tiền cuối kỳ được cung cấp như sau:

- Người bệnh đã nộp tạm thu C 250.000 đồng và được hoàn đúng 250.000 đồng.
- Người bệnh đã nộp riêng phần trách nhiệm A+B là 212.000 đồng.
- Bên chi trả có khoản thực nhận đã khớp 600.000 đồng: phân bổ 288.000 đồng cho A, 312.000 đồng cho B.
- Không có khoản tiền chưa khớp hoặc khoản thu khác trong ca.

| Đối tượng | Trách nhiệm cuối | Tiền vào đã khớp | Tiền hoàn đã khớp | Tiền ròng | Phải thu còn lại |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 212.000 | 462.000 | 250.000 | 212.000 | 0 |
| Bên chi trả | 848.000 | 600.000 | 0 | 600.000 | 248.000 |
| **Tổng** | **1.060.000** | **1.062.000** | **250.000** | **812.000** | **248.000** |

Kiểm tra: `1.060.000 = 812.000 + 248.000`. Bên chi trả còn nợ ở dòng B `560.000 − 312.000 = 248.000`; dòng A đã khớp đủ. Không lấy 600.000 đồng thực nhận làm “mức được chấp nhận mới”, không tự chuyển 248.000 đồng sang người bệnh và không coi 1.062.000 đồng tiền vào là trách nhiệm cuối vì số đó chưa trừ hoàn.

### 5.6. Bộ quy tắc đầu ra và tiêu chí nghiệm thu

Bộ sản phẩm nghiệp vụ của ca gồm ảnh chụp giá từng dòng, cầu nối tại mục 5.4, hai sổ tại mục 5.5 và các quy tắc dưới đây. Chúng kết nối từ chốt giá đến hủy/điều chỉnh, phân bổ và khớp tiền; không phải yêu cầu thực hiện giao dịch thật.

| Mã | Điều kiện trong dữ liệu giả lập | Đầu ra phải ghi nhận và giữ lại |
|---|---|---|
| QT-01 | A, B, C có đủ căn cứ áp dụng giá | Lưu riêng giá niêm yết, giá hợp đồng, số lượng 1, VND, mốc chốt và nguồn `BG-NY-v3` / `HD-DEMO-v2`; không tra giá hiện tại để thay lịch sử |
| QT-02 | A nhận cơ sở chấp nhận 360.000, khoản 60.000 chưa có kết luận | Phân bổ 288.000 bên chi trả và 72.000 người bệnh; treo 60.000, chưa ghi khoản đó vào bên chịu nào |
| QT-03 | Người có quyền duyệt cơ sở chịu 60.000 của A | Tạo điều chỉnh có tham chiếu dòng A, quyết định và người duyệt; phần treo về 0, không tăng phần người bệnh |
| QT-04 | C được duyệt hủy, chưa thực hiện, đã tạm thu 250.000 | Đảo nghĩa vụ dịch vụ 250.000; tạo nghĩa vụ hoàn cùng số tiền; giữ cả sự kiện thu, phê duyệt và sự kiện hoàn đã khớp, không giả tạo phản hồi bên chi trả |
| QT-05 | Dữ liệu cuối kỳ xác nhận bên chi trả đã khớp 600.000 | Phân bổ A 288.000 và B 312.000; trách nhiệm vẫn 848.000, còn phải thu B 248.000 |
| QT-06 | Nhận lại cùng mã sự kiện hoặc chỉ thay phiên bản kết quả B | Giữ dấu vết tiếp nhận; không tạo thêm nghĩa vụ, khoản giảm, khoản hoàn hoặc dòng phí từ việc lặp sự kiện hay tăng phiên bản kết quả |

**Vì sao chọn thiết kế này:**

1. Tách giá và nguồn hiệu lực giúp giải thích riêng 80.000 chênh niêm yết/hợp đồng và 60.000 chờ xử lý của A; gộp hai khoản sẽ mất căn cứ phê duyệt.
2. Tách cơ sở chấp nhận khỏi phần từng bên chịu ngăn lấy 360.000 làm toàn bộ khoản bên chi trả nợ, trong khi tỷ lệ giả lập chỉ cho kết quả 288.000.
3. Tách nghĩa vụ khỏi sự kiện thu/hoàn giữ được công nợ 248.000 dù bên chi trả mới khớp 600.000; đồng thời giải thích vì sao tiền vào 1.062.000 khác tiền ròng 812.000.
4. Giữ định danh dòng phí và quan hệ phiên bản bảo vệ lịch sử khi hủy C, sửa kết quả B hoặc gộp hồ sơ trùng; mỗi quyết định vẫn truy về đối tượng gốc thay vì sao chép giao dịch.

**Tiêu chí nghiệm thu có thể kiểm thử bằng dữ liệu giả lập:**

- **AC-01:** Cho A đã chốt 420.000 và nhận cơ sở chấp nhận 360.000, khi chưa có quyết định về chênh lệch, thì sổ hiển thị 288.000 / 72.000 / 60.000 chưa phân bổ; không tăng phần người bệnh thành 132.000.
- **AC-02:** Cho C có tạm thu 250.000, khi hủy được duyệt và sự kiện hoàn đã khớp, thì nghĩa vụ C về 0 và thu ròng C bằng 0; gửi lại cùng mã sự kiện hoàn không làm tổng hoàn thành 500.000.
- **AC-03:** Cho các quyết định và khớp tiền cuối kỳ của ca, khi lập báo cáo, thì tổng trách nhiệm là 1.060.000, tiền ròng 812.000, công nợ 248.000 và tổng chưa phân bổ bằng 0; không cộng thêm khoản hủy C vào khoản giảm cơ sở chịu 60.000.
- **AC-04:** Cho kết quả B đổi từ `KQ-B-v1` sang `KQ-B-v2` mà không thêm dịch vụ hoặc số lượng, khi tính lại màn hình đối chiếu, thì giá và trách nhiệm của B không đổi; hai phiên bản vẫn liên kết chỉ định/dòng phí gốc và chỉ nội dung được phép mới được phát hành.

**Nhánh ngoại lệ:** Nếu có hai hợp đồng cùng phù hợp hoặc phản hồi không xác định được dòng nguồn, không chạy tiếp QT-02 bằng giá đoán. Đưa hồ sơ vào hàng chờ có lý do và người xử lý; lưu thông điệp gốc nhưng chưa ghi trách nhiệm mới. Nếu C đã được thực hiện, điều kiện hủy miễn phí của ca không còn đúng: chặn áp dụng QT-04 và chuyển xử lý theo quy tắc giả lập được duyệt riêng, không tự kết luận có hay không có phí hủy.

## 6. Lưu phiên bản để giải thích được quyết định cũ

### 6.1. Ảnh chụp giá và nguồn hiệu lực

Dòng A cần giữ `BG-NY-v3`, `HD-DEMO-v2`, thời điểm chốt, giá 500.000 và 420.000 đồng, số lượng 1, người hoặc tác vụ chốt giá. Nếu ngày hôm sau bảng niêm yết có phiên bản mới, việc mở lại màn hình lượt cũ không được làm giá cũ thay đổi.

Tra cứu bảng giá hiện tại để trình bày lại lịch sử sẽ gây lỗi: người xem tưởng giá được chốt theo phiên bản mới, dù mọi phê duyệt và khoản thu đã dựa trên phiên bản cũ. Nếu có quyết định áp dụng hồi tố trong tình huống mô phỏng khác, phải tạo điều chỉnh có phạm vi và phê duyệt, không chạy lại âm thầm toàn bộ lượt.

### 6.2. Phản hồi được thay thế

Nếu có một phản hồi mới cho A, lưu phiên bản cũ và quan hệ “thay thế”. Chỉ phiên bản có hiệu lực được dùng cho số dư hiện hành; không cộng các lần phản hồi như hai lần cung cấp dịch vụ.

Cần tách ba việc:

1. Lưu được thông điệp đã nhận để giải thích lịch sử.
2. Xác định phản hồi đó là bản trùng, bản cũ đến muộn hay phiên bản mới có hiệu lực.
3. Phê duyệt các chênh lệch nghĩa vụ và khoản điều chỉnh cần ghi nhận.

Nhận lại cùng mã phản hồi hoặc cùng mã sự kiện không được tạo thêm khoản phải thu, khoản giảm hay khoản hoàn. Khi có phản hồi sai, không sửa trực tiếp trường tổng rồi bỏ qua dấu vết dòng.

### 6.3. Phân biệt sửa kết quả với sửa giá

Giả sử kết quả của B có phiên bản `KQ-B-v1` rồi được điều chỉnh thành `KQ-B-v2`. Nếu chỉ nội dung kết quả thay đổi, không có dịch vụ mới hoặc thay đổi số lượng, hệ thống không được tự thu B thêm một lần. Cần giữ liên kết cả hai phiên bản với chỉ định và dòng tính phí gốc, đồng thời chỉ phát hành phiên bản được phép theo quyền truy cập.

Nếu một sự kiện sửa kết quả kéo theo xử lý tài chính theo quy tắc giả lập khác, đó phải là nghiệp vụ điều chỉnh có căn cứ, không được suy ra tự động từ số lượng phiên bản kết quả. Bài không đưa ra tiêu chí chuyên môn để sửa kết quả.

## 7. Quyền truy cập và phê duyệt gắn với từng lớp giá

| Vai trò giả lập | Cần được làm | Không tự được làm |
|---|---|---|
| Nhân viên đặt lịch/tiếp nhận | Xem dự toán phù hợp, kiểm tra định danh và lịch trùng | Sửa đơn giá hợp đồng hoặc kết luận bên chi trả chịu |
| Quản trị danh mục giá | Soạn phiên bản giá trong phạm vi cơ sở được giao | Tự phê duyệt thay đổi do chính mình soạn nếu quy trình yêu cầu tách vai |
| Người duyệt giá/hợp đồng | Duyệt hiệu lực, phạm vi và quy tắc theo thẩm quyền | Sửa lịch sử khoản thu đã khớp để che chênh lệch |
| Nhân sự đối chiếu bên chi trả | Gửi yêu cầu, ghi nhận phản hồi, xử lý ánh xạ, lập hồ sơ chênh lệch | Chuyển phần bị loại sang người bệnh khi thiếu căn cứ |
| Thu ngân | Xem khoản được phép thu/hoàn và ghi nhận sự kiện tiền theo quyền | Sửa mức chấp nhận để ép bằng số thực thu |
| Người duyệt điều chỉnh/hoàn | Phê duyệt lý do, số tiền, tham chiếu và phạm vi được giao | Xóa giao dịch cũ hoặc bỏ qua kiểm tra đã hoàn |
| Người bệnh | Xem thông tin và trách nhiệm của mình được phép công bố | Xem dữ liệu người khác hoặc bảng giá hợp đồng nội bộ không được cấp quyền |
| Người kiểm tra | Đọc chuỗi giá, quyết định, phản hồi và khớp tiền theo phạm vi | Chỉnh nguồn lịch sử trong lúc kiểm tra |

Bên chi trả chỉ được truy cập các dữ liệu cần cho hồ sơ của họ theo phạm vi đã được cấp, không mặc nhiên đọc toàn bộ hồ sơ người bệnh hoặc toàn bộ hợp đồng với các bên khác. Màn hình tài chính không phải lý do tự động cấp quyền xem mọi nội dung kết quả. Nhật ký cần chỉ rõ ai đã xem hoặc thay đổi dữ liệu nhạy cảm trong các tác vụ được yêu cầu theo dõi.

Việc gộp hai hồ sơ người bệnh trùng cần người có quyền xác minh và phê duyệt, có lưu quan hệ mã cũ/mã đích và dấu vết. Nó không được tạo lại A, B, C, cộng hai lần khoản thu hoặc tính lại giá. Khóa dòng tính phí, chỉ định và giao dịch phải còn truy được sau khi liên kết hồ sơ được điều chỉnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Một trường `price` chứa lần lượt cả ba mức | Mất căn cứ giá và không giải thích được chênh lệch | Tách loại giá, nguồn, phiên bản và thời điểm |
| Dùng giá hợp đồng theo tên dịch vụ gần giống | Áp sai mã, đơn vị hoặc phạm vi hợp đồng | Dùng ánh xạ mã có phiên bản, đưa trường hợp chưa rõ vào hàng chờ |
| Chưa có phản hồi nhưng lưu mức chấp nhận 0 | Báo cáo nhầm từ chối hoặc giảm trách nhiệm quá sớm | Dùng giá trị chưa biết kèm trạng thái, không giả lập phản hồi |
| Chấp nhận 360.000 nên ghi bên chi trả nợ 360.000 | Bỏ qua quy tắc chia 80/20 của ví dụ | Ghi riêng cơ sở chấp nhận và trách nhiệm 288.000/72.000 |
| Tự đẩy 60.000 của A sang người bệnh | Tạo khoản thu không đúng giả định | Treo chênh lệch, xử lý theo căn cứ và phê duyệt |
| Bên chi trả chuyển 600.000 nên giảm trách nhiệm còn 600.000 | Mất công nợ 248.000 | Tách nghĩa vụ với tiền đã khớp, giữ số dư còn lại |
| C bị hủy nên xóa cả dòng và khoản tạm thu | Không giải thích được tiền đã nhận và phải hoàn | Giữ dòng gốc, nghiệp vụ hủy, nghĩa vụ hoàn và sự kiện hoàn |
| Sửa kết quả sinh thêm dòng thu B | Thu trùng dù không có dịch vụ mới | Giữ định danh chỉ định/dòng phí ổn định qua phiên bản kết quả |
| Gộp hồ sơ làm sao chép các dòng tài chính | Nhân đôi trách nhiệm hoặc tiền đã thu | Đổi liên kết có kiểm soát, không sao chép giao dịch |
| Dùng tổng tiền vào thay tổng trách nhiệm cuối | Bỏ qua tiền hoàn hoặc tiền chưa khớp | Đối chiếu cả nghĩa vụ, thu, hoàn, tiền ròng và công nợ |

## Bài thực hành

Bốn bài sau là bốn bộ dữ liệu giả lập độc lập. Không cộng giữa các bài hoặc vào ca A/B/C. Mỗi bài dùng VND, số nguyên đồng, không thuế/phụ phí và không phải chỉ dẫn thu/hoàn thực tế.

### Bài 1. Đối chiếu đơn giá với số tiền theo dòng

Dòng `E-DEMO` có số lượng 2 đơn vị, giá niêm yết 200.000/đơn vị và giá hợp đồng 180.000/đơn vị. Cơ sở chấp nhận cuối của **cả dòng** là 320.000. Quy tắc giả lập: bên chi trả chịu 75% cơ sở chấp nhận, người bệnh chịu 25%; khoản chênh hợp đồng/chấp nhận 40.000 đã được duyệt cơ sở chịu. Chưa có khoản thu hoặc hoàn.

**Đầu ra:** Lập một dòng đối chiếu gồm tổng niêm yết, tổng hợp đồng, hai loại chênh, trách nhiệm hai bên và tiền ròng. Viết đẳng thức kiểm tra từ tổng hợp đồng; chỉ ra lỗi nếu lấy 180.000 trừ 320.000 để tính chênh.

### Bài 2. Giữ khoản chờ xác minh trước khi phân bổ

Dùng một ca mới, không cộng vào số liệu A, B, C. Dòng dịch vụ **D-DEMO** có số lượng 1, đơn vị một lần, tiền tệ VND:

- Giá niêm yết: 900.000 đồng.
- Giá hợp đồng: 760.000 đồng.
- Cơ sở phân bổ được chấp nhận cuối: 700.000 đồng.
- Theo quy tắc giả lập của ca D, bên chi trả chịu 70% cơ sở chấp nhận, người bệnh chịu 30%.
- Khoản 60.000 đồng giữa hợp đồng và cơ sở chấp nhận đang chờ xác minh, chưa có quyết định chuyển cho người bệnh hay giảm do cơ sở chịu.
- Không có dịch vụ bị hủy, không có khoản thu, hoàn hoặc điều chỉnh nào khác.

Yêu cầu:

1. Tách chênh lệch niêm yết/hợp đồng, cơ sở chấp nhận, phần bên chi trả, phần người bệnh và phần chưa phân bổ.
2. Giải thích vì sao chưa được ghi người bệnh chịu 270.000 đồng.
3. Nêu dữ liệu cần có để xử lý 60.000 đồng còn treo mà không sửa mất lịch sử.
4. Giả sử sau đó có quyết định giả lập hợp lệ rằng cơ sở chịu toàn bộ khoản treo. Cập nhật sổ trách nhiệm, chưa ghi bất kỳ khoản thu tiền nào.

### Bài 3. Hủy dịch vụ đã thu một phần

Dòng `F-DEMO` có giá niêm yết 350.000, giá hợp đồng 300.000, số lượng 1. Theo giả định riêng, ban đầu người bệnh chịu toàn bộ 300.000; chưa có yêu cầu bên chi trả, chưa có kết quả. Sổ tiền giả lập đã khớp khoản thu `THU-F-01` là 180.000. Sau đó dịch vụ bị hủy trước thực hiện, được duyệt không phí hủy và được duyệt hoàn toàn bộ tiền đã nhận. Sự kiện `HOAN-F-01` trị giá 180.000 được cung cấp ở trạng thái đã hoàn và khớp, rồi được gửi lặp lại nguyên mã.

**Đầu ra:** Lập bảng trước hủy, sau duyệt hủy nhưng chưa hoàn và sau hoàn, phân biệt nghĩa vụ dịch vụ, tiền ròng, phải thu người bệnh và nghĩa vụ hoàn chưa tất toán. Chỉ ra bản ghi cần giữ và kết quả khi nhận bản lặp; không thực hiện thanh toán.

### Bài 4. Phản hồi thay thế, quyền truy cập và giữ liên kết

Dòng `G-DEMO` có giá hợp đồng cố định 500.000, số lượng 1. Phản hồi `PH-G-v1` cho cơ sở chấp nhận 400.000, tỷ lệ bên chi trả/người bệnh 80/20; 100.000 chênh đã được duyệt cơ sở chịu. Dữ liệu giả lập xác nhận đã khớp 320.000 từ bên chi trả và 80.000 từ người bệnh. Sau xác minh, `PH-G-v2` thay thế v1, cho cơ sở chấp nhận 450.000; tỷ lệ giữ nguyên, khoản cơ sở chịu mới 50.000 được duyệt thay thế khoản 100.000 cũ. Không có khoản thu mới. Kết quả `KQ-G-v2` chỉ sửa nội dung, cùng chỉ định và số lượng. Nhân viên đặt lịch không được cấp quyền xem hợp đồng nội bộ hoặc nội dung kết quả. Việc gộp hai hồ sơ trùng của người bệnh đã được người có quyền phê duyệt.

**Đầu ra:** Lập đối chiếu trước/sau gồm nghĩa vụ mỗi bên, khoản giảm cơ sở chịu, tiền ròng và còn phải thu. Viết tối thiểu bốn tiêu chí nghiệm thu, phủ phản hồi thay thế/đến muộn, sửa kết quả, phân quyền và gộp hồ sơ; chỉ rõ định danh gốc cùng các phê duyệt phải truy được. Không suy ra chỉ định chuyên môn từ việc có phiên bản kết quả.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

### Đáp án bài 1

Tổng niêm yết là `2 × 200.000 = 400.000`, tổng hợp đồng `2 × 180.000 = 360.000`. Chênh niêm yết/hợp đồng 40.000; chênh hợp đồng/cơ sở chấp nhận 40.000 đã được duyệt cơ sở chịu. Bên chi trả chịu `320.000 × 75% = 240.000`; người bệnh chịu 80.000. Kiểm tra `360.000 = 240.000 + 80.000 + 40.000`. Chưa thu/hoàn nên tiền ròng 0 và tổng còn phải thu 320.000. Phép trừ 180.000 − 320.000 sai vì trộn đơn giá với số tiền của cả dòng; cần quy về cùng số lượng trước.

### Đáp án bài 2

- Chênh lệch niêm yết/hợp đồng: `900.000 − 760.000 = 140.000` đồng, không phải khoản người bệnh chịu theo dữ kiện đã cho.
- Bên chi trả chịu: `700.000 × 70% = 490.000` đồng.
- Người bệnh chịu đã có căn cứ: `700.000 × 30% = 210.000` đồng.
- Chênh lệch chưa phân bổ: `760.000 − 700.000 = 60.000` đồng.
- Đẳng thức ở trạng thái chờ: `760.000 = 490.000 + 210.000 + 60.000 chưa phân bổ`. Khoản cuối chưa phải khoản phải thu thêm của người bệnh.
- Ghi người bệnh chịu 270.000 đồng là tự chuyển 60.000 đồng chưa có kết luận sang người bệnh. Dữ kiện hiện tại không cho phép điều đó.
- Để xử lý cần tham chiếu dòng gốc, hợp đồng và quy tắc có hiệu lực, phản hồi và lý do, hồ sơ xác minh, kết luận về bên chịu, người duyệt và thời điểm. Cần giữ cả trạng thái trước lẫn sau điều chỉnh.
- Sau quyết định giả lập cơ sở chịu 60.000 đồng: `760.000 = 490.000 bên chi trả + 210.000 người bệnh + 60.000 điều chỉnh cơ sở`. Chưa phân bổ về 0; tổng trách nhiệm thu còn 700.000 đồng. Vì chưa có khoản thu, tiền ròng vẫn 0 và công nợ tương ứng vẫn là 490.000 và 210.000 đồng.

### Đáp án bài 3

| Mốc | Nghĩa vụ dịch vụ | Tiền ròng | Còn phải thu người bệnh | Nghĩa vụ hoàn chưa tất toán |
|---|---:|---:|---:|---:|
| Trước hủy | 300.000 | 180.000 | 120.000 | 0 |
| Sau duyệt hủy, chưa hoàn | 0 | 180.000 | 0 | 180.000 |
| Sau hoàn đã khớp | 0 | 0 | 0 | 0 |

Sau hủy không trình bày 120.000 là công nợ còn phải thu vì dịch vụ đã đảo nghĩa vụ về 0 theo giả định. Giữ dòng F và ảnh giá gốc, sự kiện đảo 300.000, lý do/người duyệt hủy, thu `THU-F-01`, nghĩa vụ hoàn, phê duyệt hoàn và `HOAN-F-01` liên kết khoản thu gốc. Bản lặp cùng mã không làm phát sinh lần hoàn thứ hai: tổng hoàn vẫn 180.000. Tách nghĩa vụ và tiền giải thích được khoản cơ sở còn giữ trong giai đoạn chờ hoàn.

### Đáp án bài 4

| Chỉ tiêu | Theo PH-G-v1 | Theo PH-G-v2 có hiệu lực |
|---|---:|---:|
| Bên chi trả chịu | 320.000 | 360.000 |
| Người bệnh chịu | 80.000 | 90.000 |
| Cơ sở giảm đã duyệt | 100.000 | 50.000 |
| Tiền ròng đã khớp | 400.000 | 400.000 |
| Còn phải thu bên chi trả | 0 | 40.000 |
| Còn phải thu người bệnh | 0 | 10.000 |

Kiểm tra hiện hành: `500.000 = 360.000 + 90.000 + 50.000` và `450.000 = 400.000 + 50.000 còn phải thu`. Đây là phần tăng nghĩa vụ được phê duyệt do phản hồi thay thế, không phải cộng nghĩa vụ của v1 và v2. Bốn tiêu chí nghiệm thu phù hợp:

1. Cho v2 và điều chỉnh đã duyệt, khi nhận lại v1 đến muộn hoặc bản lặp v2, thì v2 vẫn là phiên bản có hiệu lực, không cộng lại khoản giảm 100.000 và không tạo khoản tiền mới.
2. Cho `KQ-G-v2` chỉ sửa nội dung, khi cập nhật kết quả thì chỉ định, số lượng và dòng phí G giữ nguyên; không thêm 500.000 vào nghĩa vụ.
3. Cho nhân viên đặt lịch thiếu quyền, khi yêu cầu xem giá hợp đồng nội bộ hoặc nội dung kết quả thì hệ thống từ chối và ghi nhận sự kiện theo chính sách theo dõi; giá dự toán được phép xem không mở rộng quyền này.
4. Cho việc gộp hồ sơ đã được duyệt, khi đổi liên kết hồ sơ thì giữ ánh xạ mã nguồn/đích, mã lượt, chỉ định, dòng G, phản hồi v1/v2, phê duyệt điều chỉnh và các khoản tiền gốc; không sao chép dòng phí hay nhận tiền lần nữa.

</details>

## Câu hỏi tự kiểm tra

1. Giá niêm yết có luôn lớn hơn hoặc bằng giá hợp đồng và mức chấp nhận không? Vì sao không dùng quan hệ này làm quy tắc kiểm tra toàn hệ thống?
2. Chưa có phản hồi và phản hồi có cơ sở chấp nhận bằng 0 khác nhau ở dữ liệu nào?
3. Vì sao không thể dùng một trường vừa lưu cơ sở chấp nhận vừa lưu phần bên chi trả chịu?
4. Nếu bên chi trả chỉ khớp một phần tiền, có cần sửa lại trách nhiệm đã xác nhận cho bằng tiền nhận không?
5. Vì sao tạo thêm lịch hẹn hoặc sửa phiên bản kết quả không tự tạo thêm một dòng phí?
6. Khi bảng giá mới có hiệu lực, cần gì để giải thích đúng giá của một lượt đã chốt trước đó?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Không. Quan hệ đó chỉ đúng với dữ liệu đã cho; phạm vi dịch vụ, đơn vị, số lượng, điều kiện và phiên bản có thể khác. Phải kiểm tra các căn cứ tương đương trước khi so sánh, không ép mọi hợp đồng theo một bất đẳng thức.
2. Chưa phản hồi cần trạng thái chờ và giá trị chưa biết; không được ghi 0 giả. Phản hồi 0 phải có định danh, dòng nguồn, phiên bản, trạng thái và lý do của phản hồi, để phân biệt kết luận với thiếu dữ liệu.
3. Cơ sở chấp nhận còn phải áp dụng quy tắc phân bổ: ở A là 360.000 nhưng phần bên chi trả chịu 288.000. Dùng một trường làm mất cả phần người bệnh chịu và căn cứ giải thích tỷ lệ.
4. Không. Tiền đã khớp là một lớp riêng; chênh lệch còn lại cần thể hiện công nợ hoặc được xử lý bằng quyết định điều chỉnh có căn cứ. Sửa trách nhiệm để ép khớp sẽ che khoản chưa thu.
5. Lịch giữ chỗ và phiên bản kết quả không chứng minh có thêm dịch vụ hợp lệ. Dòng phí phải gắn với chỉ định và quy tắc tính phí có căn cứ; giữ định danh giúp chống nhân đôi khi nhận sự kiện lặp.
6. Cần ảnh chụp giá, mã/phiên bản bảng giá và hợp đồng, mốc chốt, đơn vị, số lượng cùng dấu vết phê duyệt. Chỉ tra bảng hiện tại không tái tạo được quyết định cũ; điều chỉnh hồi tố nếu có phải là sự kiện riêng được duyệt.

</details>

## Checklist nghiệm thu

- [ ] Ba lớp giá có trường và nguồn riêng; không ghi đè lịch sử bằng một trường `price`.
- [ ] Mỗi dòng chốt giá có mã dịch vụ/phiên bản, đơn vị, số lượng, VND và mốc hiệu lực được kiểm chứng.
- [ ] Trường hợp hợp đồng trùng phạm vi hoặc thiếu ánh xạ đi vào hàng chờ, không tự chọn giá.
- [ ] Cơ sở chấp nhận chưa biết được phân biệt với phản hồi bằng 0 bằng trạng thái và nguồn.
- [ ] Quy tắc chia từng bên có phiên bản; chênh lệch chưa kết luận không tự thành khoản người bệnh chịu.
- [ ] Sổ A/B/C khớp 848.000 bên chi trả, 212.000 người bệnh, 60.000 cơ sở chịu; không tính trùng khoản hủy C.
- [ ] Hủy C giữ thu gốc, đảo nghĩa vụ, phê duyệt và hoàn 250.000; bản lặp không sinh hoàn lần hai.
- [ ] Báo cáo tiền tách tiền vào 1.062.000, hoàn 250.000, tiền ròng 812.000 và công nợ 248.000.
- [ ] Phản hồi thay thế chỉ có một phiên bản hiện hành theo phạm vi phản hồi; bản cũ và bản lặp không cộng lại nghĩa vụ.
- [ ] Sửa kết quả và gộp hồ sơ giữ mã nguồn, quan hệ phiên bản, phê duyệt và dòng phí gốc, không sao chép giao dịch.
- [ ] Kiểm thử cho phép/từ chối quyền xem giá nội bộ và kết quả theo vai trò, lưu dấu vết các tác vụ cần theo dõi.
- [ ] Mọi số tiền và tỷ lệ được đánh dấu giả lập; không dùng bài để xác định quyền lợi, biểu giá thật hoặc thực hiện thanh toán.



## 8. Điểm cần chốt khi đặc tả chức năng

Một đặc tả đủ rõ cho danh mục giá phải trả lời được: giá nào chỉ để tham khảo, giá nào là căn cứ giao dịch, mốc thời gian chọn phiên bản, điều kiện áp dụng hợp đồng, “chấp nhận” có nghĩa gì, ai chịu phần nào, chênh lệch nào còn treo và tiền đã khớp bao nhiêu. Với mọi con số, phải truy được mã dòng, nguồn, thời điểm, trạng thái và người hoặc tác vụ tạo ra nó.

Giá niêm yết, giá hợp đồng và mức được chấp nhận là ba lớp dữ liệu có liên hệ, không thay thế lẫn nhau. Trách nhiệm của từng bên và dòng tiền là hai lớp theo dõi tiếp theo. Giữ được năm lớp này tách bạch giúp giải thích lịch sử, xử lý hủy/hoàn, chống thu trùng và đối chiếu công nợ mà không cần suy đoán quyền lợi hay quyết định chuyên môn y tế.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra mô hình dữ liệu, không cung cấp biểu giá hoặc quy định bảo hiểm áp dụng cho ví dụ. Bài cố định tham chiếu FHIR R4 v4.0.1 để dễ đối chiếu; các trường và quy tắc giả lập ở trên không được tuyên bố là một hồ sơ FHIR hoàn chỉnh.

1. [HL7 FHIR R4 — ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html): Tra cách mô tả điều kiện áp dụng và thông tin xác định giá của mã tính phí; cần đặc tả phù hợp bối cảnh, không lấy tài nguyên này làm biểu giá thật.
2. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): Tra phản hồi xử lý yêu cầu và kết quả phân xử theo dòng; dùng để đối chiếu ý nghĩa phản hồi, không suy ra tỷ lệ 80/20 của bài là quy tắc chuẩn.
3. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra liên kết khoản tiền với các khoản được đối chiếu và phân biệt kết quả phân xử với việc tiền đã phát sinh, hỗ trợ thiết kế lớp khớp tiền riêng.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra nguồn gốc, tác nhân và hoạt động tạo/sửa phiên bản dữ liệu, hỗ trợ lưu chuỗi căn cứ giá và quyết định thay thế; không thay cho toàn bộ nhật ký truy cập.
