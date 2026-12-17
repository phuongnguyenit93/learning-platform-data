# Ghi nhận chi phí phát sinh và bên chịu trách nhiệm theo thỏa thuận

> **Trọng tâm bài học:** Nối một chi phí trung chuyển với sự kiện thực tế, phạm vi kiện bị ảnh hưởng, phiên bản thỏa thuận và quyết định về bên chịu tiền. **Nguyên tắc cốt lõi:** Chỉ ghi nhận khoản được thu hoặc được trả khi đủ căn cứ tương ứng; một lần quét, một khoản đã chi hoặc một mã lý do chưa đủ để tự động quy trách nhiệm hay cộng tiền vào COD.

## Mục tiêu học tập

- Phân biệt bên trả nhà cung cấp, bên chịu chi phí cuối cùng và bên được phép thu lại trong cùng một hồ sơ.
- Chuyển thỏa thuận về miễn phí, làm tròn, phạm vi kiện và phân bổ nguyên nhân thành quy tắc tính có thể kiểm chứng.
- Tính phí chờ và phân bổ số tiền mà vẫn bảo toàn tổng được duyệt theo đúng phiên bản quy tắc.
- Thiết kế dữ liệu và chuyển trạng thái để xử lý quét trùng, cập nhật sai thứ tự, mất kết nối và bàn giao một phần.
- Viết tiêu chí nghiệm thu cho việc duyệt, đối soát, điều chỉnh sau chốt và tách biệt chênh lệch COD.

Trong vận tải và trung chuyển, xe chờ lâu, đổi xe, bốc xếp lại hoặc lưu kiện ngoài kế hoạch đều có thể làm phát sinh chi phí. Tuy nhiên, **có phát sinh vận hành không đồng nghĩa với được thu thêm tiền**, và bên thanh toán cho nhà cung cấp không nhất thiết là bên phải gánh chi phí cuối cùng.

Bài học tập trung vào cách BA logistics làm rõ căn cứ tính phí, phạm vi hàng bị ảnh hưởng, bằng chứng nguyên nhân, bên chịu trách nhiệm và luồng duyệt. Mục tiêu là truy được một khoản tiền từ sự kiện tại kho hoặc chuyến xe đến thỏa thuận áp dụng và kết quả đối soát, không biến một nhật ký quét mã thành kết luận quy lỗi tự động.

## 1. Phạm vi nghiệp vụ và kết quả cần đạt

Chi phí phát sinh là khoản ngoài phạm vi đã bao gồm trong giá dịch vụ cơ sở, hoặc khoản chỉ được tính khi một điều kiện bổ sung xảy ra theo thỏa thuận. Các nhóm thường gặp trong bài toán trung chuyển hàng thông thường gồm:

- Chờ bốc hoặc dỡ quá thời gian miễn phí.
- Bốc xếp lại, phân loại lại, thay vật tư đóng gói khi có căn cứ và được phép.
- Điều xe bổ sung, đổi xe hoặc chuyển tải ngoài kế hoạch.
- Lưu kho, lưu bãi hoặc xử lý chuyến lỡ kết nối theo điều kiện đã thống nhất.
- Phí hủy hoặc thay đổi chuyến sau một mốc được quy định.

Danh mục trên chỉ là gợi ý phân tích. Không mặc định mọi mạng lưới đều được thu các khoản này. Với mỗi loại, BA phải xác định nó đã nằm trong giá cơ sở chưa, ai được yêu cầu, khi nào được thực hiện và điều kiện nào cho phép ghi nhận hoặc thu lại.

Một thiết kế đạt yêu cầu phải trả lời được:

1. Sự kiện nào làm phát sinh nhu cầu chi và sự kiện nào đủ điều kiện tính phí?
2. Áp dụng thỏa thuận, biểu phí và phiên bản nào?
3. Khoản tiền gắn với chuyến, chặng, bảng kê, vận đơn hay những kiện cụ thể nào?
4. Ai thanh toán trước, ai chịu cuối cùng và ai được nhận khoản thu lại?
5. Bằng chứng và phê duyệt nào còn thiếu trước khi đối soát?
6. Nếu sự kiện đến muộn hoặc bị sửa, điều chỉnh khoản tiền ra sao mà không mất lịch sử?

## 2. Phân biệt các đối tượng trước khi phân bổ tiền

### 2.1. Đối tượng vận hành

| Đối tượng | Ý nghĩa trong phân tích chi phí |
|---|---|
| Đơn hàng | Nhu cầu thương mại của khách hàng; có thể tạo nhiều kiện và đi nhiều chặng |
| Kiện hàng | Đơn vị vật lý được quét, xếp lên xe và bàn giao; là căn cứ xác định phần hàng thực sự bị ảnh hưởng |
| Vận đơn | Hồ sơ vận chuyển và các điều kiện liên quan; không mặc định tương ứng một kiện hoặc toàn bộ một chuyến |
| Chuyến/chặng trung chuyển | Hoạt động vận tải thực tế có xe, điểm đi, điểm đến và thời điểm; một chuyến có thể chở nhiều vận đơn |
| Bảng kê bàn giao | Danh sách hàng được bàn giao tại một điểm và thời điểm xác định; cần đối chiếu với quét nhận thực tế |
| Lần giao | Một lần thực hiện giao ở chặng cuối; không dùng thay cho chuyến trung chuyển hoặc làm đơn vị thu phí nếu thỏa thuận không quy định |

Ví dụ, đơn O-01 có ba kiện K-01, K-02, K-03. Hai kiện đầu đi chuyến LH-08, kiện còn lại đi LH-09. Chi phí bốc xếp lại tại LH-08 không tự động áp cho cả đơn O-01 hay cho lần giao cuối cùng của K-03.

Một mã vận đơn trong bảng kê cũng chưa chứng minh tất cả các kiện thuộc vận đơn đã lên xe. Nếu chi phí tính theo kiện thực đi, phải xác định tập kiện thực tế từ bàn giao đã xác nhận và ngoại lệ thiếu/thừa, thay vì chỉ lấy số lượng kế hoạch.

### 2.2. Vai trò tài chính và vai trò trách nhiệm

Cần lưu riêng ít nhất các vai trò sau:

- **Bên cung cấp dịch vụ phát sinh:** ví dụ đơn vị xe dự phòng hoặc đội bốc xếp thuê ngoài.
- **Bên thanh toán ban đầu:** đơn vị trả tiền cho nhà cung cấp.
- **Bên được đề xuất chịu chi phí:** kết luận tạm thời sau khi phân tích nguyên nhân.
- **Bên đã được xác nhận chịu chi phí:** kết luận sau khi đủ bằng chứng và phê duyệt hoặc chấp thuận cần thiết.
- **Bên bị thu lại:** đối tác hoặc khách hàng được phép ghi khoản thu theo thỏa thuận.
- **Đơn vị hạch toán nội bộ:** kho, vùng hoặc trung tâm chi phí nhận phần chi phí nội bộ.

Kho B có lỗi không nhất thiết khiến khách hàng trả thêm. Ngược lại, doanh nghiệp logistics có thể phải thanh toán đủ cho nhà xe trước trong khi khoản thu lại từ đối tác còn tranh chấp. Không dùng một trường “bên trả tiền” cho tất cả các vai trò này.

## 3. Chuyển thỏa thuận thành quy tắc có thể kiểm tra

Không chỉ lưu tên hợp đồng hoặc một ảnh biểu phí. Với mỗi khoản, BA cần làm rõ một cấu hình quy tắc đủ để giải thích được phép tính.

