# Đơn vị tính khi đối chiếu số kiện, số món, khối lượng và thể tích

> Nhận đủ khối lượng không chứng minh đã nhận đủ kiện, còn nhận đủ kiện chưa chứng minh đủ hàng bên trong. Muốn đối chiếu đúng, phải đặt mỗi con số cạnh đơn vị tính, đối tượng, phạm vi kiểm và bằng chứng; không dùng một đại lượng thuận tiện để thay thế đại lượng đang cần nghiệm thu.

## Mục tiêu học tập

- Phân biệt số kiện, lượng hàng theo dòng, số đo vật lý và giá trị suy ra để chọn đúng chỉ tiêu đối chiếu.
- Chuẩn hóa g–kg, mm–cm–m và thể tích mà vẫn bảo toàn dữ liệu nguồn, cấp bao gói và thời điểm đo.
- Tính khối lượng tịnh, bì, cả bì và giá trị tính cước theo đúng phạm vi cùng thứ tự quy tắc đã chốt.
- Lập phiếu đối chiếu thể hiện phần đã kiểm, phần chỉ theo khai báo và sai lệch chưa đủ bằng chứng kết luận.
- Thiết kế tiêu chí nghiệm thu cho quét trùng, số đo đến muộn, tái đóng gói, giao một phần và COD mà không nhân đôi hàng hoặc tiền.

Trong logistics, câu “đã nhận đủ 20” chưa có ý nghĩa vận hành nếu chưa biết đó là 20 kiện, 20 món, 20 kg hay 20 bản quét. Sai đơn vị có thể khiến kho đóng một bàn giao còn thiếu kiện, nhân viên giao thu sai COD hoặc người đối soát kết luận nhầm rằng thiếu tiền là thiếu hàng.

Bài học tập trung vào việc xác định **đang đếm hoặc đo cái gì**, chuẩn hóa để so sánh, và giữ đúng giới hạn của bằng chứng. Không thiết kế lại kiến thức BA nền tảng và không mặc định một chính sách tính cước, dung sai hoặc mở kiểm áp dụng cho mọi đơn vị vận chuyển. Mã, số tiền, kích thước và quy tắc dịch vụ trong các tình huống là dữ liệu giả định phục vụ học tập.

## 1. Bốn đại lượng không thể thay thế cho nhau

| Đại lượng | Đối tượng trực tiếp | Câu hỏi nghiệp vụ | Ví dụ | Không tự chứng minh được |
|---|---|---|---|---|
| Số kiện | Đơn vị vật lý được quản lý hoặc bàn giao ở cấp kiện | Đã nhận những kiện nào, còn thiếu mã nào? | 3 kiện mang 3 mã khác nhau | Số món thực có trong từng kiện |
| Số món | Sản phẩm hoặc đơn vị nội dung theo dòng hàng | Có bao nhiêu đơn vị hàng của đúng mã và đơn vị tính? | 12 chai sản phẩm A | Có bao nhiêu kiện, đã bàn giao cho ai |
| Khối lượng | Đối tượng được cân với phạm vi bao bì đã xác định | Cân toàn kiện, riêng hàng hay cả pallet? | 6,4 kg cả kiện | Danh tính và số lượng món bên trong |
| Thể tích | Khoảng không hoặc lượng vật chất theo cách đo đã xác định | Đo bao ngoài kiện hay dung tích sản phẩm? | 0,03 m³ bao ngoài | Khối lượng thực tế hoặc số món |

“Món” trong hội thoại cần được thay bằng nhãn nghiệp vụ cụ thể: chiếc, chai, bộ, gói hoặc đơn vị cơ sở của mã hàng. Một bộ có thể gồm nhiều chi tiết nhưng vẫn được đặt mua và nghiệm thu theo bộ. Không đổi 1 bộ thành nhiều chiếc chỉ vì trong hộp có nhiều vật thể.

Đồng thời phải phân biệt bốn hồ sơ:

- **Đơn hàng** chứa yêu cầu thương mại theo dòng và đơn vị bán; một đơn có thể được chia nhiều kiện.
- **Kiện hàng** là đơn vị vật lý được theo dõi; một kiện có thể chứa nhiều mã hàng hoặc nhiều đơn vị của một mã.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển; số vận đơn không phải số kiện hoặc số món.
- **Lần giao** là một lượt thực hiện có phạm vi; một kiện giao lại hai lần vẫn không trở thành hai kiện.

Một chỉ tiêu phải giữ tên đầy đủ, chẳng hạn **số kiện nhận hợp lệ tại kho đích**, thay vì chỉ ghi `quantity=3` rồi để từng bộ phận tự hiểu.

## 2. Đặt số lượng trong đúng cấp bao gói và đúng phạm vi

### 2.1. Số kiện là số đơn vị vật lý riêng biệt, không phải số lần đọc mã

Giả sử bảng kê dự kiến có `K-01`, `K-02`, `K-03`. Nhật ký máy đọc có `K-01`, `K-01`, `K-03`. Có ba bản đọc nhưng chỉ hai mã kiện khác nhau; `K-02` chưa có bằng chứng nhận. Nếu một bản đọc thuộc kiện ngoài bảng kê, phải phân loại nhận thừa hoặc nhận sai phạm vi thay vì dùng nó bù kiện thiếu.

Đối chiếu theo tập hợp cần giữ cả ba kết quả:

```text
Thiếu = Tập kiện dự kiến − Tập kiện thực nhận hợp lệ
Thừa = Tập kiện thực nhận hợp lệ − Tập kiện dự kiến
Đã khớp = Giao của hai tập trên
```

“Tập thực nhận hợp lệ” không phải mọi mã máy vừa đọc. Cần đủ điều kiện về địa điểm, loại thao tác, bên nhận, phạm vi bảng kê và kết quả chấp nhận theo quy trình. Bản quét để tra cứu hoặc đọc khi kiện đang đi qua không mặc nhiên là xác nhận nhận giữ.

### 2.2. Kiện, thùng, bao và pallet có thể là các cấp khác nhau

Một pallet `P-01` chứa ba kiện không tạo ra bốn kiện phải giao cho khách. Nếu nhận pallet theo niêm phong, bằng chứng có thể mới chứng minh **nhận một đơn vị gom**, chưa chứng minh đã mở đếm ba kiện con. Phải lưu mức xác nhận đã thực hiện và quan hệ thành phần có hiệu lực tại bàn giao.

Các chỉ tiêu sau đều có thể hợp lệ nhưng không được trộn vào một tổng:

