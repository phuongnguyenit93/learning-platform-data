# Phân định trách nhiệm của CRM, hệ thống bán hàng, ERP, kho và cổng thanh toán

Một đơn hàng có thể xuất hiện trong năm hệ thống nhưng không vì thế mà có năm nơi được quyền quyết định cùng một sự thật. CRM có thể hiển thị “đã hoàn”, trong khi cổng thanh toán vẫn đang xử lý. Kho có thể đã nhận lại hàng, trong khi kế toán chưa ghi chứng từ điều chỉnh. Nếu BA gom tất cả thành một cột “trạng thái đơn”, những khác biệt có ý nghĩa nghiệp vụ sẽ bị che mất.

Bài học này thuộc năng lực lập bản đồ hệ thống doanh nghiệp trong Business Analysis: xác định hệ thống nào làm chủ quyết định, hệ thống nào xác nhận sự kiện, dữ liệu nào được sao chép và ai chịu trách nhiệm khi các bên chưa khớp nhau. Trọng tâm là ranh giới nghiệp vụ, không phải lựa chọn phần mềm hay thiết kế chi tiết API.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của năm hệ thống bằng năng lực và bằng chứng, thay vì dựa vào tên màn hình.
- Chỉ định nguồn có thẩm quyền cho từng dữ kiện, cùng các bản sao phục vụ tra cứu.
- Nối mã khách, cơ hội, đơn, dòng hàng, giữ hàng, thanh toán và chứng từ mà không giả định chúng có cùng mã.
- Mô tả trạng thái hàng, tiền, nghĩa vụ với khách và chứng từ tại cùng một thời điểm.
- Xử lý một kết quả thu tiền đến sau khi quyền giữ hàng đã hết mà không bán âm hoặc tự ý sửa giao dịch.
- Viết tiêu chí nghiệm thu cho việc phân định trách nhiệm giữa các hệ thống.

**Giả định của bài:** cửa hàng có năm hệ thống tách biệt như mô tả bên dưới. Ở một doanh nghiệp khác, một sản phẩm có thể bao gồm nhiều năng lực. BA vẫn phải phân định chủ sở hữu dữ kiện bên trong sản phẩm đó, không máy móc áp dụng ranh giới theo tên phần mềm.

## 2. Phân định theo câu hỏi mà mỗi hệ thống có quyền trả lời

### 2.1. Bản đồ năng lực tối thiểu

| Năng lực | Hệ thống làm chủ trong tình huống này | Dữ kiện có thẩm quyền | Không được suy rộng thành |
|---|---|---|---|
| Quản lý quan hệ khách hàng và cơ hội | CRM | Mã khách, cơ hội, diễn biến chăm sóc, cơ hội đã được chấp nhận | Tiền đã thực thu, hàng còn khả dụng hoặc hoàn tiền đã thành công |
| Xác định nghĩa vụ thực hiện với khách | Hệ thống bán hàng | Đơn, dòng hàng, số lượng đặt, giá bán, hạn giữ, yêu cầu trả hàng và phương án xử lý đơn | Quyền sửa số tồn tại kho hoặc tạo một giao dịch thu thành công ở cổng |
| Quản lý hàng và khả năng cấp hàng | Kho | Số lượng thực tế đạt, lượng đang giữ, khả dụng, thực xuất, thực nhập | Tiền đã thu, số tiền phải hoàn hoặc người có quyền duyệt hoàn |
| Thực hiện và xác nhận thu, hoàn | Cổng thanh toán | Mã giao dịch, trạng thái thu/hoàn, số tiền và sự kiện do cổng xác nhận | Khách đã nhận hàng hoặc công nợ ERP đã được hạch toán |
| Ghi nhận chứng từ và công nợ | ERP | Hóa đơn, phiếu thu, điều chỉnh và kết quả đối trừ đã ghi nhận | Hàng đã thực nhận hoặc cổng đã hoàn nếu chưa có bằng chứng tương ứng |

“Làm chủ” không có nghĩa là được tự làm mọi việc. Bán hàng làm chủ nghĩa vụ với khách nhưng yêu cầu hoàn vẫn cần kiểm soát phê duyệt. ERP ghi nhận phiếu thu từ bằng chứng có thẩm quyền, không tự biến một lệnh thu đang chờ thành tiền đã thu.

### 2.2. Tách quyền ghi, quyền xác nhận và quyền hiển thị

Với mỗi dữ kiện quan trọng, BA cần trả lời ba câu hỏi:

1. **Ai được tạo hoặc thay đổi dữ kiện gốc?** Ví dụ, kho xác nhận đã thực nhập một bộ hàng.
2. **Ai được xác nhận kết quả?** Cổng xác nhận hoàn thành hoàn tiền; việc bán hàng gửi yêu cầu hoàn chưa phải là kết quả.
3. **Ai được hiển thị bản sao?** CRM có thể hiển thị trạng thái hoàn để hỗ trợ khách, nhưng phải ghi rõ nguồn và thời điểm cập nhật.