| Nhóm thông tin | Nội dung cần xác định |
|---|---|
| Phạm vi áp dụng | Đối tác, tuyến, loại dịch vụ, điểm trung chuyển, loại phương tiện hoặc nhóm hàng thông thường liên quan |
| Hiệu lực | Phiên bản, ngày bắt đầu/kết thúc, mốc dùng để chọn phiên bản và quy tắc cho chuyến qua ngày đổi giá |
| Giá cơ sở | Những hoạt động đã bao gồm, tránh tính thêm lần thứ hai |
| Điều kiện kích hoạt | Ví dụ xe đã đến và sẵn sàng dỡ nhưng chưa được phục vụ; không chỉ là “có quét cổng” |
| Đơn vị tính | Phút, khối thời gian, chuyến, kiện, kg hoặc lần thao tác được định nghĩa rõ |
| Ngưỡng miễn phí | Số phút miễn phí, cách xác định điểm bắt đầu và điều kiện tạm dừng đồng hồ |
| Làm tròn, mức tối thiểu, trần | Làm tròn một lần cho toàn sự kiện hay từng phần; trần theo chuyến hay theo ngày |
| Loại trừ | Khoảng thời gian hoặc tình huống không được tính; khoản đã được giá khác bao phủ |
| Phân bổ trách nhiệm | Theo nguyên nhân, khoảng thời gian, tỷ trọng khối lượng hay cơ sở khác đã được thống nhất |
| Quyền thu lại | Điều kiện được thu khách hàng/đối tác; không suy ra chỉ từ việc đã trả nhà cung cấp |
| Chứng từ và duyệt | Bằng chứng bắt buộc, người xác nhận thực tế, người duyệt tiền, cấp xử lý vượt hạn mức |
| Đối soát, điều chỉnh | Hạn gửi hồ sơ, xử lý tranh chấp, sửa sai trước và sau khi chốt |

### Một số câu hỏi phải chốt bằng ví dụ

- Xe vào cổng lúc 08:00 nhưng chưa sẵn sàng dỡ đến 08:25: đồng hồ bắt đầu từ đâu?
- Kho cho dỡ từng phần: đồng hồ dừng ở kiện đầu tiên hay khi hoàn tất, và thời gian gián đoạn tính thế nào?
- Chờ 31 phút sau miễn phí, đơn giá theo khối 30 phút: tính một hay hai khối?
- Hai bên cùng gây chậm trong một khoảng: phân bổ theo cơ sở nào, có cấm cộng trùng thời gian không?
- Biểu phí đổi lúc nửa đêm: dùng giờ chuyến xuất phát, giờ sự kiện hay ngày dịch vụ?
- Hạn mức duyệt xét theo từng dòng hay tổng hồ sơ của cùng một sự kiện?

Khi thỏa thuận không rõ, hồ sơ phải có trạng thái chờ xác minh quy tắc. BA không tự chọn cách có lợi cho một bên rồi coi đó là quy tắc chính thức. Một quy tắc được cấu hình vẫn cần được người có thẩm quyền xác nhận trước khi dùng để tạo khoản phải thu.

## 4. Từ sự kiện vận hành đến hồ sơ chi phí

Luồng tham chiếu:

```mermaid
flowchart TD
    A["Ghi nhận sự kiện phát sinh"] --> B["Xác định chuyến, chặng và tập kiện thực tế"]
    B --> C{"Có quy tắc hiệu lực và quyền tính phí?"}
    C -->|Chưa rõ| D["Chờ xác minh thỏa thuận"]
    D -->|Có căn cứ bổ sung| C
    C -->|Có| E["Tính dự kiến và lưu phiên bản quy tắc"]
    E --> F{"Đủ bằng chứng và căn cứ phân bổ?"}
    F -->|Chưa đủ| G["Treo phần thiếu căn cứ, không tự thu lại"]
    G -->|Đã xác minh| B
    F -->|Đủ| H["Xác minh bên chịu và duyệt đúng thẩm quyền"]
    H --> I["Đối soát riêng khoản trả và khoản thu lại"]
    I --> J{"Còn chênh lệch hoặc tranh chấp?"}
    J -->|Có| K["Giữ phần tranh chấp, xử lý theo thẩm quyền"]
    K -->|Bổ sung quyết định| H
    J -->|Không| L["Chốt hồ sơ và giữ lịch sử"]
    L -->|Có bằng chứng sửa sau chốt| M["Lập điều chỉnh liên kết và duyệt lại"]
```

Sơ đồ mô tả trạng thái **hồ sơ chi phí**, không thay thế luồng kiện hàng. Nút chờ bằng chứng hoặc tranh chấp chỉ khóa phần tiền chưa đủ căn cứ theo quy trình; không tự khóa luồng hàng, tự hủy bàn giao hoặc đánh dấu vận đơn đã giao.

### 4.1. Ghi nhận sớm nhưng chưa khẳng định nghĩa vụ

Điều phối có thể mở hồ sơ khi thấy xe phải chờ hoặc cần chuyển tải. Hồ sơ ban đầu chỉ là ghi nhận và dự kiến, không nhất thiết là khoản được duyệt. Tách riêng:

- Số tiền nhà cung cấp yêu cầu.
- Số tiền tính lại theo thỏa thuận.
- Số tiền được duyệt thanh toán.
- Số tiền được duyệt thu lại từ từng bên.
- Số tiền thực thanh toán hoặc thực thu.

Các số này có thể khác nhau và cần lý do đối chiếu. Ví dụ nhà xe yêu cầu hai giờ chờ nhưng bằng chứng chỉ hỗ trợ một giờ có tính phí. Không sửa số yêu cầu ban đầu để nó trùng số được duyệt, vì sẽ mất dấu vết chênh lệch.

### 4.2. Giữ độc lập trạng thái vận hành và trạng thái chi phí

Kiện có thể đã tới kho kế tiếp trong khi hồ sơ chi phí vẫn “chờ bằng chứng”. Ngược lại, khoản thuê xe dự phòng có thể được duyệt trước khi xe kết thúc hành trình. Không tự chuyển trạng thái vận đơn thành “đã giao” vì hồ sơ chi phí đã chốt, cũng không hủy bằng chứng bàn giao hợp lệ chỉ vì chi phí đang tranh chấp.

Một bộ trạng thái chi phí tham khảo:

| Trạng thái | Ý nghĩa và ràng buộc |
|---|---|
| Nháp | Chưa đủ thông tin để trình duyệt; cho phép bổ sung có lịch sử |
| Chờ bằng chứng/quy tắc | Thiếu căn cứ hoặc chưa rõ thỏa thuận; chưa được tạo khoản thu chính thức |
| Chờ xác minh trách nhiệm | Sự kiện có thật nhưng phân bổ bên chịu chưa được chấp nhận |
| Chờ duyệt | Hồ sơ đủ điều kiện để người có thẩm quyền xem xét |
| Được duyệt/Từ chối | Có quyết định, người quyết định, thời điểm và lý do |
| Đang đối soát/Tranh chấp | Đang so với yêu cầu đối tác hoặc có bất đồng cần xử lý |
| Đã chốt | Giá trị và phân bổ được khóa cho kỳ đối soát tương ứng |
| Hủy/Điều chỉnh | Hồ sơ không còn hiệu lực hoặc có bút điều chỉnh tham chiếu bản gốc |

Trạng thái thanh toán và thu lại nên là các trục riêng. “Đã chốt chi phí” không có nghĩa “đã trả nhà xe” hoặc “đã thu được khách hàng”. Có thể duyệt phần không tranh chấp trước nếu quy trình cho phép, nhưng phải tách rõ phần đã duyệt và phần còn treo.

## 5. Xác định trách nhiệm bằng chuỗi bàn giao

### 5.1. Bộ bằng chứng cần đối chiếu

Không có một loại chứng từ duy nhất chứng minh được toàn bộ nguyên nhân. Tùy khoản chi, hồ sơ có thể cần:

- Kế hoạch chuyến, giờ hẹn bốc/dỡ và xác nhận thay đổi kế hoạch.
- Nhật ký xe đến, trạng thái sẵn sàng, bắt đầu/kết thúc phục vụ.
- Quét xuất kho, quét lên xe, quét xuống xe và quét nhận tại kho đích.
- Bảng kê trước khi xuất và biên bản bàn giao có số lượng thực nhận, thiếu/thừa hoặc hư hỏng.
- Lệnh điều xe, yêu cầu xử lý phát sinh và xác nhận người có quyền yêu cầu.
- Ảnh, biên bản hiện trường, chứng từ dịch vụ và thông tin người xác nhận.
- Bằng chứng giao hàng ở chặng cuối nếu kết luận có liên quan đến lần giao; không dùng nó thay biên bản trung chuyển cho một sự kiện khác.