| Chỉ tiêu | Giá trị minh họa | Điều kiện diễn giải |
|---|---:|---|
| Đơn vị gom đã nhận | 1 pallet | Đã nhận và kiểm đúng định danh pallet |
| Kiện con theo danh sách thành phần | 3 kiện | Đây là thành phần khai báo, cần biết phiên bản |
| Kiện con đã kiểm nhận riêng | 2 kiện | Có bằng chứng nhận từng kiện thuộc phạm vi |
| Món đã mở kiểm | 7 chiếc B | Chỉ áp dụng cho đúng kiện và dòng đã kiểm |

Nhãn “thùng” cũng cần làm rõ. Một thùng vận chuyển có thể là một kiện; một thùng thương mại bên trong kiện lại có thể là đơn vị bán. Giao diện phải cho người dùng biết đang nhập **loại bao gói**, **đơn vị đếm** hay **cấp kiểm nhận**.

### 2.3. Quy đổi số món phụ thuộc mã hàng và cấu hình đóng gói

Nếu SKU A có quy cách 1 thùng = 12 chai, thì 2 thùng A tương ứng 24 chai A theo quy cách đó. Không dùng hệ số 12 cho SKU B, cho thùng lẻ đã mở, hoặc cho quy cách A được thay đổi sau ngày giao dịch.

Một phép quy đổi dùng trong đối chiếu phải có đủ:

1. Mã hàng và biến thể liên quan.
2. Đơn vị nguồn và đơn vị đích.
3. Hệ số, chiều chuyển đổi và quy tắc cho phần lẻ.
4. Phiên bản hoặc khoảng hiệu lực được áp dụng.
5. Bằng chứng về bao gói nguyên vẹn nếu phép suy ra dựa vào quy cách đóng kín.

Không đổi “2 thùng đã nhận” thành “24 chai đã mở kiểm”. Có thể báo **24 chai theo quy cách của hai thùng**, còn kết quả kiểm thực tế phải được giữ riêng.

## 3. Khối lượng: phân biệt hàng, bao bì và toàn đơn vị được cân

Khối lượng cần ghi kèm **đối tượng nằm trên cân** và **thành phần bao gồm**. Ba con số thường bị nhập chung là:

- **Khối lượng tịnh của hàng:** không gồm phần bao bì được loại trừ theo định nghĩa đang áp dụng.
- **Khối lượng bao bì/vật chứa:** phần được gọi là bì trong phép tính cụ thể.
- **Khối lượng cả bì:** toàn bộ đối tượng được cân theo phạm vi đã chốt.

Trong một phép tính có cùng phạm vi:

```text
Khối lượng cả bì = Khối lượng tịnh + Khối lượng bì
```

Công thức không có nghĩa được lấy bất kỳ hai trường có tên gần giống rồi cộng. Khối lượng bì của thùng không gồm pallet nếu mẫu dữ liệu quy định như vậy. Cân cả pallet rồi so trực tiếp với tổng tịnh sản phẩm sẽ sinh “thừa khối lượng” giả.

Ví dụ ba kiện có tổng cả bì 19,3 kg, đặt trên pallet và vật liệu quấn có bì tổng cộng 8 kg. Tổng cân đối chiếu của cả đơn vị gom là **27,3 kg** theo giả định không có thành phần bao gói khác. Nếu cơ sở chỉ lưu 27,3 kg vào trường “khối lượng kiện” của cả ba dòng, hệ thống sẽ nhân ba khối lượng khi tổng hợp.

### Dung sai là quy tắc sàng lọc, không phải cách tạo bằng chứng đủ hàng

Giả sử một quy trình học tập cho phép chênh lệch cân không quá 0,2 kg khi sàng lọc pallet có cùng phạm vi bao bì. Pallet dự kiến 27,3 kg, đo 27,2 kg có chênh lệch −0,1 kg và vượt qua bước sàng lọc này. Kết quả đó **không được đóng các bước kiểm mã kiện hoặc kiểm nội dung chưa làm**.

Quy tắc dung sai cần nêu rõ:

- Dùng chênh lệch tuyệt đối theo kg, tỷ lệ phần trăm, hay kết hợp; nếu kết hợp thì dùng điều kiện nào.
- So với giá trị khai báo, lần đo gốc hay lần cân đã được chấp nhận.
- Loại cân, độ phân giải, yêu cầu hiệu chuẩn/kiểm định theo quy trình áp dụng.
- Đã trừ bì chưa, có cùng kiện và cùng trạng thái đóng gói không.
- Ngoài ngưỡng thì cân lại, mở kiểm theo thẩm quyền hay giữ chờ xác minh; ai xử lý.

Một chênh lệch đúng bằng khối lượng một món chỉ là dấu hiệu cần kiểm. Bao bì, hàng ẩm, dữ liệu khai báo sai hoặc cách đặt hàng lên cân cũng có thể làm số đo thay đổi. Không tự kết luận thiếu đúng một món khi chưa có bằng chứng phù hợp.

## 4. Thể tích bao ngoài, dung tích sản phẩm và khối lượng quy đổi

### 4.1. Chuẩn hóa đơn vị trước khi nhân ba kích thước

Đối với kiện hộp chữ nhật được đo theo bao ngoài:

```text
Thể tích bao ngoài = Dài × Rộng × Cao
1 m = 100 cm
1 m³ = 1.000.000 cm³
1 lít = 0,001 m³
```

Kiện có kích thước `40 × 30 × 25 cm` chiếm thể tích bao ngoài `30.000 cm³ = 0,03 m³`. Không chia cho 1.000 để ra m³ vì đang đổi đơn vị thể tích, không phải chỉ một chiều dài. Nếu một kích thước dùng mm, phải đổi cả ba về cùng đơn vị trước khi tính.

Dung tích 12 chai, mỗi chai 500 ml, là 6 lít sản phẩm. Đây không phải thể tích chiếm chỗ của kiện vận chuyển chứa các chai. Khoảng rỗng, vật liệu chống sốc và bao bì khiến hai đại lượng khác nhau. Không dùng số lít trên nhãn chai để đặt chỗ vận tải thay thể tích bao ngoài.

### 4.2. Tổng thể tích kiện và thể tích bao ngoài pallet trả lời hai câu hỏi khác nhau

Hai kiện A mỗi kiện 0,03 m³ và một kiện B 0,06 m³ có tổng thể tích bao ngoài **0,12 m³**. Nếu chúng được xếp trên pallet với bao ngoài toàn tải `1,2 × 0,8 × 0,6 m`, thể tích bao ngoài tải pallet là **0,576 m³**.