Một màn hình tiện dụng không làm thay đổi nguồn có thẩm quyền. Nếu CRM hiển thị “hoàn thành” nhưng HT42 tại cổng còn chờ, phải giữ trạng thái tiền là “chờ xác nhận”, tra cứu giao dịch gốc và sửa bản sao sai. Không phát sinh lệnh hoàn mới chỉ để khiến hai màn hình giống nhau.

### 2.3. Một giao dịch có nhiều trục trạng thái

Thay vì một trạng thái chung như “xong”, hãy tách:

| Trục trạng thái | Ví dụ | Nguồn xác nhận |
|---|---|---|
| Thương mại | Đã tạo đơn, đang thực hiện, đã giao đủ, đã chấp nhận trả một phần | Bán hàng, dựa trên bằng chứng thực hiện |
| Hàng hóa | Đang giữ, đã xuất, đã thực nhập hàng trả đạt | Kho |
| Tiền | Chưa xác nhận thu, thu thành công, hoàn đang chờ, hoàn thành công | Cổng thanh toán |
| Chứng từ và công nợ | Chưa ghi chứng từ, đã ghi thu và đối trừ, đã điều chỉnh | ERP |
| Quan hệ khách hàng | Cơ hội được chấp nhận, đã thông báo kết quả xử lý | CRM |

Các trục có thể cập nhật khác thời điểm. “Đã thu” và “chưa xuất” không tự mâu thuẫn. “Đã hết giữ hàng” và “thu đến muộn” là một ngoại lệ cần xử lý, không phải lý do sửa lịch sử để trông như mọi việc đã diễn ra đúng thứ tự.

## 3. Những cam kết liên thông BA cần đặc tả

### 3.1. Hướng truyền thông tin và ý nghĩa nghiệp vụ

```mermaid
flowchart LR
    C["CRM<br/>Khách và cơ hội"] -->|"Cơ hội được chấp nhận"| S["Bán hàng<br/>Đơn và nghĩa vụ với khách"]
    S -->|"Đề nghị giữ / xuất"| W["Kho<br/>Giữ, xuất, nhập"]
    W -->|"Kết quả giữ, thực xuất, thực nhập"| S
    S -->|"Lệnh thu / hoàn được phép"| P["Cổng thanh toán<br/>Thực thu, thực hoàn"]
    P -->|"Kết quả giao dịch"| S
    S -->|"Đơn, trả hàng, căn cứ điều chỉnh"| E["ERP<br/>Chứng từ và công nợ"]
    P -->|"Bằng chứng / bảng kê giao dịch"| E
    W -->|"Bằng chứng thực xuất / thực nhập"| E
    S -->|"Tóm tắt để chăm sóc khách"| C
```

Mỗi mũi tên cần được hiểu là một cam kết, không chỉ là “có tích hợp”:

| Điểm nối | Nội dung tối thiểu | Điều kiện và cách xử lý nếu chưa thành công |
|---|---|---|
| CRM → bán hàng | Mã khách, mã cơ hội, căn cứ chuyển sang đặt hàng | Chuyển lại cùng cơ hội theo cùng ý định tạo đơn không được tự sinh thêm đơn |
| Bán hàng → kho | Đơn, dòng, hàng, số lượng, hạn giữ | Chỉ coi là giữ thành công khi kho xác nhận; yêu cầu gửi đi không làm tăng quyền giữ |
| Kho → bán hàng | Mã giữ/phiếu xuất/phiếu nhập, dòng đơn, số lượng, kết quả | Phân biệt “đề nghị xuất” với “đã thực xuất” và “khách đã nhận” |
| Cổng → bán hàng, ERP | Mã giao dịch, mã sự kiện, loại kết quả, tiền, tham chiếu đơn/hoàn | Nhận trùng không ghi nhận tiền lần hai; không tự coi thiếu sự kiện là giao dịch thất bại |
| Bán hàng → ERP | Đơn, dòng, trả hàng, số tiền và căn cứ đã duyệt | Ghi nhận có thể chậm; phải theo dõi chứng từ đang chờ, không tạo lại giao dịch cổng |
| Kho → ERP | Phiếu xuất/nhập, số lượng thực tế, tham chiếu đơn | Không dùng số lượng đề nghị thay cho số thực xuất hoặc thực nhập |

BA chưa cần chọn cơ chế truyền cụ thể để xác định những điều này. Điều cần chốt trước là: một bên được gửi gì, bên nhận được thay đổi gì và bằng chứng nào đủ để kết luận thành công.