Quét nhận lúc 10:00 có thể xác nhận một kiện được ghi nhận tại kho, nhưng chưa đủ để kết luận nhà xe gây toàn bộ thời gian chờ trước đó. Thiếu quét cũng chưa đủ để kết luận mất kiện hoặc quy toàn bộ chi phí cho bên cuối cùng có quét.

### 5.2. Phân đoạn nguyên nhân thay vì gán toàn bộ cho một bên

Với phí chờ, cần tách các khoảng thời gian không chồng lấn, chỉ ra nguyên nhân và bằng chứng cho mỗi khoảng. Khi hai nguyên nhân cùng tồn tại, quy tắc phải nêu cách xử lý khoảng giao nhau. Không cộng 30 phút do kho và 30 phút do nhà xe thành 60 phút nếu cả hai cùng xảy ra trong một khoảng 30 phút.

Với chuyển tải, cần phân biệt:

- Xe hỏng, thay xe theo trách nhiệm của đơn vị vận tải.
- Hàng đến muộn làm lỡ chuyến theo nguyên nhân đã xác minh.
- Khách hàng yêu cầu đổi điểm đến sau khi đã xuất phát.
- Điều phối chủ động đổi xe để tối ưu mạng lưới.

Cùng là thao tác chuyển tải nhưng căn cứ chịu tiền có thể khác nhau. Mã lý do do người dùng chọn chỉ là đề xuất; quyết định cuối cùng cần bằng chứng và thỏa thuận phù hợp.

### 5.3. Bàn giao một phần

Nếu bảng kê có 100 kiện mà kho chỉ nhận 96, phải xác định 4 kiện còn lại đang ở đâu và liệu chúng có tham gia sự kiện phát sinh hay không. Phần hàng đã nhận có thể tiếp tục luồng vận hành theo quy tắc, trong khi phần thiếu được quản lý như ngoại lệ. Không dùng phí xử lý của 96 kiện để che chênh lệch 4 kiện, cũng không buộc toàn bộ vận đơn ở trạng thái chờ chỉ để ép người dùng chốt trách nhiệm chi phí.

## 6. Mô hình dữ liệu tối thiểu và kiểm soát ghi nhận trùng

Một hồ sơ nên có các nhóm dữ liệu sau:

| Nhóm | Dữ liệu cốt lõi |
|---|---|
| Định danh | Mã hồ sơ, mã sự kiện nguồn, loại phát sinh, mã chuyến/chặng, điểm phát sinh |
| Phạm vi hàng | Bảng kê, vận đơn, tập kiện bị ảnh hưởng; phiên bản danh sách khi bàn giao một phần |
| Thời gian | Giờ xảy ra, múi giờ, giờ ghi nhận trên thiết bị, giờ hệ thống nhận, nguồn đồng hồ |
| Căn cứ | Mã thỏa thuận, phiên bản quy tắc, điều kiện áp dụng, bằng chứng và trạng thái kiểm chứng |
| Phép tính | Số lượng, đơn vị, miễn phí, làm tròn, đơn giá, trần, tiền tệ, cách xử lý thuế/phí theo cấu hình đã duyệt |
| Các giá trị tiền | Đề nghị, tính lại, được duyệt, đã trả, được thu lại, đã thu; lý do chênh lệch |
| Các bên | Nhà cung cấp, bên trả trước, các bên chịu cuối cùng và tỷ lệ/số tiền tương ứng |
| Kiểm soát | Người lập, xác minh, duyệt, thời điểm, phiên bản, lý do sửa và liên kết điều chỉnh |
| Đối soát | Mã yêu cầu thanh toán, kỳ chốt, dòng đối soát, chênh lệch và cách giải quyết |

### 6.1. Một sự kiện có thể có nhiều dòng, nhưng không được tính lặp

Một lần chuyển tải có thể có phí xe dự phòng và phí bốc xếp riêng. Ngược lại, hai thiết bị cùng quét một kiện không có nghĩa có hai lần bốc xếp tính tiền. Nên tách:

- Khóa sự kiện nghiệp vụ: xác định cùng một lần chờ/chuyển tải thực tế.
- Khóa yêu cầu ghi nhận: nhận biết một bản gửi lại do mất kết nối hoặc người dùng bấm lại.
- Khóa dòng chi phí: phân biệt từng loại dịch vụ thực sự được phép thu trong cùng sự kiện.

Không chỉ dùng “mã chuyến + ngày” làm khóa duy nhất: một chuyến có thể có hai sự kiện khác nhau tại hai kho. Cũng không chỉ dùng mã lần gửi: hai người có thể tạo hai hồ sơ khác mã cho cùng một sự kiện. Trường hợp nghi trùng cần được liên kết và rà soát, chưa đưa cả hai vào tổng phải trả.

### 6.2. Dấu vết thay đổi

Các thay đổi ảnh hưởng tiền phải cho biết giá trị trước/sau, người sửa, thời điểm và lý do. Hồ sơ đã duyệt không được âm thầm thay đơn giá khi cập nhật biểu phí mới. Nếu sửa căn cứ làm tăng tiền hoặc đổi bên chịu, phải quay lại luồng duyệt phù hợp. Sau khi chốt kỳ, tạo điều chỉnh có tham chiếu, không ghi đè lịch sử đã đối soát.

## 7. Sản phẩm mẫu: hồ sơ phí chờ và bốc xếp lại tại kho trung chuyển

Các số liệu và thỏa thuận dưới đây là giả định học tập cho hàng thông thường, không phải biểu phí thị trường, quy tắc chung hay tư vấn pháp lý.

### 7.1. Dữ kiện và thỏa thuận giả định

Chuyến LH-08 chuyển hàng từ kho A đến kho B. Bảng kê BK-08 gồm K-01 và K-02 thuộc đơn O-01; K-03 của cùng đơn đi chuyến khác. Đơn vị logistics thanh toán dịch vụ tại kho B cho nhà cung cấp N.

Thỏa thuận phiên bản V3 quy định:

- Phí chờ bắt đầu tính khi xe đã đến đúng giờ hẹn và sẵn sàng dỡ.
- Miễn 60 phút đầu. Phần vượt được làm tròn lên khối 30 phút, giá 150.000 đồng/khối.
- Chỉ làm tròn một lần trên tổng thời gian được tính phí của sự kiện, sau đó phân bổ số tiền theo số phút trách nhiệm không chồng lấn.
- Được phân bổ phần chờ do kho B cho trung tâm chi phí kho B. Phần do KH-A chậm cung cấp bảng kê hợp lệ được thu lại KH-A sau khi có bằng chứng và phê duyệt đúng thẩm quyền.
- Bốc xếp lại do kho làm sai vị trí được ghi nhận 200.000 đồng/lần thực hiện đã xác nhận và do kho B chịu. Khoản này không nằm trong giá chờ và không bị trùng với giá cơ sở.
- Hồ sơ dùng số tiền trước thuế cho ví dụ; không xét khoản thuế hoặc phí khác. Mọi nghĩa vụ thực tế phải theo cấu hình đã được duyệt.

Nhật ký được xác minh:

| Khoảng/mốc | Sự kiện | Căn cứ |
|---|---|---|
| 08:00 | Xe đến đúng hẹn, sẵn sàng dỡ | Xác nhận cổng và người phụ trách dỡ |
| 08:00–09:00 | Nằm trong thời gian miễn phí | Quy tắc V3 |
| 09:00–09:20 | Kho B chưa giải phóng vị trí dỡ | Nhật ký cầu dỡ và xác nhận quản lý kho |
| 09:20–09:50 | Vị trí dỡ đã sẵn sàng nhưng KH-A chưa cung cấp bảng kê hợp lệ | Lịch sử gửi bản sửa và xác nhận hồ sơ hợp lệ lúc 09:50 |
| 09:50 | Hết chờ, bắt đầu dỡ | Xác nhận hai phía |
| Sau khi dỡ | Bốc xếp lại một lần vì kho đặt sai vị trí | Lệnh xử lý và xác nhận hoàn thành |