Không cộng thành 0,696 m³ cho cùng một tải hàng. Đại lượng thứ nhất cộng bao ngoài từng kiện; đại lượng thứ hai đo toàn khối đã xếp với pallet, khoảng trống và cấu hình tải. Chọn đại lượng theo mục đích: phân tích bao gói, đặt chỗ, xếp xe hoặc tính cước của đúng dịch vụ. Với hàng không phải hình hộp, phải chốt phương pháp đo bao ngoài; không tự đổi sang thể tích vật liệu thực.

### 4.3. Khối lượng quy đổi không phải số cân thực tế

Một dịch vụ có thể quy đổi kích thước sang một giá trị mang đơn vị kg để so sánh khi tính cước. Nếu hợp đồng minh họa quy định:

```text
Khối lượng quy đổi (kg) = Dài (cm) × Rộng (cm) × Cao (cm) / 5.000
Khối lượng tính cước từng kiện = Làm tròn lên bậc 0,5 kg của giá trị lớn hơn
                               giữa cả bì thực tế và khối lượng quy đổi
```

thì kiện A có 6 kg quy đổi nhưng cân cả bì 6,4 kg; giá trị tính cước theo chính sách này là 6,5 kg. Kiện B có 12 kg quy đổi, cân 6,5 kg; giá trị tính cước là 12 kg. **Không sửa trường cân thực tế của B thành 12 kg.**

Hệ số 5.000, bậc 0,5 kg, thứ tự làm tròn và tính theo từng kiện là **cấu hình của ví dụ**, không phải quy tắc ngành phổ quát. Hướng dẫn DHL Express là một nguồn để quan sát cách một nhà cung cấp công bố công thức của dịch vụ riêng; khi áp dụng thật phải lấy đúng điều kiện tuyến, thời điểm và hợp đồng. Khác phương thức vận tải hoặc dịch vụ có thể khác cơ sở tính.

Một yêu cầu BA cần giữ riêng số đo gốc, đơn vị, công thức, phiên bản chính sách và kết quả tính. Có như vậy mới giải thích được việc điều chỉnh kích thước làm thay đổi cước mà không làm thay đổi số hàng khách đã nhận.

## 5. Một dòng số liệu đối chiếu phải mang ngữ cảnh gì?

| Nhóm dữ liệu | Trường nghiệp vụ cần làm rõ | Lý do |
|---|---|---|
| Định danh | Đơn, vận đơn, kiện hoặc vật chứa; dòng hàng nếu kiểm nội dung | Không gộp số của đơn khác hoặc cấp khác |
| Phạm vi | Danh sách kiện, mã hàng/lô/sê ri nếu có, cấp bao gói | Biết con số phủ phần hàng nào |
| Vai trò đại lượng | Khai báo, dự kiến, đo thực tế, kiểm đếm, quy đổi, tính cước | Không lấy giá trị suy ra thay thực đo |
| Giá trị và đơn vị | Số thập phân có cấu trúc, mã đơn vị được thống nhất | Không lẫn g và kg; không mất phần lẻ |
| Cách quy đổi | Hệ số, đơn vị đích, phiên bản, hiệu lực | Tái lập phép tính của giao dịch cũ |
| Trạng thái bao gói | Nguyên niêm phong, đã mở, tái đóng gói, bì đã trừ | So sánh cùng cơ sở |
| Thời điểm và nguồn | Xảy ra khi nào, hệ thống nhận khi nào, ai ghi/đo | Giải thích dữ liệu đến muộn và số đo thay thế |
| Bằng chứng | Bảng kê, phiếu cân, ảnh đo, biên bản mở kiểm, POD | Nghiệm thu đúng mức đã thực hiện |
| Xử lý sai lệch | Loại sai lệch, bên đang giữ, người xử lý và quyết định | Không đóng luồng khi còn phần việc chưa được xác nhận |

Trong giao tiếp dữ liệu, mã đơn vị cần được ánh xạ thống nhất giữa các bên. UNECE Recommendation 20 cung cấp bộ mã biểu diễn đơn vị đo dùng trong thương mại; đây là nguồn tham khảo cho từ điển đơn vị, không phải cấu hình mặc định cho hệ thống cụ thể. Phải kiểm tra mã được chọn trong danh mục áp dụng thay vì tự đặt viết tắt rồi nghĩ đối tác hiểu giống mình.

Giá trị `1.250` trên chứng từ có thể là một nghìn hai trăm năm mươi hoặc một phẩy hai năm mươi tùy quy ước. Khi nhập liệu, tách giá trị số và đơn vị; hiển thị theo ngôn ngữ nhưng trao đổi theo định dạng đã chốt. Số lượng món yêu cầu nguyên không được tự làm tròn từ 11,6 thành 12 để khớp quy cách. Với hàng đo theo kg hoặc lít, phần thập phân lại có thể hoàn toàn hợp lệ.

## 6. Luồng đối chiếu: kiểm được gì thì kết luận đến đó

```mermaid
flowchart TD
    A["Nhận bảng kê và dữ liệu khai báo"] --> B["Xác định đối tượng, cấp bao gói và đơn vị"]
    B --> C["Kiểm mã kiện thực nhận riêng biệt"]
    C --> D["Phân loại thiếu, thừa, trùng hoặc sai phạm vi"]
    C --> E["Cân đo với cùng cơ sở bao bì"]
    E --> F["Chuẩn hóa đơn vị và tính chênh lệch"]
    F --> G{"Cần kiểm sâu theo quy trình?"}
    G -->|Có| H["Mở kiểm theo thẩm quyền và đếm đúng dòng hàng"]
    G -->|Không| I["Giữ rõ mức kiểm chưa mở nội dung"]
    H --> J["Ghi kết quả từng đại lượng cùng bằng chứng"]
    I --> J
    D --> J
    J --> K["Nghiệm thu phần đã xác nhận, giữ phần ngoại lệ"]
    K --> L["Giao nhận và đối soát COD theo phạm vi riêng"]
```

**Số kiện** được đối chiếu theo định danh và chấp nhận nhận giữ. **Số món** được đối chiếu theo dòng nội dung cùng đơn vị cơ sở, có chỉ rõ là khai báo hay kiểm thực tế. **Khối lượng và thể tích** được đối chiếu khi số đo có cùng đối tượng, cách đo và phạm vi. Không cần biến mọi lần nhận thành mở kiểm, nhưng phải thể hiện trung thực bước nào đã làm.

Nếu cần chấp nhận có bảo lưu, hồ sơ phải nêu cụ thể phần được chấp nhận và phần đang tranh chấp. “Nhận một pallet còn nguyên niêm phong, chưa đếm kiện con” khác “nhận đủ ba kiện và kiểm đủ 32 món”. Không đổi thành câu thứ hai chỉ vì bảng kê đã ký ở cấp pallet.