### 3.2. Phân biệt lệnh, sự kiện và bản sao

- **Lệnh:** “Đề nghị hoàn 450.000 đồng cho yêu cầu này.” Lệnh có thể bị từ chối hoặc đang chờ.
- **Sự kiện:** “Cổng đã hoàn thành HT42 với số tiền 450.000 đồng.” Đây là bằng chứng kết quả đã xảy ra tại nguồn.
- **Bản sao phục vụ tra cứu:** CRM hiển thị “HT42 đang chờ” dựa trên lần đồng bộ gần nhất.

Nếu không phân biệt, người hỗ trợ có thể xem “đã gửi hoàn” là “khách đã nhận lại tiền”, hoặc người bán có thể tự nhập “thu thành công” để cho đơn đi tiếp.

### 3.3. Nối mã không chỉ ở cấp đơn

Một đơn có thể có nhiều dòng, nhiều lần xuất, nhiều khoản thu và nhiều lần hoàn. Vì vậy, không nên nối mọi bảng chỉ bằng mã đơn rồi cộng trực tiếp: các quan hệ một-nhiều có thể nhân bản số tiền.

Bảng nối mã cần ghi được:

- Hệ thống nguồn, loại đối tượng, mã đối tượng.
- Mã đối tượng liên quan và loại quan hệ: thuộc đơn, thực hiện cho dòng, điều chỉnh cho chứng từ, hoàn cho khoản thu.
- Số lượng hoặc số tiền được phân bổ nếu một giao dịch liên quan nhiều dòng.
- Mã yêu cầu nghiệp vụ và mã giao dịch do hệ thống đích cấp.
- Mã sự kiện riêng để nhận biết việc gửi lại cùng một thông báo.

**Hai lớp chống ghi nhận trùng cần tách biệt:**

1. Cùng mã sự kiện từ cùng nguồn được gửi lại: lưu dấu lần nhận lại nhưng không áp dụng tác động tiền hoặc hàng lần nữa.
2. Hai mã sự kiện khác nhau cùng mô tả một kết quả của một giao dịch: vẫn chỉ được ghi một tác động tương ứng cho giao dịch đó.

Mã sự kiện không thay thế mã giao dịch. Mã đơn cũng không phải khóa chống trùng cho mọi lần hoàn: một đơn có thể được hoàn nhiều phần hợp lệ. Khi đối soát, phải phân biệt gửi lại một yêu cầu cũ với một yêu cầu mới.

### 3.4. Trạng thái đến chậm không được xóa sự thật đã xác nhận

Nếu không nhận được kết quả đúng hạn:

1. Kiểm tra mã yêu cầu và giao dịch tại nguồn có thẩm quyền.
2. Giữ riêng trạng thái “chưa biết” hoặc “chờ đối soát”.
3. Xác định còn được thực hiện nghĩa vụ hàng hóa hay phải xử lý bù, chẳng hạn hoàn tiền.
4. Theo dõi tới kết quả cuối và ghi người chịu trách nhiệm.

“Xử lý bù” là một nghiệp vụ mới có bằng chứng riêng. Hoàn tiền sau khi không thể giao không đồng nghĩa xóa khoản thu ban đầu hay sửa nó thành “chưa từng thu”.

## 4. Ranh giới hệ thống phải đi cùng ranh giới quyền

Bản đồ hệ thống chỉ hữu ích nếu hành động của con người cũng có giới hạn rõ ràng.

| Vai trò | Hành động được phép | Phạm vi và kiểm soát | Hành động không được phép |
|---|---|---|---|
| Người bán | Tạo đơn, đề nghị trả/hoàn, theo dõi xử lý | Cửa hàng được giao; lưu người đề nghị và dòng hàng | Tự duyệt đề nghị của mình; tự ghi một giao dịch cổng là thành công |
| Nhân viên kho | Xác nhận thực xuất, thực nhận và kết quả kiểm hàng | Kho được giao; có phiếu và số lượng thực tế | Tự sửa giá hoàn; tự tạo giao dịch hoàn |
| Người duyệt | Chấp thuận hoặc từ chối theo phạm vi ủy quyền | Không là người đề nghị; ủy quyền còn hiệu lực lúc duyệt | Duyệt vượt quyền, hết hạn hoặc bỏ qua hồ sơ thiếu |
| Kế toán | Đối soát, ghi chứng từ, xuất bảng kê được phép | Đơn vị được phân quyền; đối soát độc lập với người bán | Sửa giao dịch nguồn để ép khớp; lấy dữ liệu đơn vị ngoài quyền |
| Người hỗ trợ khách | Tra cứu và thông báo tiến độ đã xác minh | Dùng mã tham chiếu, nguồn và thời điểm kiểm tra | Hứa đã hoàn khi cổng chưa xác nhận kết quả cuối |