Không có khoảng nguyên nhân chồng lấn trong dữ kiện này. Cả K-01 và K-02 đều thuộc phạm vi xử lý; K-03 không tham gia.

### 7.2. Tính tiền và phân bổ

```text
Tổng thời gian chờ = 110 phút
Thời gian tính phí = 110 - 60 = 50 phút
Số khối = làm tròn lên(50 / 30) = 2
Phí chờ = 2 × 150.000 = 300.000 đồng

Phần kho B = 300.000 × 20/50 = 120.000 đồng
Phần KH-A = 300.000 × 30/50 = 180.000 đồng

Bốc xếp lại do kho B = 200.000 đồng
Tổng chi được duyệt = 300.000 + 200.000 = 500.000 đồng
Kho B chịu = 120.000 + 200.000 = 320.000 đồng
KH-A chịu và được duyệt thu lại = 180.000 đồng
```

Kiểm tra bảo toàn: 320.000 + 180.000 = 500.000 đồng. Nếu có sai số lẻ do phân bổ, quy tắc phải chỉ định dòng nhận phần chênh làm tròn; không để tổng phân bổ khác tổng được duyệt.

Nếu làm tròn riêng 20 phút và 30 phút thành hai khối rồi gán mỗi bên 150.000 đồng thì tổng tiền tình cờ vẫn là 300.000 đồng, nhưng phân bổ trái V3. Nếu biểu phí chỉ làm tròn từng nguyên nhân, đó phải là một quy tắc khác được xác nhận, không phải lựa chọn tùy ý của người xử lý.

### 7.3. Theo dõi các góc nhìn tiền

| Góc nhìn | Kết quả trong ví dụ |
|---|---:|
| Khoản trả nhà cung cấp N nếu hồ sơ được chấp nhận đầy đủ | 500.000 đồng |
| Chi phí nội bộ kho B | 320.000 đồng |
| Khoản được duyệt thu lại KH-A | 180.000 đồng |
| Khoản đã thực thu KH-A | Chưa xác định cho đến khi có giao dịch và đối soát |

Giả sử bảng kê COD của các kiện liên quan có tổng phải thu hộ là 1.800.000 đồng. Không tự tăng COD lên 1.980.000 đồng chỉ vì phát sinh khoản thu lại 180.000 đồng. COD là tiền thu hộ theo chỉ dẫn của chủ hàng; khoản phí thu lại phải đi theo cơ chế thu đã thỏa thuận. Nếu có cơ chế thu cùng, hệ thống vẫn phải tách hai dòng nghĩa vụ, thông báo đúng và đối soát riêng, không âm thầm bù trừ.

Nếu khách hàng chỉ trả 1.700.000 đồng COD, chênh lệch 100.000 đồng là ngoại lệ thu hộ cần xử lý riêng. Nó không phải bằng chứng rằng phí chờ đã được thanh toán hoặc được phép giảm tương ứng.

### 7.4. Đầu ra hồ sơ hoàn chỉnh và lý do thiết kế

Bộ hồ sơ CP-LH08 có thể dùng làm mẫu đặc tả sau. Bảng dưới là ảnh chụp tại bước duyệt, giả định đã có đủ người xác nhận và người duyệt đúng thẩm quyền; chưa suy ra kết quả giao dịch tiền.

| Thành phần đầu ra | Giá trị cần lưu/quan sát |
|---|---|
| Định danh và phạm vi | CP-LH08; chuyến LH-08; bảng kê BK-08; kiện K-01, K-02; loại trừ K-03 |
| Căn cứ tính | V3; mốc sẵn sàng 08:00; hết chờ 09:50; miễn 60 phút; 50 phút tính phí; làm tròn một lần thành 2 khối |
| Dòng CHO-01 | Phí chờ 300.000 đồng; kho B 120.000 đồng; KH-A 180.000 đồng |
| Dòng BX-01 | Bốc xếp lại 1 lần đã xác nhận, 200.000 đồng; kho B chịu toàn bộ |
| Quyết định tiền | Duyệt trả N 500.000 đồng; nội bộ kho B 320.000 đồng; duyệt thu lại KH-A 180.000 đồng |
| Bằng chứng | Xác nhận xe sẵn sàng; nhật ký vị trí dỡ; bản sửa bảng kê và xác nhận hợp lệ; lệnh, xác nhận hoàn thành bốc xếp lại |
| Vòng đời | Nháp → đủ bằng chứng → xác minh trách nhiệm → được duyệt → đối soát → đã chốt khi hết chênh lệch |
| Trạng thái thực thu/thực trả | Chưa xác định nếu chưa có giao dịch đối chiếu; không suy ra từ quyết định duyệt |
| COD liên quan | Phải thu hộ 1.800.000 đồng ở sổ COD riêng; không gộp 180.000 đồng phí thu lại vào số này |

Để khép kín ca chính, giả định N gửi yêu cầu 500.000 đồng khớp hai dịch vụ và được đối soát chấp nhận đầy đủ; KH-A xác nhận khoản phí thu lại 180.000 đồng. Không còn tranh chấp, hồ sơ được chốt ở phân bổ kho B 320.000 đồng và KH-A 180.000 đồng. Sau đó, chứng từ chi và giao dịch được đối chiếu xác nhận đã trả N 500.000 đồng, đã thu phí từ KH-A 180.000 đồng; bảng kê COD riêng xác nhận thu và nộp đủ 1.800.000 đồng. Khi ấy mới cập nhật các trục tiền thành: trả N 500.000/500.000 đồng, thu lại phí 180.000/180.000 đồng, COD thu/nộp đủ 1.800.000 đồng; các khoản còn phải trả hoặc thu phí của ca chính bằng 0. Nhánh COD thực thu 1.700.000 đồng ở mục 7.3 là phương án ngoại lệ thay thế, không cộng vào ca chính này.

Các điểm phân tích thiết kế:

1. **Lưu phiên bản và vết tính, không chỉ lưu 500.000 đồng:** người đối soát tái hiện được 50 phút, 2 khối và cơ sở phân bổ; biểu phí mới không làm đổi hồ sơ V3.
2. **Hai dòng dịch vụ, nhiều vai trò tiền:** phí chờ và bốc xếp có căn cứ khác nhau. N nhận thanh toán không có nghĩa N chịu chi phí; KH-A chỉ bị thu lại phần được phép, không phải toàn bộ khoản đã chi.
3. **Khóa phạm vi ở kiện thực tham gia:** K-03 cùng đơn nhưng đi chuyến khác nên không bị kéo vào chi phí. Bản sửa bảng kê phải giữ lịch sử để kiểm chứng tập kiện ở thời điểm xử lý.
4. **Duyệt, chốt và thanh toán là các mốc khác nhau:** hồ sơ chỉ chuyển “đã chốt” khi hoàn tất đối soát theo quy trình; không tự ghi “đã thu” khi mới duyệt quyền thu. COD có bằng chứng và số dư riêng.

### 7.5. Nhánh biên của cùng hồ sơ

- **Mất mốc chuyển nguyên nhân 09:20:** nếu vẫn đủ bằng chứng tổng thời gian chờ thì tính dự kiến 300.000 đồng, nhưng chưa kết luận được tỷ lệ kho/KH-A. Đặt phân bổ ở “chờ xác minh trách nhiệm”; không tự tạo khoản thu KH-A 180.000 đồng. Việc duyệt trả N trước, nếu có, phải có quyền riêng và không ngầm duyệt thu khách hàng.
- **Quét K-02 đến muộn:** gửi bổ sung cùng lần dỡ chỉ hoàn thiện bằng chứng, không tạo lần bốc xếp thứ hai. Trạng thái kiện và trạng thái CP-LH08 được cập nhật độc lập.
- **Sau khi chốt mới sửa nguyên nhân:** nếu xác minh 10 phút từng quy cho KH-A thực ra do kho B, phí chờ vẫn 300.000 đồng. Phân bổ mới là kho B 180.000 đồng, KH-A 120.000 đồng; cộng bốc xếp thì kho B 380.000 đồng. Tạo điều chỉnh đề xuất +60.000 đồng cho kho B, −60.000 đồng cho KH-A, tổng điều chỉnh bằng 0; duyệt và đối soát kỳ thích hợp, không sửa mất bản 320.000/180.000 đồng đã chốt.