## 7. Ví dụ hoàn chỉnh: pallet đạt sàng lọc cân nhưng chưa xác nhận đủ hàng

### 7.1. Đầu vào, số đo gốc và chính sách đã chốt

Đơn `DH-509` có vận đơn `VD-509`, gồm hai kiện hàng A và một kiện hàng B. Các dòng sau là số khai báo đã được chấp thuận tại kho xuất:

| Kiện | Nội dung theo khai báo | Khối lượng tịnh | Bì kiện | Cả bì kiện | Kích thước bao ngoài | Thể tích kiện | COD phân bổ |
|---|---|---:|---:|---:|---|---:|---:|
| `K-A1` | 12 chiếc A, mỗi chiếc 0,5 kg | 6 kg | 0,4 kg | 6,4 kg | 40 × 30 × 25 cm | 0,03 m³ | 240.000 đồng |
| `K-A2` | 12 chiếc A, mỗi chiếc 0,5 kg | 6 kg | 0,4 kg | 6,4 kg | 40 × 30 × 25 cm | 0,03 m³ | 240.000 đồng |
| `K-B1` | 8 chiếc B, mỗi chiếc 0,75 kg | 6 kg | 0,5 kg | 6,5 kg | 50 × 40 × 30 cm | 0,06 m³ | 320.000 đồng |
| **Tổng ba kiện** | **24 chiếc A và 8 chiếc B** | **18 kg** | **1,3 kg** | **19,3 kg** | Không cộng các chiều dài | **0,12 m³** | **800.000 đồng** |

Ba kiện được gom trên pallet `P-509`. Pallet và vật liệu quấn bên ngoài có bì 8 kg; bao ngoài tải đã xếp là `1,2 × 0,8 × 0,6 m`. Phiếu gốc của đơn vị gom ghi cả bì **27,3 kg**, thể tích bao ngoài **0,576 m³** và thành phần khai báo gồm ba mã kiện trên.

Các chính sách của tình huống:

- Bàn giao pallet ở đầu vào kiểm niêm phong và cân sàng lọc; chưa tự xác nhận từng kiện con.
- Sàng lọc cân pallet chấp nhận chênh lệch tuyệt đối không quá 0,2 kg so với phiếu gốc nếu cùng phạm vi bao bì. Đây không phải điều kiện xác nhận đủ món.
- Sau tháo gom, kho phải quét nhận từng kiện. Kiện có sai lệch cần mở kiểm theo phê duyệt; kết quả kiểm nội dung phải gắn đúng kiện.
- Giao một phần được phép theo kiện; COD được phân bổ trước như bảng. Không tự giảm COD của kiện thiếu món khi chưa có chỉ dẫn được chấp thuận.
- Chính sách tính cước minh họa theo từng kiện dùng hệ số 5.000 và làm tròn lên bậc 0,5 kg như mục 4; không dùng số cân toàn pallet để tính lại cước của ba kiện.

### 7.2. Phép tính trước khi xảy ra ngoại lệ

| Kiện | Cả bì thực tế khai báo | Kg quy đổi theo kích thước | Giá trị lớn hơn | Sau làm tròn bậc 0,5 kg |
|---|---:|---:|---:|---:|
| `K-A1` | 6,4 kg | 6 kg | 6,4 kg | 6,5 kg |
| `K-A2` | 6,4 kg | 6 kg | 6,4 kg | 6,5 kg |
| `K-B1` | 6,5 kg | 12 kg | 12 kg | 12 kg |
| **Tổng tính cước theo chính sách** | **19,3 kg cả bì** | **24 kg quy đổi** | Không lấy max của hai tổng | **25 kg tính cước** |

Nếu lấy `max(19,3; 24) = 24 kg` cho cả vận đơn, người tính đã đổi thứ tự quy tắc từ **so sánh và làm tròn từng kiện rồi cộng** sang **cộng trước rồi so sánh**. Sai lệch 1 kg ở đây là lỗi áp dụng chính sách, không phải thất thoát vật lý 1 kg hàng. Đây là phép tính của dữ liệu chấp thuận ban đầu; xử lý thiếu hàng xảy ra sau đó không tự xác định cách điều chỉnh hóa đơn.

### 7.3. Diễn biến tại kho đích và lần giao

| Mốc | Dữ kiện và bằng chứng | Kết luận được phép |
|---|---|---|
| Nhận gom | Kho ký nhận `P-509`, niêm phong được ghi không bất thường; cân cả tải 27,2 kg | Đã nhận một pallet; chênh cân −0,1 kg đạt bước sàng lọc theo quy tắc mẫu |
| Tháo gom | Máy đọc gửi `K-A1`, `K-A1`, `K-B1`; cả hai mã riêng được xác nhận thực nhận | Nhận hai kiện riêng biệt; không tính bản quét lặp thành kiện thứ ba; `K-A2` thiếu xác nhận |
| Mở kiểm B | Biên bản được phê duyệt ghi thực đếm 7 chiếc B, khai báo 8; cân lại cả kiện 5,75 kg với cùng bì quy ước 0,5 kg | B thiếu một chiếc theo kiểm đếm; chênh cân −0,75 kg là bằng chứng hỗ trợ, không thay biên bản |
| Trạng thái A1 | `K-A1` không mở kiểm, niêm phong được ghi nhận | Có một kiện A1 đã nhận; 12 chiếc A là nội dung theo khai báo, chưa gọi là thực đếm |
| Truy tìm A2 | Khu chờ xử lý chưa xác nhận vị trí `K-A2` | Mở sai lệch cấp kiện với bên xử lý; chưa kết luận nơi mất hoặc số món thực thiếu |
| Giao A1 | Lần `LG-A1-01` có POD cho đúng `K-A1`; người nhận thanh toán 240.000 đồng | Giao một kiện; COD thực thu 240.000 đồng; không đóng toàn vận đơn |
| Nộp tiền | Bảng kê tiền được xác nhận thực nộp 235.000 đồng cho khoản thu trên | Có chênh lệch tiền 5.000 đồng cần xử lý; không đổi số món hoặc số kiện để cân sổ |

Tại thời điểm chốt của bảng trên, `K-B1` vẫn được giữ chờ chỉ dẫn xử lý thiếu món, chưa giao cho khách; `K-A2` chưa có xác nhận thực nhận. Số cân 27,2 kg đã đo ở **mốc nhận toàn pallet trước tháo gom**, còn 5,75 kg đo **riêng B sau tháo gom**. Không dùng hai mốc khác nhau để tự suy rằng các biên bản chắc chắn mâu thuẫn hoặc để giải thích hộ phần vật chất chưa xác minh; cần hồ sơ kiểm tra nếu muốn xác định nguyên nhân.