Trong chính sách giả lập, trước khi chọn cấp duyệt phải kiểm tra số tiền là **số nguyên dương**. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước, chưa chọn cấp duyệt. Khi hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20 triệu đồng; giám đốc duyệt từ 20 triệu đồng. Kiểm soát “người duyệt khác người đề nghị” vẫn áp dụng cùng với ngưỡng và phạm vi ủy quyền.

Với yêu cầu hoàn 450.000 đồng trong bài, số tiền thuộc cấp trưởng bộ phận **chỉ sau khi** hồ sơ đã hợp lệ, đủ căn cứ và người duyệt không trùng người đề nghị. Kho là bên xác nhận thực nhận hàng; kho không trở thành bên quyết định số tiền hoàn.

Một nhật ký quyết định nên lưu: mã yêu cầu, mã đơn/dòng, số tiền, phiên bản quy tắc, bằng chứng, người đề nghị, người duyệt, phạm vi ủy quyền, giờ gửi duyệt, giờ quyết định và mã kết quả ở cổng. Từ đó có thể đo:

- **Thời gian chờ duyệt:** giờ quyết định trừ giờ hồ sơ hợp lệ, đủ chứng từ được gửi vào hàng đợi duyệt; đo riêng thời gian chờ khách/nhân viên bổ sung.
- **Tỷ lệ sai cấp:** số hồ sơ hợp lệ, đủ chứng từ được chuyển sai cấp so với quy tắc áp dụng, chia tổng hồ sơ hợp lệ, đủ chứng từ đã được phân cấp trong kỳ. Ghi rõ cách đếm nếu có tái chuyển; không lấy hồ sơ chưa đủ điều kiện làm “chọn đúng cấp”.

Những phép đo này đánh giá luồng trách nhiệm. Chúng không thể tính ra số cụ thể nếu chưa có nhật ký thời gian và kết quả phân cấp.

## 5. Bài thực hành: một đơn hàng qua năm hệ thống

### 5.1. Dữ kiện

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng. Bỏ qua phí, thuế và chiết khấu. Mọi thời điểm cùng ngày, theo giờ Việt Nam.

CRM quản lý khách và cơ hội; bán hàng xác định nghĩa vụ với khách; kho quản lý tồn khả dụng; cổng thanh toán xác nhận thu, hoàn; ERP quản lý chứng từ và công nợ.

| Giờ | Dữ kiện |
|---|---|
| 08:55 | CRM có khách KH8 và cơ hội CH42 đã được chấp nhận. |
| 09:00 | Bán hàng tạo DH42 từ CH42, dòng L1 mua 2 bộ; hạn giữ đến 09:15. |
| 09:01 | Kho đầu ngày có 3 bộ đạt; GH42 giữ 2 bộ cho DH42. |
| 09:05 | Cổng xác nhận GD42 thu đủ 900.000 đồng, sự kiện E7. Cổng gửi lại E7 lúc 09:06. |
| 10:00 | Kho xuất 2 bộ cho L1 bằng PX42. Khách xác nhận nhận đủ lúc 11:00. |
| 11:02 | ERP lập HD42 ghi 900.000 đồng phải thu và PT42 đối trừ số tiền đã thu. |
| 15:00 | Bán hàng có yêu cầu TR42 trả 1 bộ; kho tiếp nhận NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP có DC42 giảm nghĩa vụ khách 450.000 đồng; cổng có HT42 hoàn đủ 450.000 đồng. |

Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị. Kho xác nhận thực nhận; kế toán đối soát độc lập. Người bán không được tự ghi giao dịch cổng. Các bước duyệt phải tuân thủ chính sách ở mục 4; đề bài không cho giờ từng bước duyệt.

### 5.2. Sản phẩm cần nộp

1. Bản đồ năng lực và hệ thống có thẩm quyền cho từng dữ kiện.
2. Sơ đồ tuần tự cho luồng chính, thể hiện cả E7 được gửi lại và việc trả hàng.
3. Bảng nối mã đủ để lần từ KH8 đến HT42 và ngược lại tới dòng hàng, chứng từ liên quan.
4. Bảng trạng thái tại 09:06, 11:02, 15:30, tách hàng, tiền, nghĩa vụ và chứng từ.
5. Ma trận quyền theo hành động, phạm vi dữ liệu, bằng chứng.
6. Nhật ký quyết định cho các điểm dễ sai: sự kiện thu trùng, chấp nhận hàng trả, duyệt hoàn và kết luận hoàn thành.

Không bịa thêm thời điểm đồng bộ CRM hoặc giờ duyệt. Nếu chưa có bằng chứng một bản sao đã cập nhật, ghi rõ “chưa biết thời điểm đồng bộ”.