## 8. Ngoại lệ dữ liệu và cách giữ kết quả đáng tin cậy

### Quét trùng hoặc gửi lại yêu cầu

Một máy quét gửi hai lần cùng sự kiện dỡ do mất mạng. Hệ thống giữ nhận diện nguồn và xử lý gửi lại an toàn: không tăng số kiện xử lý, không thêm lần bốc xếp và không tạo thêm phí. Nếu hai bản ghi có nội dung khác nhau, đánh dấu xung đột thay vì tự ghi đè bản đã duyệt.

### Sự kiện đến sai thứ tự

Bản ghi “bắt đầu dỡ 09:50” được nhận trước bản ghi “xe sẵn sàng 08:00”. Không suy ra thời gian chờ bằng không chỉ từ thứ tự hệ thống nhận. Khi đủ sự kiện, dựng lại theo giờ xảy ra đã kiểm chứng. Nếu vẫn thiếu mốc hoặc giờ không hợp lý, giữ chờ bằng chứng thay vì tạo số phút âm hoặc thu tối đa.

### Mất kết nối và sai giờ thiết bị

Lưu cả giờ thiết bị và giờ máy chủ nhận, kèm thông tin thiết bị. Không mặc định giờ máy chủ nhận là giờ xảy ra thực tế. Nếu lệch đồng hồ làm thay đổi bậc phí, yêu cầu xác minh qua nguồn độc lập được quy trình chấp nhận. Người xác minh và căn cứ thay mốc giờ phải có trong lịch sử.

### Nhận một phần rồi nhận bổ sung

Phiên bản đầu của bàn giao nhận K-01, K-02 còn chờ xác minh. Lần nhận bổ sung của K-02 không tự tạo sự kiện chờ mới hoặc nhân đôi phí cũ. Cần xác định cùng một sự kiện đang hoàn thiện hay thực sự có phát sinh mới. Chi phí tính theo kiện phải căn cứ vào kiện nào thực sự được phục vụ ở từng lần.

### Sửa bằng chứng sau khi đã chốt

Nếu sau chốt mới xác minh 10 phút từng quy cho KH-A thực ra do kho B, không sửa trực tiếp dòng đã chốt. Tạo hồ sơ điều chỉnh tham chiếu bản gốc, tính lại theo đúng quy tắc phân bổ, xin duyệt phần thay đổi và liên kết kỳ đối soát xử lý. Giữ được cả kết quả ban đầu lẫn kết quả sau điều chỉnh.

### Nhà cung cấp gửi hai chứng từ cho cùng dịch vụ

Một yêu cầu có mã khác hoặc được gửi lại ở kỳ sau không chứng minh có dịch vụ mới. Đối soát phải tìm theo nhà cung cấp, sự kiện, loại phí, thời gian và phạm vi hàng; yêu cầu giải thích dòng trùng trước khi thanh toán. Nếu là hai dịch vụ khác nhau, mỗi dòng phải có căn cứ riêng.

## 9. Kiểm soát phê duyệt và đối soát

### 9.1. Kiểm soát phù hợp với vận hành

- Người tại kho xác nhận sự kiện và số lượng; người xác minh trách nhiệm có thể cần điều phối và đầu mối hợp đồng.
- Người duyệt tiền cần thấy cả giá yêu cầu, giá tính theo thỏa thuận, chênh lệch và hồ sơ bằng chứng.
- Hạn mức duyệt phải áp dụng trên tổng phát sinh liên quan theo quy định nội bộ, tránh tách nhiều dòng nhỏ để vượt quyền.
- Thay bên chịu, thêm khoản thu lại hoặc tăng tiền sau phê duyệt phải kích hoạt xét duyệt lại đúng phạm vi.
- Không cho một người tự tạo, tự sửa căn cứ rồi tự duyệt nếu cơ chế phân quyền yêu cầu tách nhiệm vụ. Trường hợp ngoại lệ cần có phê chuẩn và nhật ký.
- Thao tác cần để bảo đảm hàng tiếp tục được luân chuyển có thể có luồng xử lý khẩn được cho phép, nhưng không mặc nhiên biến thành phê duyệt mọi khoản phí sau đó.

### 9.2. Đối soát theo ba lớp

1. **Thực tế dịch vụ:** Sự kiện và thao tác có xảy ra không, cho tập kiện/chuyến nào?
2. **Quyền tính phí:** Loại dịch vụ đã nằm trong giá cơ sở chưa, quy tắc và số lượng tính đúng không?
3. **Nghĩa vụ tiền:** Ai được duyệt trả, ai được phép thu lại, đã thanh toán/thu bao nhiêu và còn chênh lệch gì?

Khi đối soát, tổng dòng chi tiết phải khớp tổng hồ sơ theo cùng tiền tệ và cùng cơ sở thuế/phí. Không cộng lẫn tiền tệ hoặc số trước thuế với sau thuế. Khoản nhà cung cấp chấp nhận không tự làm kết thúc tranh chấp với bên bị thu lại; phải theo dõi riêng hai quan hệ.

Báo cáo hữu ích gồm tổng phát sinh theo tuyến/kho/loại nguyên nhân, tỷ lệ thiếu bằng chứng, hồ sơ quá hạn xác minh, số tiền đề nghị so với được duyệt, khoản thu lại đang tranh chấp và tỷ lệ hồ sơ trùng. Khi so sánh kho, cần xem thêm quy mô chuyến, thời gian chờ và chất lượng dữ liệu; không dùng số tiền cao đơn thuần để kết luận kho có lỗi nhiều nhất.

## 10. Tiêu chí nghiệm thu có thể đưa vào đặc tả

Các tiêu chí sau minh họa quy tắc của tình huống V3, cần thay bằng thỏa thuận thật khi triển khai.

| Tình huống | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| Chờ chưa hết miễn phí | Xe sẵn sàng và kết thúc chờ trong 60 phút | Ghi được sự kiện, số tiền chờ bằng 0; không tạo khoản phải thu dương |
| Tính theo khối | Chờ 110 phút, đủ bằng chứng | 50 phút tính phí, 2 khối, 300.000 đồng; giữ V3 và các mốc dùng tính |
| Phân bổ hai nguyên nhân | Kho chịu 20 phút, KH-A chịu 30 phút không chồng lấn | Phân bổ 120.000 và 180.000 đồng; tổng đúng 300.000 đồng |
| Chưa rõ nguyên nhân | Có thời gian chờ nhưng thiếu căn cứ phân bổ | Có thể lưu dự kiến, không tự gán bên chịu hoặc thu khách hàng |
| Quét trùng | Gửi lại cùng sự kiện và cùng khóa yêu cầu | Trả lại kết quả đã ghi nhận; không thêm kiện, lần thao tác hoặc dòng tiền |
| Dữ liệu sai thứ tự | Nhận mốc kết thúc trước mốc bắt đầu | Không tính theo thứ tự nhận; sau khi đủ dữ liệu, tính theo mốc xảy ra đã kiểm chứng |
| Mất kết nối | Gửi bổ sung sự kiện cũ sau khi có mạng | Giữ cả giờ xảy ra và giờ nhận; cảnh báo mâu thuẫn cần xác minh, không tự thu tối đa |
| Bàn giao một phần | Chỉ một phần tập kiện có bằng chứng xử lý | Chỉ tập kiện đủ điều kiện được dùng cho khoản tính theo kiện; phần thiếu là ngoại lệ riêng |
| Thay biểu phí | Tạo V4 sau khi hồ sơ V3 đã duyệt | Hồ sơ cũ không tự đổi tiền; xem được phiên bản và phép tính ban đầu |
| Chốt rồi sửa | Thay bằng chứng làm đổi bên chịu | Tạo điều chỉnh liên kết, duyệt lại; không xóa dòng đã chốt |
| Trùng yêu cầu thanh toán | Nhà cung cấp gửi lại cùng dịch vụ với mã chứng từ mới | Phát hiện nghi trùng, chưa cộng thêm vào phải trả trước khi giải quyết |
| COD lệch | COD 1.800.000 đồng, thực thu 1.700.000 đồng | Mở chênh lệch COD 100.000 đồng riêng; không bù vào phí phát sinh |
| Đổi quyền thu lại | Có phí thực tế nhưng không có điều khoản thu khách hàng | Không tạo khoản phải thu khách hàng chỉ dựa trên việc đã chi |