### 7.4. Sản phẩm đầu ra: phiếu đối chiếu nhiều đại lượng

| Phạm vi | Chỉ tiêu | Dự kiến/khai báo | Thực hiện đã có bằng chứng | Sai lệch hoặc giới hạn |
|---|---|---|---|---|
| Nhận gom | Số pallet | 1 | 1 nhận hợp lệ | Đủ cấp gom, không đồng nghĩa đủ cấp kiện |
| Nhận gom | Khối lượng cả tải | 27,3 kg | 27,2 kg | −0,1 kg; qua sàng lọc, chưa đóng kiểm con |
| Tháo gom | Số kiện con | 3 mã | 2 mã nhận hợp lệ | Thiếu xác nhận `K-A2`; có bản đọc trùng A1 |
| Nội dung A1 | Số chiếc A | 12 | Chưa mở kiểm | Không ghi thực đếm 12 |
| Nội dung B1 | Số chiếc B | 8 | 7 đã đếm | Thiếu 1 chiếc B trong phạm vi kiểm |
| Nhận hai kiện A1/B1 | Tổng món theo khai báo | 20 món theo hai dòng khác SKU | Chỉ 7 chiếc B được mở kiểm | Chưa xác định tổng món thực tế của cả hai kiện |
| Giao khách | Số kiện giao thành công | Theo tiến độ từng kiện | 1, là `K-A1` | Hai kiện còn phần việc mở |
| Khoản thu A1 | COD thực thu/nộp | Phải nộp 240.000 đồng sau thực thu | Nộp 235.000 đồng | Thiếu nộp 5.000 đồng |
| Vận đơn | COD toàn phạm vi | 800.000 đồng theo phân bổ ban đầu | Thực thu 240.000 đồng | 560.000 đồng còn chưa thu, không gọi là tiền đã thu bị mất |

Không cộng “thiếu một kiện A2” với “thiếu một món B” thành “thiếu hai hàng”. Một sai lệch nằm ở cấp nhận kiện; sai lệch kia đã được xác nhận trong nội dung một kiện có thật. Nếu cần báo cáo tổn thất quy đổi tiền, phải có quy tắc định giá, bằng chứng và thẩm quyền riêng, không suy từ cột COD.

### 7.5. Vì sao thiết kế phải giữ các cột độc lập?

1. **Kiểm soát theo cấp bằng chứng:** chữ ký nhận pallet, bản nhận kiện và biên bản đếm món không xác nhận cùng một việc. Tách cột giúp không đóng sớm phần kiểm chưa thực hiện.
2. **Tái lập phép tính:** giữ kích thước cm, cả bì kg và chính sách tính cước để giải thích giá trị 25 kg; không lưu đè số cân thật bằng giá trị tính tiền.
3. **Theo dõi phần việc mở:** thiếu kiện giao người truy tìm, thiếu món giao người xử lý nội dung, thiếu nộp tiền giao bên đối soát. Mỗi phần có căn cứ và người xử lý khác nhau.
4. **Giữ đúng số tiền:** 560.000 đồng chưa thu khác 5.000 đồng đã thu nhưng thiếu nộp; không dùng một nhãn “thiếu COD” cho cả hai.

Nhánh biên: nếu `K-A2` được xác nhận ở kho sau thời điểm chốt, tạo sự kiện và bằng chứng bổ sung, cập nhật phần việc mở từ lúc có hiệu lực phù hợp. Không sửa phiếu lịch sử thành đã nhận đủ ngay ở mốc tháo gom, không biến việc tìm thấy kiện thành một lần giao thành công, và chưa tự kết luận nội dung bên trong A2 đã được kiểm.

## 8. Quy tắc xử lý quét trùng, dữ liệu muộn và thay đổi bao gói

| Trường hợp | Quy tắc nghiệp vụ cần có | Kết quả nghiệm thu |
|---|---|---|
| Cùng sự kiện quét gửi lại sau mất mạng | Nhận diện sự kiện gốc và tác động đã áp dụng | Không tăng số kiện, số lần giao hoặc số khoản thu |
| Quét khác sự kiện nhưng cùng một mã kiện | Xác định thao tác và giai đoạn; đếm distinct trong đúng tập nhận | Hai lần đọc không thành hai đơn vị vật lý |
| Phiếu cân cũ đến sau lần cân lại đã được chấp nhận | Giữ thời điểm đo, thời điểm nhận và liên kết thay thế | Không lấy giá trị nhận sau cùng làm số đo hiện hành một cách mù quáng |
| Thiếu đơn vị hoặc hệ số quy đổi | Giữ nguyên dữ liệu gốc, chờ xác minh | Không tự mặc định g hay kg, không dùng hệ số của SKU khác |
| Tái đóng gói từ một kiện thành hai kiện mới | Lưu quan hệ nguồn–đích, nội dung và hiệu lực; cân đo lại theo bao bì mới | Bảo toàn lượng hàng, không yêu cầu bảo toàn tổng cả bì hoặc tổng thể tích bao ngoài |
| Gộp ba kiện lên pallet | Giữ cấp gom và cấp kiện riêng | Không cộng pallet thành kiện thứ tư; không cộng thể tích hai cấp |
| POD chỉ xác nhận số kiện ngoài | Lưu rõ phạm vi người nhận chấp nhận và điều kiện dịch vụ | Không tự ghi nội dung đã được mở đếm nếu không có căn cứ |

Sau tái đóng gói, tổng khối lượng tịnh của hàng có thể bảo toàn trong khi cả bì tăng do thêm hộp; thể tích bao ngoài cũng có thể tăng hoặc giảm. Quy tắc “trước tách bằng sau tách” phải chỉ rõ đang nói tới **lượng hàng theo dòng và đơn vị cơ sở**, không áp dụng vô điều kiện cho bì, thể tích hoặc cước.

Nếu bản tin đến muộn chứa một số đo khác nhưng không có liên kết sửa sai hợp lệ, giữ để đối chiếu hoặc mở xung đột. Không xóa giá trị trước đó và không gán lỗi cho người cân chỉ dựa vào thứ tự máy chủ nhận.

## 9. Bộ tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây là sản phẩm phân tích cho dịch vụ giả định; khi dùng trong dự án phải thay bằng chính sách và quyền kiểm đã thống nhất.