### 5.3. Nhánh độc lập: tiền đến sau khi hết hàng

Lặp lại từ 09:01, **không cộng dồn với luồng trả hàng ở trên**:

- Không có E7 trước hạn giữ.
- 09:15 kho giải phóng quyền giữ.
- 09:16 hàng được bán hết cho người khác.
- 09:18 mới nhận được kết quả thu 900.000 đồng cho DH42.
- Không được bán âm và không chờ bổ sung hàng.

Hãy chỉ rõ nghĩa vụ với khách, ai xác minh giao dịch, ai quyết định xử lý, ai thông báo và bằng chứng nào đủ để kết luận tiền ròng bằng 0.

## 6. Tự đối chiếu: luồng chính

### 6.1. Sơ đồ tuần tự và điểm kiểm soát

Sơ đồ dưới đây biểu diễn trình tự nghiệp vụ cần có. Những bước kiểm soát không có giờ riêng trong đề được đặt theo quan hệ trước/sau, không phải thời điểm phát sinh mới.

```mermaid
sequenceDiagram
    participant C as CRM
    participant S as Bán hàng
    participant W as Kho
    participant P as Cổng thanh toán
    participant A as Người duyệt
    participant E as ERP / kế toán

    C->>S: CH42 được chấp nhận, tham chiếu KH8
    S->>S: 09:00 tạo DH42 / L1, 2 bộ
    S->>W: Yêu cầu giữ 2 bộ, hạn 09:15
    W-->>S: 09:01 GH42 giữ thành công
    P-->>S: 09:05 E7, GD42 thu 900.000 thành công
    S->>S: Ghi nhận một khoản thu; duy trì thực hiện đơn
    P-->>S: 09:06 gửi lại E7
    S->>S: Nhận diện trùng, không ghi khoản thu thứ hai
    W-->>S: 10:00 PX42 thực xuất 2 bộ cho L1
    S->>S: 11:00 ghi nhận khách đã nhận đủ
    S->>E: Căn cứ đơn và giao hàng
    P-->>E: Bằng chứng GD42 thu 900.000
    E->>E: 11:02 HD42 và PT42, đối trừ phải thu

    S->>S: 15:00 lập TR42, trả 1 bộ
    W-->>S: NK42, thực nhận 1 bộ, kiểm đạt và nhập lại
    S->>S: Kiểm tiền nguyên dương và đủ chứng từ
    S->>A: Đề nghị hoàn 450.000, gắn TR42 / L1
    A-->>S: Duyệt đúng quyền, khác người đề nghị
    S->>P: Lệnh hoàn đã duyệt, tham chiếu GD42
    S->>E: TR42 và căn cứ điều chỉnh
    E->>E: 15:30 DC42 giảm nghĩa vụ khách 450.000
    P-->>S: 15:30 HT42 hoàn thành 450.000
    P-->>E: Bằng chứng HT42
    E->>E: Đối soát thu, điều chỉnh và hoàn
    S-->>C: Tóm tắt trạng thái đã xác minh để hỗ trợ khách
```

Các điểm cần đọc đúng:

- Không có khoản thu mới ở 09:06. Đó là lần nhận lại cùng E7, không phải khách trả thêm 900.000 đồng.
- Việc xuất PX42 và khách nhận đủ là hai sự kiện khác nhau.
- NK42 là bằng chứng hàng quay lại, không tự nó xác nhận hoàn tiền.
- DC42 giảm nghĩa vụ thương mại đã ghi nhận; HT42 chứng minh tiền đã hoàn. Hai mã phục vụ hai mục đích.
- Việc cập nhật CRM trong sơ đồ là yêu cầu liên thông đề xuất; đề không cung cấp giờ cập nhật thực tế.

### 6.2. Bảng nối mã tham khảo

| Mã | Hệ thống / đối tượng | Quan hệ cần lưu |
|---|---|---|
| KH8 | CRM / khách | Khách của CH42 và DH42 |
| CH42 | CRM / cơ hội | Cơ hội nguồn của DH42 |
| DH42 | Bán hàng / đơn | Có dòng L1; liên kết KH8 và CH42 |
| L1 | Bán hàng / dòng đơn | 2 bộ X × 450.000; là dòng được giữ, xuất và trả một phần |
| GH42 | Kho / quyền giữ | Giữ 2 bộ cho DH42 / L1, hạn ban đầu 09:15 |
| GD42 | Cổng / giao dịch thu | Thu 900.000 cho DH42; nguồn tiền để hoàn HT42 |
| E7 | Cổng / sự kiện | Thông báo kết quả GD42; được nhận ở 09:05 và gửi lại 09:06 |
| PX42 | Kho / phiếu xuất | Thực xuất 2 bộ cho DH42 / L1, sử dụng lượng đã giữ |
| HD42 | ERP / chứng từ phải thu | Ghi nhận 900.000 cho DH42 và dòng liên quan L1 |
| PT42 | ERP / phiếu thu | Bằng chứng thu GD42, đối trừ HD42; không nhân đôi theo số lần nhận E7 |
| TR42 | Bán hàng / trả hàng | Trả 1 bộ thuộc DH42 / L1, căn cứ đề nghị hoàn 450.000 |
| NK42 | Kho / phiếu nhập trả | Thực nhận 1 bộ đạt gắn TR42 và L1 |
| DC42 | ERP / điều chỉnh | Giảm 450.000, gắn HD42 và TR42 |
| HT42 | Cổng / giao dịch hoàn | Hoàn 450.000 từ GD42, gắn yêu cầu đã duyệt của TR42 |