Ngoài số tiền đúng, kiểm thử cần kiểm tra bằng chứng, trạng thái, quyền thao tác, lịch sử và thông tin hiển thị cho người đối soát. Một phép tính đúng nhưng gắn nhầm tập kiện hoặc nhầm bên bị thu lại vẫn là lỗi nghiệp vụ.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Bắt đầu tính phí ngay từ quét cổng | Xe có thể chưa sẵn sàng dỡ; thu cả thời gian không đủ điều kiện | Sai: lấy quét cổng làm mốc duy nhất. Đúng: đối chiếu giờ hẹn, sẵn sàng và điều kiện V3; thiếu mốc thì chờ bằng chứng |
| 2 | Dùng một trường “bên trả tiền” | Nhầm bên trả N với bên chịu cuối cùng; tự thu khách hàng cả phần lỗi kho | Lưu riêng trả trước, phân bổ nội bộ và quyền thu lại; CP-LH08 trả N 500.000 nhưng chỉ duyệt thu KH-A 180.000 đồng |
| 3 | Làm tròn từng nguyên nhân dù thỏa thuận yêu cầu làm tròn tổng | Tỷ lệ trách nhiệm sai dù tổng có thể tình cờ đúng | Tính tổng phí chờ trước, rồi chia theo phút không chồng lấn; dùng kiểm tra 20/50 và 30/50 của V3 |
| 4 | Áp phí cho toàn đơn hoặc toàn bảng kê kế hoạch | Thu cả kiện không đi chuyến, chưa nhận hoặc chưa thực sự được xử lý | Chốt tập kiện đủ bằng chứng theo từng loại phí; K-03 không thuộc LH-08 nên không chịu phí CP-LH08 |
| 5 | Coi bản gửi lại hoặc chứng từ mới là dịch vụ mới | Quét trùng, mất mạng hoặc nhà cung cấp gửi lại kỳ sau làm nhân đôi tiền | So cả khóa yêu cầu lẫn sự kiện nghiệp vụ, loại phí và phạm vi hàng; liên kết nghi trùng, chưa đưa cả hai vào phải trả |
| 6 | Ghi đè bên chịu/đơn giá sau khi đã chốt | Mất kết quả kỳ cũ, khó giải thích khoản đã thanh toán và kiểm soát thẩm quyền | Giữ bản gốc, tạo điều chỉnh có chênh lệch trước/sau và lý do; đổi bên chịu hoặc tăng tiền phải duyệt lại phần liên quan |
| 7 | Bù lệch COD vào phí phát sinh | Trộn nghĩa vụ tiền hàng với tiền dịch vụ, che thiếu tiền thu hộ | Tách bảng kê COD và sổ phí; thiếu COD 100.000 đồng được theo dõi riêng, không giảm phí chờ hoặc kết luận khách đã trả phí |

## Bài thực hành

Các bài dưới đây độc lập, không cộng tiền hoặc sự kiện giữa các bài. Đơn vị tiền là đồng Việt Nam, số tiền trước thuế; không xét thuế và khoản phí khác. Chỉ áp dụng các thỏa thuận giả định được nêu trong từng bài.

### Bài 1. Tính phí và giữ nguyên số nhà cung cấp đề nghị

Dùng đúng quy tắc V3 của sản phẩm mẫu, xét sự kiện LH-12 độc lập:

- Xe đến đúng hẹn, sẵn sàng dỡ lúc 13:00; kết thúc chờ lúc 14:35.
- 60 phút đầu được miễn phí. Trong 35 phút còn lại, kho chịu 10 phút, KH-A chịu 25 phút; các khoảng không chồng lấn và có đủ bằng chứng.
- Không có bốc xếp lại. Nhà cung cấp yêu cầu 450.000 đồng nhưng không đưa ra căn cứ khác ngoài số phút nêu trên.
- Thiết bị gửi hai lần cùng bản ghi kết thúc chờ với cùng khóa yêu cầu.
- Tập kiện có COD phải thu hộ 900.000 đồng, chưa có thông tin thực thu.
- Giả định riêng cho bài này: quy tắc phân bổ đã được duyệt là làm tròn phần KH-A đến đồng gần nhất, giao phần chênh còn lại cho kho.

**Đầu ra:** lập bảng số đề nghị, số tính lại, chênh lệch và phân bổ; nêu tác động của bản gửi trùng; xác định số COD và những trạng thái tiền chưa thể kết luận.

### Bài 2. Bàn giao một phần và hai lớp chống trùng

Bảng kê BK-20 dự kiến K-21, K-22, K-23, K-24. Kho đã xác nhận nhận ba kiện đầu, K-24 còn thiếu. Sự kiện bốc xếp lại EVT-20 chỉ có bằng chứng hoàn thành cho K-21 và K-22; K-23 không bốc xếp lại. Thỏa thuận B2 cho phép trả nhà cung cấp 30.000 đồng/kiện thực bốc xếp lại, kho chịu nội bộ; không có điều khoản thu khách hàng.

Thiết bị gửi yêu cầu R-20 cho EVT-20 hai lần cùng nội dung; sau đó một nhân viên gửi R-21 khác mã nhưng cũng đòi tính lại đúng hai kiện trong cùng EVT-20. Chưa có người có thẩm quyền duyệt tiền.

**Đầu ra:** xác định tập kiện và tổng tiền đủ căn cứ đề xuất, phân loại hai kiểu gửi trùng, ghi trạng thái khoản tiền và quyền thu khách hàng. Nêu cách giữ ngoại lệ K-24 mà không khóa nhầm ba kiện đã nhận.

### Bài 3. Sự kiện đến muộn và đồng hồ lệch

Thỏa thuận C3 áp dụng điều kiện thời gian của V3: miễn 60 phút sau khi xe sẵn sàng, sau đó 150.000 đồng/khối 30 phút, làm tròn lên một lần. Chỉ có một nguyên nhân do kho, không có bốc xếp lại.

Bản kết thúc chờ ghi 21:31, được máy chủ nhận 21:32. Bản sẵn sàng ghi giờ thiết bị 20:08 nhưng đến máy chủ lúc 22:10 sau mất mạng; chưa biết đồng hồ thiết bị có đúng không. Sau xác minh, xác nhận cổng và người phụ trách dỡ chứng minh xe đã sẵn sàng đúng giờ hẹn lúc 20:00, kết thúc 21:31 đúng. Cả hai mốc cùng ngày và múi giờ. Chưa có phê duyệt tiền.

**Đầu ra:** nêu xử lý trước khi xác minh; dựng lại mốc sau xác minh, tính thời gian/phí dự kiến và bên chịu đề xuất; chỉ ra dữ liệu phải giữ để giải thích việc sửa mốc và trạng thái chưa được tự kết luận.

### Bài 4. Thiết kế điều chỉnh sau chốt và đối soát ba dòng tiền

Hồ sơ CP-LH40 độc lập áp dụng V3. Xe sẵn sàng 15:00, hết chờ 17:00. Kho chịu 30 phút, KH-A chịu 30 phút sau miễn phí, không chồng lấn. Có một lần bốc xếp lại do kho đủ điều kiện 200.000 đồng. Hồ sơ đã chốt phí chờ 300.000 đồng và bốc xếp 200.000 đồng; kho chịu 350.000 đồng, KH-A chịu 150.000 đồng. Nhà cung cấp đã được trả 500.000 đồng; KH-A chưa trả phí thu lại.