| Tình huống | Khi hệ thống tiếp nhận | Điều kiện phải đạt |
|---|---|---|
| Ba mã dự kiến, một mã lặp | `K-01`, `K-01`, `K-03` nhận hợp lệ | Báo 2/3 mã khớp, thiếu `K-02`, không tự xác nhận đủ |
| Đổi đơn vị khối lượng | Phiếu 6.400 g và phiếu 6,4 kg của cùng đối tượng/phạm vi | Chuẩn hóa bằng nhau nhưng giữ giá trị gốc và nguồn |
| Đổi đơn vị kích thước | 400 × 300 × 250 mm | Tính 0,03 m³ sau chuẩn hóa; không nhầm 0,03 lít |
| Nhận kín một thùng có quy cách | 1 thùng A, quy cách 12 chai, chưa mở | Hiển thị 12 chai theo quy cách, không ghi “đã đếm 12 chai” |
| Khối lượng quy đổi lớn hơn cân | Kiện B 6,5 kg cả bì và 12 kg quy đổi | Giữ cả hai giá trị; kết quả tính cước theo đúng chính sách |
| Nhận pallet chưa tháo gom | Xác nhận 1 pallet, thành phần khai báo 3 kiện | Ghi mức kiểm, không sinh ba xác nhận nhận kiện không có căn cứ |
| Giao một kiện trong vận đơn nhiều kiện | POD hợp lệ của đúng kiện và lần giao | Chỉ cập nhật phạm vi đó; COD theo phân bổ được duyệt |
| Đếm thiếu món trong kiện đã nhận | Biên bản ghi B1 có 7/8 chiếc | Giữ kiện đã nhận cùng ngoại lệ thiếu món; không chuyển thành “chưa nhận kiện” |
| Có khoản thu nhưng thiếu nộp | Thực thu 240.000, thực nộp 235.000 đồng | Tạo chênh lệch 5.000; không đảo POD hoặc giảm số thực thu |
| Sau đóng gói lại | Hai kiện đích có lượng hàng bảo toàn, thêm bao bì | Cho phép cả bì/thể tích đổi có giải thích, không nhân thêm nghĩa vụ COD |

Điều kiện “cùng đối tượng/phạm vi” là phần bắt buộc của mọi phép so sánh. Nếu thiếu điều kiện đó, hai con số trùng nhau vẫn chưa tạo ra kết quả đối chiếu hợp lệ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đếm số dòng nhật ký thành số kiện | Quét lặp làm đủ giả; kiện thiếu bị che khuất | Lập tập mã nhận hợp lệ theo bảng kê, tách bản đọc trùng và mã ngoài phạm vi |
| Ghi “số lượng” không có đơn vị | Kho hiểu thùng, giao nhận hiểu chiếc | Ghi vai trò đại lượng, đơn vị, cấp bao gói và đối tượng trong từ điển dữ liệu |
| Dùng quy cách một SKU cho SKU khác | Chai hoặc chiếc bị nhân sai | Quản lý hệ số theo mã/biến thể và hiệu lực; thiếu cấu hình thì giữ chờ xác minh |
| Cân pallet so với tịnh hàng | Phát sinh thừa khối lượng bằng bì | Chọn cùng phạm vi bao bì và giữ tịnh/bì/cả bì riêng |
| Đủ cân thì kết luận đủ món | Hàng thiếu, hàng thay hoặc dữ liệu sai không được kiểm tra | Dùng cân làm bước sàng lọc; nghiệm thu món theo bằng chứng nội dung được phép |
| Cộng thể tích pallet và kiện con | Nhân đôi một phần không gian của cùng tải | Chọn cấp đo theo mục đích; báo hai chỉ tiêu riêng nếu cần |
| Lưu kg quy đổi đè lên cân thực tế | Không giải trình được sai lệch cân và cước | Giữ số đo gốc và kết quả suy ra với phiên bản chính sách |
| Lấy COD chưa thu làm khoản thiếu nộp | Người đang giữ tiền bị gán thiếu tiền chưa từng thu | Đối chiếu nghĩa vụ, thực thu, thực nộp và chuyển chủ hàng theo từng mốc |

## Bài thực hành

### Bài 1 — Đối chiếu kiện và quy cách nội dung

Bảng kê `BK-61` dự kiến `K-11`, `K-12`, `K-13`, `K-14`. Kho chấp nhận nhận các mã `K-11`, `K-12`, `K-12`, `K-14`, `K-99`; `K-99` không thuộc bảng kê. Mỗi kiện dự kiến chứa 6 hộp SKU C theo quy cách còn hiệu lực. Kho chưa mở kiện; riêng `K-14` có biên bản mở kiểm và thực đếm 5 hộp.

Yêu cầu: lập kết quả khớp/thiếu/thừa/trùng; chỉ ra những số hộp nào là suy ra theo quy cách và những số nào thực đếm. Có được khẳng định tổng hộp thực có trên tất cả kiện đã nhận không?

### Bài 2 — Phân biệt giá trị đo và giá trị tính cước

Hai kiện thuộc dịch vụ giả định tính riêng từng kiện, kg quy đổi bằng thể tích cm³ chia 5.000, lấy lớn hơn giữa cả bì và quy đổi, sau đó làm tròn lên bậc 0,5 kg:

- `K-X`: 300 × 200 × 200 mm; cả bì 2.700 g.
- `K-Y`: 50 × 40 × 20 cm; cả bì 3,2 kg.

Yêu cầu: chuẩn hóa khối lượng thành kg, thể tích thành m³; tính kg quy đổi và giá trị tính cước từng kiện. Chỉ ra bốn con số không được nhập thay nhau vào trường “khối lượng thực tế”.

### Bài 3 — Bao gói đổi nhưng lượng hàng và tiền không tự tăng

Kiện `K-G` có 10 chiếc D, tịnh mỗi chiếc 0,4 kg, bì cũ 0,5 kg. Kho được phép tách thành `K-G1` có 6 chiếc và `K-G2` có 4 chiếc; mỗi kiện mới có bì 0,4 kg. COD của phần hàng là 500.000 đồng, được chủ hàng chấp thuận phân bổ G1 là 300.000, G2 là 200.000. Lần giao G1 có POD hợp lệ; khách trả đủ 300.000. Nhân viên nộp 295.000. G2 chưa giao, chưa thu; bản tin G1 được gửi lại một lần do mất mạng.

Yêu cầu: tính tịnh/cả bì trước và sau tách; nêu điều kiện bảo toàn; xác định số kiện đã giao, COD chưa thu và thiếu nộp. Viết hai tiêu chí nghiệm thu để không nhân đôi hàng hoặc tiền khi đồng bộ lại.