Bảng này mô tả quan hệ nghiệp vụ, không yêu cầu mọi hệ thống cùng lưu tất cả mã. Cần có đường tra cứu tin cậy qua các quan hệ. Khi xuất bảng đối soát, phải giữ được các tham chiếu để kiểm toán ngược từ HT42 về yêu cầu đã duyệt và hàng thực nhận.

### 6.3. Trạng thái tại ba mốc

Đơn vị tiền trong bảng là đồng. “Chưa có chứng từ” là trạng thái ghi nhận ERP theo dữ kiện, không phải bằng chứng chưa thu tiền.

| Hệ thống / trục | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM | KH8, CH42 đã được chấp nhận; giờ đồng bộ trạng thái đơn chưa được cho | Cơ hội nguồn vẫn là CH42; không dùng CRM thay bằng chứng giao/thu | Có thể hiển thị trả 1 bộ, hoàn 450.000 nếu đã đồng bộ; phải dẫn về TR42/HT42 |
| Bán hàng | DH42/L1 đặt 2 bộ; đã ghi một khoản thu 900.000; chưa xuất | Đã thực hiện giao đủ 2 bộ, khách xác nhận lúc 11:00 | Đã xử lý trả 1 bộ, bán ròng 1 bộ; yêu cầu hoàn 450.000 đã có kết quả thành công |
| Kho | 3 bộ vật lý đạt; giữ 2; khả dụng 1 | Còn 1 bộ đạt; giữ 0; khả dụng 1 | Có 2 bộ đạt sau nhập trả; giữ 0; khả dụng 2 trong phạm vi đơn này, không có nghiệp vụ khác |
| Cổng thanh toán | GD42 thu thành công 900.000; E7 gửi lại không tăng tiền; chưa có hoàn | Một khoản thu 900.000, chưa hoàn | GD42 thu 900.000, HT42 hoàn 450.000; thu ròng 450.000 |
| ERP | Chưa có HD42/PT42 trong dữ kiện; ghi nhận đang chờ, không tạo thu lần hai | HD42 phải thu 900.000; PT42 đối trừ 900.000; phải thu còn 0 | HD42 trừ DC42 còn nghĩa vụ ròng 450.000; thu ròng 450.000; không còn phải thu hay phải hoàn sau đối soát đủ |
| Nghĩa vụ còn phải thực hiện với khách | Giao 2 bộ theo đơn, dựa trên giữ hàng còn hiệu lực và khoản thu đã xác nhận | Đã giao đủ, không còn lượng phải giao của đơn | Đã chấp nhận trả 1 bộ và hoàn đủ; khách giữ ròng 1 bộ |

**Kiểm tra số lượng:**

- Trước xuất: vật lý 3, giữ 2, khả dụng = 3 − 2 = 1.
- Sau xuất: vật lý = 3 − 2 = 1; quyền giữ đã được tiêu thụ, không trừ thêm 2 lần nữa.
- Sau nhập trả đạt: vật lý = 3 − 2 + 1 = 2; bán ròng = 2 − 1 = 1.

**Kiểm tra tiền và chứng từ:**

- Thu ròng = 900.000 − 450.000 = 450.000.
- Giá trị bán ròng = 2 × 450.000 − 1 × 450.000 = 450.000.
- Tại 11:02: phải thu = 900.000 − 900.000 = 0.
- Khi chấp nhận giảm 450.000 trên một đơn đã trả đủ, phát sinh nghĩa vụ hoàn 450.000, không phải tự nhiên có “phải thu âm đã xử lý xong”.
- Khi HT42 được xác nhận hoàn đủ và được đối soát, nghĩa vụ hoàn còn 0. Kết quả cuối có giá trị bán ròng và tiền ròng cùng bằng 450.000.

Sự bằng nhau cuối cùng là một kiểm tra cần thiết, chưa đủ chứng minh toàn bộ quy trình đúng: vẫn phải kiểm tra hàng thực nhận, phê duyệt khác người đề nghị và khóa chống ghi nhận trùng.