Sau chốt, bằng chứng đã được xác minh cho thấy 10 phút từng quy cho KH-A thực ra do kho, nhưng điều chỉnh tiền chưa được duyệt. Nhà cung cấp đồng thời gửi chứng từ mới đòi thêm 500.000 đồng cho đúng hai dịch vụ cũ, không có dịch vụ mới. Bảng kê COD phải thu 2.000.000 đồng, thực thu 1.950.000 đồng. Không có thỏa thuận bù trừ COD với phí.

**Đầu ra:** tính phân bổ mới và chênh lệch điều chỉnh; lập bảng quyết định cho điều chỉnh, yêu cầu trùng và COD; viết ít nhất bốn tiêu chí Given–When–Then để nghiệm thu luồng này, bao gồm quyền duyệt và việc giữ bản gốc.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng chờ | 95 phút |
| Phần tính phí | 95 − 60 = 35 phút |
| Số khối/phí theo V3 | 2 khối; 300.000 đồng |
| Nhà cung cấp đề nghị | 450.000 đồng |
| Chênh lệch cần giải thích | 150.000 đồng cao hơn số tính lại |
| KH-A chịu đề xuất | 300.000 × 25/35, làm tròn = 214.286 đồng |
| Kho chịu đề xuất | 300.000 − 214.286 = 85.714 đồng |

Phân bổ này dùng đúng quy tắc làm tròn bổ sung của đề và bảo toàn tổng 300.000 đồng. Không làm tròn 10 phút và 25 phút thành hai khoản 150.000 đồng vì sẽ sai cách chia trách nhiệm.

Giữ nguyên số đề nghị 450.000 đồng, số tính lại 300.000 đồng và chênh lệch 150.000 đồng cùng lý do để đối soát; chưa tự kết luận số được duyệt hay thực trả. Bản gửi lại cùng khóa chỉ trả kết quả đã có, không tạo thêm phí hoặc lần thao tác. COD phải thu hộ vẫn 900.000 đồng, chưa thể kết luận đã thu COD, đã thu phí hoặc đã trả nhà cung cấp khi chưa có giao dịch và đối soát tương ứng.

### Đáp án Bài 2

- Tập đủ căn cứ là K-21 và K-22; số tiền đề xuất 2 × 30.000 = **60.000 đồng** cho kho chịu. K-23 đã nhận nhưng chưa có thao tác tính phí; K-24 chưa nhận nên không nằm trong số lượng tính. Số kiện nhận và số kiện thực bốc xếp lại là hai đại lượng khác nhau.
- Hai lần R-20 là gửi lại cùng khóa yêu cầu: ghi nhận một kết quả. R-21 khác mã yêu cầu nhưng trùng sự kiện nghiệp vụ, loại phí và tập kiện: liên kết nghi trùng với EVT-20, chưa thêm vào tổng. Chỉ chống trùng theo R-20 sẽ bỏ lọt kiểu thứ hai.
- Nếu bằng chứng và quy tắc B2 đã kiểm tra đầy đủ, hồ sơ là **chờ duyệt**, chưa phải khoản đã trả. Không tạo khoản phải thu khách hàng vì B2 không có quyền thu lại; “kho chịu nội bộ” không tương đương “khách trả”.
- Ghi nhận ba kiện đã nhận theo bằng chứng, mở ngoại lệ thiếu K-24 và giữ lịch sử bảng kê. Không xóa trạng thái nhận của ba kiện còn lại để ép khớp đủ bốn kiện kế hoạch.

### Đáp án Bài 3

Trước xác minh, lưu hai bản gốc và đặt chờ bằng chứng thời gian; không dùng 22:10 làm giờ sẵn sàng, không tính phút âm và cũng không tự áp phí tối đa. Giờ nhận máy chủ chỉ cho biết lúc đồng bộ, không chứng minh lúc xe sẵn sàng.

Sau xác minh: lấy 20:00 đến 21:31 = **91 phút**, trừ 60 còn **31 phút**, làm tròn lên thành **2 khối**, phí dự kiến **300.000 đồng**; đề xuất kho chịu toàn bộ do đây là nguyên nhân duy nhất đã xác minh. Dùng nhầm 20:08 sẽ ra 23 phút tính phí và chỉ 150.000 đồng, nên việc sửa mốc phải giải thích được.

Giữ giờ thiết bị 20:08, giờ máy chủ nhận 22:10, mốc đã xác minh 20:00, nguồn xác nhận, người xác minh, thời điểm sửa và lý do lệch đồng hồ. Sau khi đủ bằng chứng có thể trình chờ duyệt; chưa tự chuyển thành được duyệt, đã trả hoặc đã thu. Luồng kiện hàng vẫn dựa trên bằng chứng vận hành riêng.

### Đáp án Bài 4

Tổng thời gian chờ 120 phút, trừ miễn phí còn 60 phút nên phí chờ vẫn 300.000 đồng. Sau xác minh, kho chịu 40 phút và KH-A chịu 20 phút: kho chịu phí chờ 200.000 đồng, cộng bốc xếp 200.000 thành **400.000 đồng**; KH-A chịu **100.000 đồng**. Tổng chi vẫn 500.000 đồng.

| Vấn đề | Quyết định đề xuất và trạng thái đúng |
|---|---|
| Đổi trách nhiệm sau chốt | Lập điều chỉnh tham chiếu CP-LH40: kho +50.000, KH-A −50.000 đồng; tổng bằng 0. Giữ bản gốc 350.000/150.000; điều chỉnh chờ duyệt, chưa tự thay số đã chốt |
| Nhà cung cấp gửi chứng từ mới | Liên kết nghi trùng hai dịch vụ đã trả; chưa tạo thêm phải trả 500.000 đồng chỉ vì mã chứng từ khác. Yêu cầu được giải quyết trong đối soát với bằng chứng cùng dịch vụ |
| Khoản đã trả N | Vẫn ghi đã trả 500.000 đồng; chuyển trách nhiệm nội bộ không tự sinh lần thanh toán mới hoặc hoàn tiền từ N |
| Khoản thu lại KH-A | Mức mới 100.000 đồng chỉ có hiệu lực sau khi điều chỉnh được duyệt và xử lý theo kỳ; chưa ghi đã thu vì KH-A chưa trả |
| COD | Thiếu 50.000 đồng so với 2.000.000 đồng phải thu hộ; mở ngoại lệ COD riêng. Không bù thiếu COD với khoản giảm phí 50.000 đồng dù hai con số bằng nhau |

Tiêu chí nghiệm thu gợi ý:

1. **Given** CP-LH40 đã chốt và bằng chứng mới đã xác minh, **When** người lập đề xuất thay trách nhiệm, **Then** hệ thống tạo điều chỉnh +50.000/−50.000 đồng liên kết bản gốc, giữ số và lịch sử kỳ cũ.
2. **Given** điều chỉnh còn chờ duyệt, **When** người không có quyền duyệt cố áp dụng, **Then** không đổi phân bổ có hiệu lực và ghi nhận thao tác bị từ chối theo cơ chế kiểm soát.
3. **Given** người có thẩm quyền phê duyệt điều chỉnh, **When** cập nhật đối soát kỳ thích hợp, **Then** xem được phân bổ mới 400.000/100.000 đồng cùng cầu nối chênh lệch, tổng chi vẫn 500.000 đồng và không phát sinh thanh toán N lần hai.
4. **Given** chứng từ mới trỏ đúng dịch vụ đã trả, **When** nhập đối soát, **Then** đánh dấu nghi trùng và không cộng thêm 500.000 đồng vào phải trả trước khi xử lý.
5. **Given** COD thực thu 1.950.000 đồng, **When** đối chiếu với bảng kê 2.000.000 đồng, **Then** ghi thiếu COD 50.000 đồng riêng, không tự bù với giảm phí và không đánh dấu KH-A đã trả phí.