### Bài 4 — Chốt phiếu đối chiếu khi cân lại và dữ liệu cũ tới muộn

Bảng kê `BK-88` dự kiến hai kiện `K-M`, `K-N` trên một pallet `P-88`. Nội dung khai báo lần lượt là 8 chai M và 6 chai N; cả hai kiện chưa được mở kiểm. Không có giả định rằng một chai M bằng một chai N về khối lượng. Lúc 08:00, kho ký nhận pallet còn niêm phong; danh sách thành phần mới là khai báo, chưa xác nhận riêng hai kiện.

Đến 08:20, kho xác nhận thực nhận `K-M` và `K-N`; bản tin nhận N được gửi lại một lần sau mất mạng với cùng mã sự kiện. Mọi số đo sau đây đều thuộc **K-M đóng kín, cùng bao bì**. Phiếu `CAN-01` ghi 3.600 g ở 08:21. Phiếu cân lại `CAN-02` ghi 3,4 kg ở 08:25, được người có thẩm quyền duyệt thay thế `CAN-01`; phiếu cũ tới máy chủ ở 08:40. Kích thước đã được xác nhận là `400 × 300 × 200 mm`. Bì K-M chưa được xác định riêng nên chưa đủ dữ kiện tính tịnh.

Dịch vụ mẫu tính cước từng kiện: thể tích cm³ chia 5.000 ra kg quy đổi, lấy lớn hơn giữa cả bì hiện hành và quy đổi, rồi làm tròn lên bậc 0,5 kg. K-N chưa có số đo được chấp thuận; không dùng số đo của M cho N. Đến mốc chốt 09:00 chưa giao khách, chưa phát sinh thực thu COD; kế hoạch phân bổ COD là M 160.000 đồng và N 180.000 đồng.

Yêu cầu:

- Lập phiếu chốt cho số pallet đã nhận, số kiện nhận hợp lệ, lượng chai đã thực đếm, cả bì hiện hành của M, thể tích M, kg quy đổi M, kg tính cước M và COD thực thu.
- Chỉ rõ các giá trị còn chưa xác định; có thể tính tổng cước khối lượng của cả vận đơn chưa?
- Viết ba tiêu chí nghiệm thu: chống đếm kiện trùng, ngăn số cân cũ làm lùi số hiện hành và ngăn quy cách/kế hoạch COD bị ghi thành kết quả thực tế.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Ba mã trong bảng kê đã khớp là K-11/K-12/K-14; thiếu K-13; thừa K-99; có đọc lặp K-12. K-11 và K-12 mỗi kiện có 6 hộp theo quy cách, chưa thực đếm. K-14 có 5 hộp thực đếm so với 6 dự kiến, thiếu 1. Không dùng quy cách của kiện dự kiến để gán nội dung cho K-99. Tổng nội dung thực có của tất cả kiện chưa xác định, vì chưa kiểm đủ phạm vi. Không tính 5 bản đọc thành 5 kiện.
2. **Bài 2:** K-X là 30 × 20 × 20 cm, 0,012 m³, 2,7 kg cả bì, 2,4 kg quy đổi, 3 kg tính cước. K-Y có 0,04 m³, 3,2 kg cả bì, 8 kg quy đổi, 8 kg tính cước. Tổng tính cước 11 kg theo chính sách này. Với mỗi kiện, cả bì đo thực, kg quy đổi, kg tính cước và thể tích là các đại lượng có vai trò khác nhau; riêng thể tích còn khác thứ nguyên nên không được đưa vào cột kg. Bản gốc g/mm vẫn được giữ để truy nguyên.
3. **Bài 3:** Trước tách, tịnh 4 kg và cả bì 4,5 kg. Sau tách, G1 tịnh 2,4 kg/cả bì 2,8 kg; G2 tịnh 1,6 kg/cả bì 2 kg. Tịnh tổng vẫn 4 kg và lượng hàng vẫn 10 chiếc; tổng cả bì mới 4,8 kg tăng 0,3 kg vì bì đổi. G1 là một kiện đã giao, không phải hai lần giao chỉ vì gửi lại bản tin. COD thực thu 300.000, thiếu nộp 5.000; 200.000 của G2 chưa thu. Tiêu chí: cùng sự kiện POD gửi lại không tạo thêm kết quả giao hoặc khoản thu; quan hệ tách phải giữ đủ 10 chiếc và tổng COD phân bổ 500.000, không giữ thêm nghĩa vụ mở trên kiện nguồn đã kết thúc hiệu lực.
4. **Bài 4:** Phiếu chốt phải giữ các dòng dưới đây thay vì ghép vào một cột số lượng. Phiếu được duyệt thay thế xác định cả bì hiện hành, không phải thứ tự bản tin tới máy chủ.

   | Chỉ tiêu tại 09:00 | Kết quả và căn cứ |
   |---|---|
   | Pallet đã nhận | 1 pallet P-88 theo xác nhận 08:00; không cộng vào số kiện con |
   | Kiện đã nhận hợp lệ | 2 kiện M/N theo xác nhận 08:20; bản gửi lại N không tăng thành 3 |
   | Chai đã thực đếm | Chưa xác định vì chưa mở kiểm; 8 chai M và 6 chai N chỉ theo khai báo |
   | Cả bì hiện hành K-M | 3,4 kg theo CAN-02 đã duyệt; giữ 3.600 g của CAN-01 trong lịch sử với quan hệ thay thế |
   | Thể tích bao ngoài K-M | 40 × 30 × 20 cm = 24.000 cm³ = 0,024 m³ |
   | Kg quy đổi K-M | 24.000 / 5.000 = 4,8 kg |
   | Kg tính cước K-M | max(3,4; 4,8) = 4,8; làm tròn lên bậc 0,5 kg thành 5 kg |
   | COD thực thu | 0 đồng vì chưa giao/chưa thu; 340.000 đồng là tổng kế hoạch, không phải thiếu nộp |

   Tịnh K-M chưa tính được do chưa biết bì; số chai thực có chưa được kiểm; số đo, kg quy đổi và kg tính cước K-N chưa xác định. Vì vậy không đủ dữ liệu tính tổng kg tính cước vận đơn, cũng không được lấy 5 kg của M làm kết quả cả hai kiện. Ba tiêu chí: (a) cùng mã sự kiện nhận N gửi lại chỉ giữ một tác động nhận kiện; (b) khi CAN-01 đến lúc 08:40, số hiện hành vẫn là CAN-02, đồng thời xem được lý do và người duyệt thay thế; (c) khi không có biên bản kiểm nội dung/POD/khoản thu, giao diện ghi rõ lượng theo khai báo, số kiện đã nhận và COD kế hoạch, không tự điền lượng đã đếm, đã giao hoặc đã thu. Các tiêu chí này chặn kết luận vượt mức bằng chứng, không chỉ chặn lỗi số học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba dòng quét hợp lệ vẫn có thể chỉ tương ứng hai kiện riêng biệt?