### 6.4. Nhật ký quyết định mẫu

| Điểm quyết định | Bằng chứng cần dùng | Kết luận đúng | Chủ thể chịu trách nhiệm |
|---|---|---|---|
| Nhận E7 lần nữa | Nguồn cổng, mã E7, GD42 và kết quả đã áp dụng | Lưu lần nhận trùng; không tăng tiền, không thêm PT42 | Luồng tiếp nhận của bán hàng; kế toán kiểm tra tác động tiền |
| Chấp nhận hàng trả | TR42, L1, NK42 và kiểm đạt 1 bộ | Tăng tồn đạt 1 bộ; làm căn cứ hoàn một phần | Kho xác nhận thực nhận; bán hàng xử lý yêu cầu |
| Chọn cấp duyệt hoàn | Tiền 450.000 hợp lệ, chứng từ đầy đủ, người đề nghị và ủy quyền | Chuyển trưởng bộ phận đủ quyền; không tự duyệt | Người/luồng phân cấp và người duyệt |
| Kết luận đã hoàn | HT42 có kết quả thành công, tiền 450.000, tham chiếu GD42/TR42 | Ghi hoàn thành một lần và đối soát với DC42 | Cổng xác nhận; bán hàng cập nhật; kế toán đối soát |
| CRM và cổng chưa khớp | Trạng thái HT42 tại cổng, lần đồng bộ CRM | Theo nguồn cổng cho kết quả tiền; không tạo hoàn thứ hai | Hỗ trợ tra cứu, kế toán giữ dòng chờ đối soát |

Trong thực tế, nhật ký phải có người thực hiện, dấu thời gian và tham chiếu bằng chứng cụ thể. Dữ kiện bài chưa có các giờ duyệt nên chỉ nộp cấu trúc đo, không tự tính thời gian chờ hoặc tuyên bố tỷ lệ sai cấp bằng 0.

## 7. Tự đối chiếu: nhánh tiền đến muộn

Nhánh này bắt đầu lại từ 09:01. Không có PX42, NK42, DC42 hoặc khoản hoàn 450.000 của luồng chính. Tại 09:18, hàng đã hết và không còn quyền giữ của DH42.

### 7.1. Chuỗi xử lý có trách nhiệm

| Bước | Hành động | Chủ thể và bằng chứng |
|---|---|---|
| 1 | Xác nhận quyền giữ đã giải phóng lúc 09:15 và không còn hàng để giao | Kho xác nhận GH42 hết hiệu lực, tồn khả dụng sau việc bán hết lúc 09:16 |
| 2 | Kiểm tra kết quả thu 900.000, không đánh dấu đơn là “chưa thu” chỉ vì đến muộn | Kế toán/đối soát tra GD42 tại cổng và bằng chứng thu; người bán không tự sửa giao dịch |
| 3 | Chặn xuất cho DH42; ghi nhận không thể thực hiện giao hàng theo chính sách | Bán hàng làm chủ phương án xử lý đơn, dựa trên xác nhận kho |
| 4 | Lập đề nghị hoàn đủ 900.000 với mã yêu cầu riêng, tham chiếu GD42 | Bán hàng đề nghị; kiểm tiền nguyên dương và đủ chứng từ trước khi phân cấp |
| 5 | Duyệt theo quyền, khác người đề nghị; gửi lệnh hoàn một lần cho cùng ý định nghiệp vụ | Trưởng bộ phận đủ quyền duyệt khoản dưới 20 triệu; lưu bằng chứng duyệt và mã giao dịch hoàn do cổng cấp |
| 6 | Thông báo khách nguyên nhân, phương án hoàn đủ và trạng thái đang xử lý | Bán hàng hoặc hỗ trợ khách được phân công; lưu nội dung và thời điểm thông báo trong CRM |
| 7 | Theo dõi tới khi cổng xác nhận hoàn đủ, kế toán đối soát và xử lý chứng từ phù hợp | Cổng là nguồn kết quả hoàn; ERP không được lấy “đã gửi lệnh” làm bằng chứng đã hoàn |

Tên mã hoàn của nhánh này chưa được đề cho, vì vậy phải ghi “mã yêu cầu hoàn mới / mã cổng cấp”, không gán HT42 của luồng chính. Nếu tạo ký hiệu minh họa, phải nói rõ đó là ký hiệu thiết kế, chưa phải giao dịch đã phát sinh.

### 7.2. Thông báo đúng mức chắc chắn

Thông báo nghiệp vụ có thể được đặc tả theo hai trạng thái:

- **Sau xác minh thu, trước xác nhận hoàn:** “Khoản thanh toán 900.000 đồng đã được xác nhận sau khi thời hạn giữ hàng kết thúc. Cửa hàng không còn hàng để giao và đang xử lý hoàn đủ theo yêu cầu tham chiếu […].”
- **Sau xác nhận hoàn:** “Cổng thanh toán đã xác nhận hoàn đủ 900.000 đồng cho yêu cầu […].”

Đây là mẫu nội dung cho bài học, không phải yêu cầu gửi thông báo thực tế. Không tự hứa thời điểm tiền về tài khoản khi đề chưa cung cấp căn cứ.

### 7.3. Khi nào mới kết luận xong?

Tại 09:18, có bằng chứng thu 900.000 nhưng chưa có bằng chứng hoàn. Khi ấy:

- Không được xuất hàng, không được bán âm.
- Tiền thu ròng đã xác nhận vẫn là 900.000.
- Có nghĩa vụ xử lý hoàn đủ cho khách, chưa được ghi “đã hoàn”.
- Cần theo dõi yêu cầu hoàn đến kết quả cuối; hết thời gian chờ không tự có nghĩa là thất bại hoặc cho phép gửi một lệnh mới không kiểm tra.

Chỉ sau khi cổng xác nhận hoàn đủ 900.000, số tiền ròng mới bằng 900.000 − 900.000 = 0. Kế toán đối soát bằng chứng thu, hoàn và chứng từ liên quan để đóng mục chờ. Lịch sử vẫn có một khoản thu và một khoản hoàn; không xóa dấu vết để tạo cảm giác đơn chưa từng thu tiền.

## 8. Tiêu chí nghiệm thu và lỗi cần tránh

### 8.1. Một số tiêu chí kiểm thử nghiệp vụ

| Tình huống | Kết quả phải quan sát được |
|---|---|
| E7 đến hai lần cho GD42 | Lưu được hai lần tiếp nhận; chỉ một tác động thu 900.000 và không thêm phiếu thu vì gửi lại |
| Người bán tự ghi “GD42 thu thành công” | Hành động bị từ chối; thay đổi tiền phải dựa trên nguồn cổng có thẩm quyền |
| Người đề nghị TR42 tự duyệt | Bị từ chối, kể cả có vai trò duyệt nói chung |
| Tiền hoàn không phải số nguyên dương | Bị chặn trước bước kiểm đủ hồ sơ và chọn cấp duyệt |
| Tiền hợp lệ nhưng thiếu bằng chứng bắt buộc | Trả bổ sung, chưa chọn cấp duyệt |
| Kho nhập NK42 một bộ đạt | Tồn tăng đúng 1; không tự tạo HT42 hoặc sửa giá hoàn |
| CRM báo hoàn nhưng HT42 còn chờ | Trạng thái tiền vẫn chờ; có tra cứu nguồn và dòng đối soát; không tạo hoàn lần hai |
| Thu 900.000 đến lúc 09:18 trong nhánh độc lập | Không xuất hàng; có xử lý hoàn đủ, người chịu trách nhiệm và thông báo khách |
| Chưa có xác nhận hoàn cuối | Không đóng nghĩa vụ hoàn và không báo tiền ròng bằng 0 |
| Đối soát hoàn một phần ở 15:30 | Nối được TR42–L1–NK42–DC42–HT42; bán ròng và thu ròng đều 450.000 |

### 8.2. Lỗi BA thường gặp

- **Giao toàn bộ trách nhiệm cho ERP:** bỏ qua sự thật rằng ERP cần bằng chứng từ kho và cổng trước khi ghi nhận, đối trừ.
- **Dùng CRM làm nguồn kết quả tiền:** khiến nhân viên thông báo dựa trên bản sao cũ.
- **Coi gửi lệnh là đã thành công:** xóa mất trạng thái chờ và trách nhiệm theo dõi.
- **Giữ một trạng thái đơn duy nhất:** không biểu diễn được đã thu nhưng không giao được.
- **Nối bảng chỉ bằng mã đơn:** nhân số tiền khi có nhiều dòng, nhiều phiếu hoặc nhiều sự kiện.
- **Chỉ chống trùng bằng mã sự kiện:** bỏ sót trường hợp cùng một kết quả giao dịch được phản ánh qua các sự kiện khác mã.
- **Dùng hoàn tiền để sửa lịch sử thu:** mất dấu vết kiểm toán và khó giải thích cho khách.
- **Đo tốc độ mà bỏ qua điều kiện hợp lệ:** phân cấp nhanh cho hồ sơ thiếu vẫn là sai quy trình.

Một bản đồ hệ thống tốt không chỉ cho thấy các hộp và mũi tên. Nó cho phép người học trả lời được: **ai biết sự thật này, ai được quyết định, bằng chứng ở đâu, và ai phải tiếp tục xử lý khi chưa thể kết luận xong**.