</details>

## Câu hỏi tự kiểm tra

1. Một sự kiện chuyển tải có thật đã đủ để tạo khoản phải thu khách hàng chưa? Còn phải kiểm tra những nhóm căn cứ nào?
2. Vì sao “đã duyệt trả nhà cung cấp”, “bên chịu cuối cùng” và “đã thu lại” cần lưu riêng?
3. Khi một đơn có nhiều kiện đi các chuyến khác nhau, nên chọn phạm vi tính phí từ đơn hay từ dịch vụ thực tế? Vai trò của vận đơn và lần giao là gì?
4. Hai nguyên nhân cùng tồn tại trong một khoảng 15 phút có được tự cộng thành 30 phút trách nhiệm không? Cần làm rõ gì trong thỏa thuận?
5. Nếu biểu phí mới có hiệu lực sau khi hồ sơ được duyệt, tại sao không tính lại mọi hồ sơ cũ theo giá mới?
6. Bằng chứng giao hàng chặng cuối có thay biên bản bàn giao trung chuyển và bảng kê COD được không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa đủ.** Phải kiểm tra dịch vụ nằm ngoài giá cơ sở, quy tắc/phiên bản hiệu lực, tập kiện và số lượng đủ điều kiện, nguyên nhân, quyền thu lại cùng bằng chứng và phê duyệt. Có chi phí thực tế không tự sinh nghĩa vụ khách hàng.
2. **Đó là ba mốc/vai trò khác nhau.** Doanh nghiệp có thể duyệt trả nhà xe trước, nhận phần kho chịu nội bộ và vẫn chưa thu được phần khách chịu. Gộp chúng sẽ báo sai công nợ hoặc thu nhầm bên.
3. **Chọn phạm vi dịch vụ thực tế theo đơn vị tính đã thỏa thuận.** Kiện xác định phần hàng thực tham gia; đơn là nhu cầu thương mại, vận đơn là hồ sơ vận chuyển, lần giao là lần thực hiện giao ở chặng cuối. Chúng không tự thay thế nhau để nhân phí cho phần hàng không chịu tác động.
4. **Không được tự cộng.** Một khoảng thực tế chỉ dài 15 phút. Phải chốt cách loại trừ, ưu tiên hoặc chia khoảng giao nhau theo thỏa thuận; không nhân đôi thời gian chỉ vì có hai mã nguyên nhân.
5. **Hồ sơ phải giữ căn cứ hiệu lực tại mốc chọn phiên bản đã thống nhất.** Tự thay giá sẽ làm mất khả năng tái hiện quyết định và kết quả kỳ cũ. Nếu có thỏa thuận điều chỉnh hồi tố hợp lệ thì xử lý bằng luồng điều chỉnh, quyền duyệt và liên kết rõ ràng, không ghi đè lặng lẽ.
6. **Không thay thế toàn bộ.** Bằng chứng giao hàng có thể xác nhận một lần giao nhưng không chứng minh toàn bộ thời gian chờ, tập kiện và trách nhiệm tại kho trước đó. Thu COD còn cần số phải thu, số thực thu và đối soát tiền; ký nhận hàng không tự chứng minh đã thu đủ hoặc đã trả phí phát sinh.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ truy về được sự kiện, chuyến/chặng, điểm trung chuyển và tập kiện bị ảnh hưởng; thử loại một kiện không tham gia khỏi phí tính theo kiện.
- [ ] Lưu và tái hiện được mã thỏa thuận, phiên bản hiệu lực, đơn vị tính, miễn phí, cách làm tròn, trần và phần loại trừ nếu có.
- [ ] Phân biệt số nhà cung cấp yêu cầu, số tính lại, số được duyệt, số thực trả, số được thu lại và số thực thu; chênh lệch có lý do.
- [ ] Kiểm tra tổng phân bổ bằng tổng được duyệt theo cùng tiền tệ/cơ sở thuế; các khoảng nguyên nhân không bị cộng chồng và sai số làm tròn có quy tắc xử lý.
- [ ] Gửi lại cùng khóa yêu cầu và gửi khác khóa cho cùng dịch vụ đều không tạo thêm phải trả ngoài căn cứ thực tế.
- [ ] Nhận sự kiện sai thứ tự hoặc sau mất mạng vẫn giữ giờ xảy ra, giờ nhận, nguồn giờ và quy trình xác minh; không tạo phút âm hay tự thu tối đa.
- [ ] Bàn giao một phần không kéo kiện thiếu vào lượng tính phí và không đổi sai trạng thái các kiện đã nhận; giữ được phiên bản bảng kê.
- [ ] Thiếu bằng chứng hoặc quyền thu lại thì treo đúng phần tiền chưa đủ căn cứ; không tự cộng phí vào COD hay tự gán lỗi cho bên cuối có quét.
- [ ] Người duyệt đúng hạn mức thấy đầy đủ bằng chứng và tổng các dòng liên quan; thay bên chịu hoặc tăng tiền sau duyệt kích hoạt duyệt lại theo quy trình.
- [ ] Sửa sau chốt tạo điều chỉnh liên kết, giữ giá trị cũ/mới và kỳ xử lý; thử nghiệm không làm thanh toán nhà cung cấp lần hai.
- [ ] Đối soát phát hiện chứng từ khác mã nhưng cùng dịch vụ; khoản trả nhà cung cấp và khoản thu lại từ khách có trạng thái độc lập.
- [ ] Đối chiếu bảng kê COD với thực thu riêng; chênh lệch COD không tự bù với phí và bằng chứng giao hàng không tự đánh dấu tiền đã thu.

## Kết luận

Một hồ sơ chi phí phát sinh đáng tin cậy cần nối được bốn mắt xích: **sự kiện thực tế → thỏa thuận có hiệu lực → quyết định trách nhiệm → kết quả đối soát tiền**. Giữ riêng các đối tượng hàng hóa, các vai trò thanh toán và các trạng thái giúp tránh ba lỗi phổ biến: tính tiền từ quét trùng, thu nhầm cả đơn khi chỉ một phần kiện bị ảnh hưởng, và bù phí phát sinh vào COD khi chưa có quyền. Với BA logistics, giá trị không chỉ là ra một con số, mà là làm cho con số đó giải thích được, duyệt đúng và sửa sai có dấu vết.

## Tài liệu tham khảo

Các nguồn chính thống sau phục vụ tra cứu mô hình dữ liệu, điều kiện dịch vụ và cách phân định chi phí. V3 cùng các mức phí trong bài là giả định học tập, không trích từ các nguồn này; chỉ áp dụng điều kiện thực tế sau khi xác định đúng phạm vi và được người có thẩm quyền xác nhận.

1. [ICC – Incoterms® rules](https://iccwbo.org/business-solutions/incoterms-rules/): Tra cứu việc phân định chi phí và nghĩa vụ giữa người mua/người bán trong điều kiện thương mại; không nhầm phân định đó với quyền tự thu phí theo hợp đồng dịch vụ logistics.
2. [FIATA – International Federation of Freight Forwarders Associations](https://fiata.org/): Tra cứu bộ Model Rules for Freight Forwarding Services và tài liệu về điều kiện dịch vụ giao nhận khi đặt câu hỏi về phạm vi dịch vụ, chi phí và trách nhiệm; không mặc định bộ quy tắc áp dụng cho mọi thỏa thuận.
3. [GS1 – EPCIS](https://www.gs1.org/standards/epcis): Tra cứu cấu trúc sự kiện, thời điểm và bối cảnh theo dõi hàng để nối chứng cứ bàn giao với hồ sơ phát sinh; dữ liệu sự kiện không tự quyết định ai chịu tiền.
4. [UNECE – UN/CEFACT](https://unece.org/trade/uncefact): Tra cứu mô hình dữ liệu thương mại, vận tải và Cross Industry Invoice để thiết kế liên kết chứng từ dịch vụ, dòng phí và đối soát thay vì chỉ lưu một tổng tiền rời rạc.