2. Khi nhận kín hai thùng có quy cách 12 chai/thùng, được báo 24 chai theo quy cách nhưng vì sao chưa được báo đã thực đếm 24 chai?
3. Sau tái đóng gói, tổng tịnh bảo toàn nhưng tổng cả bì tăng có nhất thiết là sai lệch hàng không? Cần kiểm gì trước khi kết luận?
4. Vì sao tổng thể tích bao ngoài từng kiện và thể tích bao ngoài pallet không được cộng cho cùng tải?
5. Với hai dịch vụ có cùng hệ số quy đổi, vì sao kết quả tính cước vẫn có thể khác nhau dù dùng cùng bộ số đo?
6. Sự kiện nhận tiền tới muộn có đủ để kết luận khách đã nhận đủ toàn bộ hàng của một đơn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Các dòng có thể lặp lại cùng mã kiện hoặc cùng sự kiện. Cần đếm tập định danh được chấp nhận trong đúng phạm vi bàn giao; bản đọc lặp vẫn được lưu phục vụ truy vết nhưng không tạo thêm vật thể.
2. Quy cách là căn cứ suy ra lượng nội dung của bao gói theo cấu hình, không phải biên bản kiểm từng chai. Kết quả thực đếm chỉ được ghi trong phạm vi đã mở kiểm theo thẩm quyền; hai nhãn bằng chứng phải được giữ riêng.
3. Không nhất thiết. Thêm hộp hoặc vật liệu chèn làm bì tăng; cần so đúng lượng theo dòng/đơn vị cơ sở, phần bì được bao gồm, hồ sơ thao tác và số đo trước–sau. Chỉ so cả bì rồi kết luận thừa hàng sẽ nhầm bao bì thành sản phẩm.
4. Hai số đo phủ cùng một phần không gian ở hai cấp khác nhau. Cộng chúng đếm chồng tải; báo riêng từng chỉ tiêu hoặc chọn một cấp đo theo mục đích đặt chỗ, phân tích bao gói hay tính cước.
5. Chính sách còn quy định cấp tính từng kiện hay toàn lô, lấy lớn hơn trước hay sau cộng, bậc và thứ tự làm tròn. Phải lưu đủ phiên bản quy tắc để tái lập kết quả, không chỉ giữ hệ số.
6. Không. Khoản thu phải được phân giải về đúng giao dịch, kiện/lần giao và nguồn; ngay cả khoản thu có thật cũng không thay POD hoặc xác nhận lượng hàng. Giữ riêng bằng chứng hàng và tiền để không đóng cả đơn chỉ từ bản tin thu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chỉ tiêu nêu đối tượng, đơn vị, vai trò khai báo/đo/đếm/suy ra và phạm vi bằng chứng.
- [ ] Số kiện khớp/thiếu/thừa được tính theo tập mã nhận hợp lệ; bản quét trùng không bù mã thiếu.
- [ ] Nhận pallet, nhận từng kiện và kiểm món có kết quả riêng, không sinh tự động bằng chứng cấp con.
- [ ] Quy cách quy đổi lượng hàng gắn đúng SKU, đơn vị nguồn–đích và hiệu lực; thiếu cấu hình thì giữ chờ xác minh.
- [ ] Phiếu cân chỉ rõ tịnh/bì/cả bì và thành phần bao bì; hai giá trị chỉ so khi cùng cơ sở.
- [ ] Kích thước đã chuẩn hóa cả ba chiều; thể tích sản phẩm, từng kiện và tải pallet không bị nhập lẫn hoặc cộng chồng.
- [ ] Giá trị quy đổi/tính cước giữ riêng số đo gốc; tái lập được hệ số, cấp tính và thứ tự làm tròn.
- [ ] Số đo đến muộn không tự ghi đè số hiện hành; quan hệ thay thế có căn cứ và lịch sử đọc được.
- [ ] Tách/gộp bảo toàn lượng theo dòng nhưng cho phép bì/thể tích thay đổi có giải thích; mã nguồn hết hiệu lực không còn nghĩa vụ trùng.
- [ ] POD và COD chỉ tác động đúng phạm vi; tách tiền chưa thu, thực thu, thực nộp và chênh lệch thiếu nộp.

## Ghi nhớ

Một báo cáo logistics tốt không chỉ làm cho tổng số bằng nhau. Nó cho biết **tổng nào đang được so, đơn vị nào, cấp hàng nào, thời điểm nào và bằng chứng nào cho phép kết luận**. Kiện, món, kg, m³ và tiền là các lớp liên quan nhưng không thể dùng thay nhau.

Khi gặp chênh lệch, trước hết kiểm tra phạm vi và đơn vị; sau đó mới kiểm công thức, dữ liệu nguồn và hàng thực tế theo quyền được phép. Giữ nguyên giá trị gốc, lịch sử sửa sai và phần việc chưa kiểm để không biến một phép quy đổi thuận tiện thành xác nhận giao nhận sai.

## Tài liệu tham khảo

- [UNECE — Recommendation 20: Codes for Units of Measure Used in International Trade, Revision 6 (2009)](https://unece.org/sites/default/files/2023-10/Rec20_Rev6e_2009.pdf): tra cứu mục đích và phạm vi bộ mã đơn vị đo; đây là bản tài liệu nền, không phải khẳng định danh mục mã mới nhất. Khi xây dựng ánh xạ thật phải chốt đúng phiên bản áp dụng với đối tác, không suy quy cách SKU từ mã đơn vị.
- [GS1 — Logistic Label Guideline 1.3.0](https://ref.gs1.org/guidelines/logistic-label/1.3.0/): đối chiếu định danh đơn vị logistics, thông tin số lượng và đo lường trên nhãn; không coi lần đọc nhãn là bằng chứng đã mở kiểm nội dung.
- [DHL Express UK — Measuring and weighing advice](https://uk.express.dhl.com/measuring-and-weighing-advice/): xem một nhà cung cấp phân biệt cân thực tế với khối lượng theo kích thước và công bố cách đo; hệ số, làm tròn và tính cước trong dự án vẫn phải lấy từ đúng điều kiện dịch vụ được chấp thuận.
