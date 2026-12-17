# Xác định nhu cầu lấy hàng theo khu vực và khung thời gian

> Nhu cầu lấy hàng không phải số đơn vừa được tạo, mà là phần hàng cần được nhận tại một điểm có thể tiếp cận trong một khoảng thời gian xác định. Một kế hoạch tốt phải giữ riêng điều khách yêu cầu, điều mạng vận chuyển đã chấp thuận và lượng hàng thực sự đã được bàn giao; gộp nhu cầu để điều phối không được làm mất danh tính hay bằng chứng của từng kiện.

## Mục tiêu học tập

- Phân biệt yêu cầu lấy, lần đến và phần hàng để tổng hợp số việc mà không đếm kép.
- Xác định khu vực có căn cứ cùng khoảng bắt đầu khả thi từ giờ sẵn sàng, giờ bàn giao và thời gian kiểm nhận.
- Lập bảng ứng viên, phân bổ và việc chờ xử lý, giữ riêng các đại lượng kiện, kg, m³ và phút thao tác.
- Đối chiếu kết quả nhận từng kiện để tính phần nhu cầu còn mở khi nhận tách, đổi lịch hoặc mất kết nối.
- Viết tiêu chí nghiệm thu cho gửi lại, dữ liệu muộn và liên kết lấy hàng với POD/COD mà không đóng sai nghĩa vụ.

Bài học xây dựng đầu vào nghiệp vụ cho kế hoạch lấy hàng: ai cần lấy, tại đâu, khi nào hàng sẵn sàng, lượng việc là bao nhiêu và phần nào chưa đủ điều kiện để xếp. Bài không giải thuật tối ưu tuyến hay thiết kế phần mềm định vị. Công nghệ chỉ được xét ở tác động đến tính đúng của dữ liệu, quyết định điều phối và khả năng đối chiếu khi nhân viên làm việc ngoài hiện trường.

Các khu vực, mã, thời gian, tải trọng, định mức và chính sách trong ví dụ là **giả định phục vụ học tập**, không phải cam kết của hãng vận chuyển hoặc định mức chung của ngành. Toàn bộ ví dụ dùng hàng thông thường, không nguy hiểm. Mỗi tình huống thực hành độc lập, không cộng vào số liệu của tình huống mẫu.

## 1. Đơn vị nhu cầu phải rõ trước khi tổng hợp

Một khách có thể tạo nhiều đơn hàng, gom thành nhiều kiện và đề nghị nhân viên đến nhận một lần. Ngược lại, một yêu cầu lấy có thể cần hai lần đến vì hàng chưa sẵn sàng hoặc địa điểm không cho nhận hết trong một khung. Vì vậy, không dùng một con số “số đơn” cho mọi mục đích.

| Đối tượng | Vai trò trong kế hoạch lấy | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại và các dòng hàng cần thực hiện | Có bao nhiêu kiện thực tế hoặc hãng đã nhận hàng |
| Kiện hàng | Đơn vị vật lý cần nhận, đếm, xếp và bàn giao | Một kiện luôn tương ứng một đơn hoặc một lần đến |
| Vận đơn | Phạm vi dịch vụ vận chuyển được định danh | Đã in nhãn đồng nghĩa đã lấy hoặc đã xác nhận đủ kiện |
| Yêu cầu lấy hàng | Đề nghị nhận một phạm vi hàng tại điểm và khoảng thời gian cụ thể | Đã được xếp lịch, nhân viên đã nhận nhiệm vụ hoặc đã đến |
| Lần đến lấy | Một lần thực hiện tại điểm có người thực hiện, thời điểm và kết quả | Đã nhận đủ mọi yêu cầu tại điểm đó |
| Lần giao cho người nhận | Lượt thực hiện chặng giao cuối, có kết quả theo phần hàng | Có thể dùng thay mã lần lấy hoặc chứng minh việc nhận tại đầu nguồn |

Quan hệ giữa yêu cầu lấy và phần hàng phải được lưu đủ rõ. Nếu `YL-01` lấy hai vận đơn với năm kiện, cần truy được năm mã kiện và người gửi của chúng. Nếu mới có số kiện dự kiến, phải ghi đó là **ước tính**, cùng thời điểm và nguồn cung cấp; không tạo bằng chứng nhận giữ cho các kiện chưa xuất hiện.

**Hai khách cùng kho không tự trở thành một người gửi.** Có thể dùng một lần đến để phục vụ cả hai khi điều kiện cho phép, nhưng nhận giữ, chứng từ, nhãn, COD và kết quả lấy vẫn phải phân tách đúng chủ thể. Tương tự, cùng một khách gửi lại thông báo không tự tạo thêm lần lấy.

## 2. Bộ dữ liệu đủ để hình thành một nhu cầu có thể xếp

Đầu vào cần phục vụ quyết định, không chỉ hoàn thành biểu mẫu. Một trường đã có giá trị có thể vẫn chưa đủ căn cứ: địa chỉ đúng định dạng nhưng sai cổng; số liên hệ có người trả lời nhưng người đó không được bàn giao; giờ khách mong muốn nhưng hàng chưa đóng xong.

| Nhóm dữ liệu | Nội dung cần biết | Câu hỏi kiểm tra trước khi đưa vào tổng hợp |
|---|---|---|
| Danh tính yêu cầu | Khách, kênh nguồn, mã ý định lấy, phiên bản, nguồn xác nhận | Đây là yêu cầu mới, gửi lại hay sửa yêu cầu đang tồn tại? |
| Điểm lấy | Địa chỉ, mã điểm, cổng thực nhận, tọa độ nếu được xác minh, liên hệ bàn giao | Hai dòng có thực sự cùng nơi và cùng điều kiện tiếp cận? |
| Phạm vi hàng | Đơn/vận đơn liên quan, mã kiện hoặc số dự kiến, nội dung được phép nhận | Có phần hàng nào đang nằm ở yêu cầu hoặc lịch khác? |
| Độ lớn công việc | Số kiện, kg, thể tích, kích thước lớn nhất, thời gian kiểm nhận ước tính | Các con số có cùng phạm vi và đơn vị; có thiếu đại lượng quyết định năng lực? |
| Thời gian | Ngày lấy, giờ hàng sẵn sàng, khoảng bên gửi có thể bàn giao, lịch điểm lấy | Có khoảng thực hiện khả thi hay chỉ là một giờ mong muốn? |
| Điều kiện dịch vụ | Sản phẩm, tuyến, hồ sơ, quyền nhận tách, công cụ hoặc loại xe phù hợp | Phần hàng đã qua cổng nhận dịch vụ chưa? |
| Trạng thái và bằng chứng | Chấp thuận, hủy, đổi lịch, phân công, kết quả ngoài hiện trường | Dữ liệu hiện có chứng minh được điều gì và còn thiếu gì? |

COD ở bước này là **nghĩa vụ thu hộ dự kiến ở đầu giao**, gắn với đúng phạm vi hàng và chính sách. Nó không làm tăng kg hay m³ cần lấy, không tự trở thành tiền nhân viên lấy hàng đã thu, và không thay cho phí lấy hoặc phí vận chuyển. Nếu có thu phí tại đầu gửi, phải biểu diễn bằng nghiệp vụ phí riêng, không nhập chung vào COD.

Không được lấy mức trung bình để lấp dữ liệu thiếu rồi trình bày như sự thật. Có thể dùng ước tính cho dự báo nguồn lực nếu được chấp thuận, nhưng phải công khai giả định, khoảng bất định và cổng kiểm lại trước điều phối. Yêu cầu thiếu kích thước của kiện cồng kềnh không được coi “đủ tải” chỉ vì biết số kg.

## 3. Xác định khu vực bằng điểm phục vụ và phiên bản đang hiệu lực

Khu vực trong kế hoạch lấy là **phân vùng vận hành**, không nhất thiết trùng tên quận, phường hay mã bưu chính. Một tuyến đường có thể nằm trong vùng phục vụ nhưng cổng vào kho lại thuộc luồng tiếp cận khác. Một tòa nhà có nhiều khách, nhiều cổng và giờ tiếp nhận riêng không nên bị gộp chỉ bằng chuỗi địa chỉ gần giống nhau.

Cần chốt tối thiểu:

1. **Điểm vật lý đã được xác minh:** nhân viên sẽ gặp ai ở cổng hoặc khu bàn giao nào; việc xác minh chưa đủ phải giữ trạng thái chờ, không đoán vùng.
2. **Bản đồ vùng và thời điểm áp dụng:** `VUNG-v3` dùng cho ngày dịch vụ nào, có ngoại lệ công trình hoặc hạn chế xe không.
3. **Khả năng phục vụ theo sản phẩm:** vùng nhận hàng thường không tự suy ra nhận được kiện lớn hoặc dịch vụ có giờ hẹn.
4. **Người quyết định trường hợp giáp ranh:** nếu hai bộ quy tắc cùng khớp hoặc không có bộ nào khớp, giao việc xác minh có chủ sở hữu; không âm thầm chọn vùng ít tải hơn.
5. **Lịch sử đổi vùng:** thay bản đồ không được làm mất vùng đã dùng khi chấp thuận và vùng dùng cho kế hoạch hiện tại.

Ví dụ điểm `P-19` trước thuộc vùng A, từ ngày D+1 chuyển sang B. Báo cáo kế hoạch cho D dùng bản có hiệu lực cho D. Nếu chuyến đang chạy được điều chuyển do hạn chế đột xuất, cần lưu quyết định điều chuyển và tác động, không chỉ sửa vùng gốc thành B để khiến báo cáo lịch sử có vẻ đúng từ đầu.

**Gộp theo vùng không có nghĩa là gộp quyền giữ hàng.** Một nhân viên phụ trách vùng A chưa nhận trách nhiệm đối với mọi kiện dự kiến trong A. Trách nhiệm nhận giữ chỉ xuất hiện cho phạm vi được bàn giao và chấp nhận theo quy tắc đã chốt.

## 4. Tính khoảng lấy khả thi thay vì chỉ lưu một giờ hẹn

Cần phân biệt ít nhất bốn mốc:

- **Giờ khách đề nghị:** mong muốn ban đầu, có thể chưa được chấp thuận.
- **Giờ hàng sẵn sàng:** thời điểm có đủ hàng và điều kiện để bắt đầu kiểm nhận; nếu mới là dự kiến thì phải ghi rõ.
- **Khoảng bên gửi có thể bàn giao:** thời gian điểm lấy mở cửa và có người đủ quyền bàn giao.
- **Khoảng mạng có thể phục vụ:** phụ thuộc vùng, sản phẩm, nguồn lực và điều kiện ngày đó; chưa phải lịch cá nhân của nhân viên.

Khoảng có thể bắt đầu lấy phải nằm trong phần giao nhau của các điều kiện trên. Tuy nhiên, **có giao nhau chưa đủ để hoàn thành công việc**. Nếu cần 15 phút kiểm nhận, nơi gửi đóng lúc 11:00 và yêu cầu hoàn tất trước khi đóng, bắt đầu 10:55 không khả thi.

Có thể diễn đạt quy tắc của một dịch vụ giả định như sau:

```text
Bắt đầu sớm nhất = thời điểm muộn nhất trong các mốc sẵn sàng và mở phục vụ.
Hoàn tất muộn nhất = thời điểm sớm nhất trong các mốc đóng bàn giao và hạn dịch vụ.
Khoảng khả thi chỉ có khi còn đủ thời gian thực hiện đã được chấp thuận.
```

Đây là mô hình nghiệp vụ cho tình huống, không phải công thức thay thế việc lập tuyến. Thời gian di chuyển, chờ cổng, an toàn, nghỉ ca và giới hạn xe vẫn cần được xét ở bước lập phương án. Trường hợp dịch vụ chỉ cam kết **đến trước giờ đóng** thay vì **hoàn tất trước giờ đóng** phải dùng nghĩa khác, được nêu rõ; không lấy một trường “latest time” để tự suy ra nghĩa hợp đồng.

### 4.1. Những trường hợp biên cần quy định

| Trường hợp | Quyết định cần có |
|---|---|
| Hàng sẵn sàng lúc 11:30, khoảng đề nghị 09:00–11:00 | Không tự xếp vào khung cũ; xin đổi khoảng hoặc ghi chưa khả thi |
| Điểm nghỉ trưa 11:30–13:00 | Biểu diễn hai khoảng mở cửa, không coi 09:00–15:00 là liên tục |
| Yêu cầu kết thúc đúng 11:00 | Chốt quy tắc bao gồm hay không bao gồm mốc biên, độ chính xác phút/giây |
| Khách chỉ sẵn sàng một phần | Chốt được nhận tách hay phải đợi đủ; ghi riêng phần còn lại |
| Nhân viên dự kiến tới trước giờ hàng sẵn sàng | Có thể bố trí chờ nếu phương án cho phép, không đánh dấu đã lấy |
| Qua ngày hoặc khác múi giờ | Lưu ngày, múi giờ và lịch áp dụng; không chỉ giữ chuỗi “09:00” |
| Khách yêu cầu đổi giờ khi nhân viên mất mạng | Giữ đề nghị và trạng thái tiếp nhận chỉ dẫn; chưa coi lịch cũ đã được thu hồi |

## 5. Tổng hợp nhu cầu mà không đếm kép và không giấu phần chưa xếp

Một bảng theo vùng và khung giờ nên trả lời được **hai câu hỏi khác nhau**:

- Có bao nhiêu công việc cần được phục vụ, kể cả phần còn vướng?
- Bao nhiêu công việc hiện đủ dữ kiện và điều kiện để đưa vào một phương án cụ thể?

Nếu chỉ hiển thị số đã xếp, vùng có nhiều yêu cầu lỗi sẽ có vẻ ít việc. Nếu đưa mọi yêu cầu vào tải chắc chắn, điều phối lại dành nguồn lực cho đơn đã hủy hoặc hàng chưa sẵn sàng. Cần giữ các nhóm rõ ràng: đủ điều kiện chờ xếp, đã gán vào kế hoạch, chờ xác minh, chưa khả thi theo thời gian, đã hủy có hiệu lực, đã có kết quả và kết quả chưa rõ.

### 5.1. Chọn phạm vi đếm và phân bổ một lần

Một yêu cầu chấp nhận khoảng 09:00–12:00 có thể phù hợp với cả khung điều hành 09:00–10:30 và 10:30–12:00. Không được cộng trọn yêu cầu vào cả hai rồi tính tổng ca như hai nhu cầu khác nhau.

Có hai cách báo cáo khác nhau, phải đặt tên rõ:

- **Tập ứng viên theo khung:** một yêu cầu có thể xuất hiện ở nhiều khung để cân nhắc. Các cột có thể chồng lấp; không cộng thành tổng duy nhất.
- **Phân bổ đề xuất theo khung:** mỗi phần hàng được gán đúng một khung đang hiệu lực; tổng các khung có thể đối chiếu với tổng phần hàng đã phân bổ.

Khi nhận tách, đơn vị chống đếm kép là **phần hàng đã được tách và định danh**, không phải toàn yêu cầu. Việc chuyển hai kiện từ lịch sáng sang chiều phải loại phần đó khỏi phân bổ sáng ở phiên bản mới, nhưng vẫn giữ lịch sử phiên bản sáng cũ.

### 5.2. Giữ nhiều thước đo công việc

| Chỉ số | Dùng để làm gì | Giới hạn |
|---|---|---|
| Yêu cầu duy nhất | Theo dõi đầu việc và trao đổi khách | Không phản ánh số lần đến hoặc độ lớn hàng |
| Điểm/lần đến dự kiến | Ước tính thời gian tiếp cận, chờ và dừng | Cùng điểm nhưng khác khung có thể cần hai lần đến |
| Kiện dự kiến | Ước tính kiểm mã, xếp và đối chiếu | Không thay kg, m³ hoặc số món trong kiện |
| Kg và m³ dự kiến | Sàng lọc nguồn lực và tải | Phải là cùng phạm vi, không trộn kg tính cước với kg vật lý |
| Phút xử lý dự kiến | Ước tính công việc tại điểm | Phải nêu gồm/chưa gồm chờ cổng, di chuyển, kiểm hồ sơ |
| Nhu cầu chưa đủ dữ liệu | Thấy phần việc đang bị chặn | Không biến giá trị chưa biết thành số 0 |

Khi hai yêu cầu dùng chung một lần đến, phần thời gian cố định ở điểm chỉ được tính một lần nếu quy trình thực sự cho dùng chung. Nhưng thời gian kiểm từng khách, chứng từ và từng phần hàng vẫn có thể khác nhau. Không mặc định giảm một nửa toàn bộ thời gian chỉ vì hai khách cùng địa chỉ.

## 6. Luồng quyết định từ yêu cầu đến kết quả lấy

```mermaid
flowchart TD
    A["Nhận yêu cầu và phiên bản nguồn"] --> B["Phân biệt tạo mới, gửi lại và sửa đổi"]
    B --> C["Xác minh điểm lấy cùng khu vực hiệu lực"]
    C --> D["Đối chiếu phần hàng, điều kiện và độ lớn việc"]
    D --> E["Tính khoảng sẵn sàng và bàn giao khả thi"]
    E --> F{"Đủ dữ kiện để xếp?"}
    F -->|Chưa| G["Giữ nhu cầu chờ với lý do và người xử lý"]
    G --> C
    F -->|Đủ| H["Tổng hợp vùng và chọn một khung đề xuất"]
    H --> I["Kiểm phương án nguồn lực rồi chấp thuận lịch"]
    I --> J["Giao nhiệm vụ và theo dõi chỉ dẫn thay đổi"]
    J --> K["Đối chiếu hàng thực tế cùng bằng chứng nhận giữ"]
    K --> L["Ghi kết quả từng kiện và phần chưa lấy"]
    L --> M["Đối chiếu kế hoạch, nhu cầu còn lại và tiền riêng"]
```

Luồng chờ có người xử lý và điều kiện ra khỏi hàng đợi. Không có dữ kiện không đồng nghĩa không có nhu cầu. Tương tự, từ “đã giao nhiệm vụ” sang “đã lấy” cần bằng chứng thực nhận, không chỉ một thay đổi màu trên bản đồ.

## 7. Ví dụ hoàn chỉnh: chốt nhu cầu sáng tại hai khu vực

### 7.1. Dữ kiện và quy tắc giả định

Ngày D, cùng múi giờ UTC+07:00. Điều phối lập ảnh chụp nhu cầu lúc **08:30**; chỉ dữ liệu đã được chấp nhận đến mốc này được dùng trong ảnh đó. Vùng `VUNG-v3` có hiệu lực cho D. Các khung sáng và chiều ở bảng dưới là cách chia điều hành nội bộ, không phải cam kết đã gửi khách.

Dịch vụ trong ví dụ quy định hàng phải được nhận xong không muộn hơn cuối khoảng bàn giao, bao gồm mốc kết thúc. Một lần đến có **4 phút chuẩn bị tại điểm**, sau đó cộng phút kiểm nhận riêng từng yêu cầu. Các số phút này không bao gồm di chuyển, chờ cổng và dự phòng. R01 và R02 được phép phục vụ chung tại P01; có hai người đại diện đủ quyền, hai bộ chứng từ và hai danh sách kiện riêng.

| Yêu cầu | Điểm/vùng đã xác minh | Khoảng có thể bàn giao | Hàng sẵn sàng | Kiện dự kiến | Kg vật lý | m³ | Phút kiểm riêng | Tình trạng tại 08:30 |
|---|---|---|---|---:|---:|---:|---:|---|
| R01 | P01/A | 09:00–11:00 | 09:00 | 3 | 18 | 0,12 | 8 | Đủ điều kiện; khách S1 |
| R02 | P01/A | 09:00–11:00 | 09:15 | 2 | 12 | 0,08 | 5 | Đủ điều kiện; khách S2 |
| R03 | P02/B | 10:00–12:00 | 10:00 | 4 | 32 | 0,20 | 9 | Đủ điều kiện; khách S3 |
| R04 | P03/A | 13:00–15:00 | 13:00 | 1 | 5 | 0,03 | 3 | Đủ điều kiện chiều |
| R05 | P04/B | 09:00–11:00 | 11:30 | 2 | 10 | 0,06 | 4 | Chưa khả thi; chờ đổi khoảng |
| R06 | Chưa xác minh cổng | 09:00–12:00 | 09:00 | 2 | Chưa biết | Chưa biết | Chưa biết | Chờ xác minh điểm và lượng việc |
| R07 | P05/A | 09:00–11:00 | 09:00 | 1 | 3 | 0,02 | 3 | Hủy đã có hiệu lực lúc 08:20; chưa bàn giao |

R01 có một bản gửi lại cùng ý định, cùng phiên bản, không đổi nội dung. Bản này được liên kết với R01 chứ không thêm dòng nhu cầu. R06 không bị gán vào A hoặc B chỉ để bảng đủ cột.

### 7.2. Sản phẩm đầu ra tại 08:30

| Nhóm phân bổ đề xuất | Yêu cầu duy nhất | Lần đến dự kiến | Kiện | Kg | m³ | Phút tại điểm, chưa tính di chuyển/chờ |
|---|---:|---:|---:|---:|---:|---:|
| A, sáng | 2 | 1 | 5 | 30 | 0,20 | 4 + 8 + 5 = 17 |
| B, sáng | 1 | 1 | 4 | 32 | 0,20 | 4 + 9 = 13 |
| A, chiều | 1 | 1 | 1 | 5 | 0,03 | 4 + 3 = 7 |
| **Tổng đủ điều kiện đã chọn khung** | **4** | **3** | **10** | **67** | **0,43** | **37** |

Hai lần đến buổi sáng có 9 kiện, 62 kg, 0,40 m³ và 30 phút thao tác tại điểm. Bảng **không khẳng định một nhân viên hoặc một xe đủ phục vụ**: chưa có thời gian di chuyển, điều kiện an toàn, năng lực ca và phương án vào cổng. Nếu phải nhận xong tại P01 không muộn hơn 11:00, lần đến chung bắt đầu muộn nhất 10:43 theo định mức 17 phút của ví dụ. R02 chỉ sẵn sàng từ 09:15, nên không dùng 09:00 làm giờ bắt đầu nhận đủ cả hai yêu cầu.

Bảng việc chưa được phân bổ:

| Phạm vi | Lý do chưa xếp | Người chịu trách nhiệm xử lý trong ví dụ | Điều kiện để xét lại |
|---|---|---|---|
| R05, 2 kiện | Sẵn sàng sau khi đóng bàn giao | Điều phối trao đổi khách S5 | Có khoảng mới khả thi và chấp thuận; không tự dời sang chiều |
| R06, 2 kiện dự kiến | Chưa rõ cổng, vùng, kg và m³ | Nhân viên xác minh điểm, khách S6 | Điểm lấy cùng độ lớn việc đủ căn cứ; kiểm lại điều kiện dịch vụ |
| R07 | Hủy đã có hiệu lực, chưa nhận hàng | Không có việc lấy còn mở | Chỉ xét lại qua yêu cầu được chấp thuận mới, không khôi phục bằng bản gửi cũ |

Có sáu yêu cầu chưa hủy, trong đó bốn đủ điều kiện đã phân bổ và hai đang chờ xử lý. Số kiện dự kiến chưa hủy là 14; chỉ 10 kiện nằm trong bảng phân bổ. Tổng kg của cả sáu yêu cầu **chưa biết**, vì R06 chưa có kg; không được công bố 77 kg thành tổng mọi nhu cầu. Con số 77 chỉ là 67 kg đã phân bổ cộng 10 kg của R05 trong phạm vi có dữ liệu.

### 7.3. Từ kế hoạch sang thực nhận và phần còn mở

Sau khi một phương án nguồn lực riêng đã được kiểm và lịch được chấp thuận, phát sinh các sự việc:

| Mốc | Bằng chứng và sự việc | Quyết định nghiệp vụ |
|---|---|---|
| 09:20–09:37 | Nhân viên thực hiện lần đến LK01 tại P01; thiết bị mất mạng. R01 bàn giao K11 và K12, tổng 12 kg/0,08 m³; K13 chưa sẵn sàng. R02 bàn giao đủ K21 và K22, 12 kg/0,08 m³ | LK01 nhận 4 kiện, 24 kg, 0,16 m³. Nhận tách R01 được chính sách cho phép; không nhận thay K13 |
| 09:45 | Khách R01 đề nghị lấy K13 vào 13:00–15:00; điều phối đang kiểm khả năng | Có nhu cầu còn lại, chưa có lịch chiều được chấp thuận |
| 10:05–10:18 | LK02 tại P02 nhận đủ K31–K34 của R03, 32 kg/0,20 m³; có chứng từ được chấp nhận | R03 hoàn tất phạm vi lấy của bốn kiện, chưa phải giao người nhận |
| 10:20 | LK01 đồng bộ bằng chứng; gói kết quả bị gửi lại hai lần với cùng định danh | Chấp nhận một kết quả 4 kiện; lưu bản truyền lại nhưng không tăng lượng nhận |
| 10:25 | Bản phân công cũ “chưa thực hiện LK01” đến muộn | Giữ lịch sử phân công; không kéo kết quả nhận đã có căn cứ về chưa lấy |
| 10:30 | Chốt ảnh nhu cầu mới | Đã nhận sáng 8/9 kiện theo phạm vi đã phân bổ; K13 còn mở 6 kg/0,04 m³, chờ quyết định lịch mới |

Những số 24 và 32 kg là tổng lượng nhận của hai điểm, không phải toàn nhu cầu trong ngày. Một lần đến LK01 đã kết thúc nhưng R01 chưa được lấy đủ; đóng LK01 không được đóng luôn R01. Khi K13 được chấp thuận lịch mới, ảnh phân bổ mới phải gắn phần hàng này đúng một lần. Không cộng cả R01 ba kiện vào chiều trong khi K11 và K12 đã nhận.

Đối chiếu phần sáng đã phân bổ ở mốc 10:30:

```text
9 kiện dự kiến = 8 kiện đã nhận có căn cứ + 1 kiện chưa được nhận.
62 kg dự kiến = 56 kg đã nhận trong tình huống + 6 kg phần còn mở.
0,40 m³ dự kiến = 0,36 m³ đã nhận trong tình huống + 0,04 m³ phần còn mở.
```

Các đẳng thức này đúng vì ví dụ cho số đo và phạm vi nhất quán. Trong vận hành thật, chênh do cân lại hoặc đóng lại cần hồ sơ riêng; không ép số thực nhận bằng số dự kiến để làm khớp phương trình.

### 7.4. Liên kết sang giao hàng và COD mà không đóng sai việc lấy

R01 có đơn DH01 và vận đơn VD01 gồm K11, K12, K13. COD được phê duyệt theo kiện lần lượt 200.000, 150.000 và 250.000 đồng; dịch vụ cho giao tách và chỉ thu phần được nhận. Ở một mốc sau độc lập với bảng chốt 10:30, K11 có POD hợp lệ trong lần giao LG11 và thu 200.000 đồng; K12 chưa giao; K13 chưa được lấy. Vận đơn chưa giao đủ và COD 600.000 đồng chỉ là tổng kế hoạch ban đầu.

Nếu kết quả LG11 được gửi lại khi thiết bị mất mạng, vẫn chỉ có một khoản thu 200.000 đồng. Nếu quỹ chỉ nhận nộp 190.000 đồng, mở chênh 10.000 đồng theo bảng kê; không sửa lượng đã lấy hoặc xóa POD để cân tiền. Phần COD 400.000 chưa được thu của K12/K13 không phải khoản thiếu nộp 400.000. Nhật ký lấy, POD và bảng kê tiền nối được qua định danh, nhưng chứng minh ba việc khác nhau.

Bốn điểm thiết kế của tình huống:

1. **Chọn phần hàng làm căn cứ:** K13 còn mở dù lần đến đã kết thúc; không lặp nhận K11/K12.
2. **Tách ứng viên với phân bổ:** R05 còn là nhu cầu, nhưng không chen vào tải sáng khi khoảng bất khả thi.
3. **Gộp phục vụ, không gộp chứng từ:** chung P01 và LK01 vẫn giữ R01/R02 cùng người gửi riêng.
4. **Giữ hai mốc sự việc và biết dữ liệu:** ảnh 10:00 có thể chưa biết kết quả ngoại tuyến; ảnh 10:30 biết kết quả có hiệu lực từ 09:37. Báo cáo sửa đổi phải nêu căn cứ, không viết lại ảnh cũ như thể đã biết sẵn.

## 8. Thay đổi trong ca và tiêu chí nghiệm thu

Thay đổi số kiện, địa chỉ, giờ sẵn sàng hoặc hủy có thể đến trong lúc nhân viên đã được giao việc. Bản kế hoạch mới cần thể hiện phần được thêm, bớt hoặc đổi; ai nhận chỉ dẫn và công việc cũ đã được chặn đến đâu. Khi kết quả hiện trường chưa rõ, không giải phóng tải hoặc phát lệnh lấy thay chỉ vì màn hình chưa báo nhận.

Các tiêu chí có thể đưa vào nghiệm thu nghiệp vụ:

1. Gửi lại R01 với cùng ý định/phiên bản không tăng yêu cầu, kiện hoặc lần đến dự kiến.
2. Hai khách cùng điểm chỉ được dùng một lần đến khi khoảng và quyền bàn giao tương thích; chứng từ không gộp sai chủ thể.
3. Yêu cầu có khoảng sẵn sàng rỗng không được đánh dấu đủ điều kiện; có lý do và người xử lý.
4. R06 chưa rõ điểm không bị tự gán vùng; đại lượng chưa biết không biến thành 0.
5. Bảng phân bổ một phần hàng đúng một khung; bảng ứng viên có chồng lấp phải có nhãn cảnh báo không cộng cột.
6. Một số kg không thay số kiện, kg tính cước không thay kg vật lý; mọi tổng nêu đúng phạm vi và phiên bản.
7. Hủy đã có hiệu lực loại R07 khỏi nhu cầu mở; bản tạo cũ đến lại không hồi sinh việc lấy.
8. Lấy thiếu có danh sách nhận/không nhận rõ, lý do, nơi giữ và bước tiếp theo; đóng lần đến không đóng phần chưa lấy.
9. Kết quả gửi lại không nhận hai lần; sự kiện phân công cũ không hạ kết quả đã được chứng minh.
10. Thay đổi được lưu theo hiệu lực và mốc tiếp nhận; báo cáo quá khứ phân biệt ảnh đã công bố với kết quả hồi cứu.
11. Lượng đã lấy, đã giao và COD thực thu/đã nộp được đối chiếu riêng; không dùng một trạng thái chung để kết thúc mọi nghĩa vụ.
12. Số tổng hợp đến được đúng các yêu cầu/phần hàng nguồn; sửa sai có căn cứ và người phê duyệt thay vì chỉnh số tổng bằng tay.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đếm mọi đơn được tạo là một lần lấy | Tăng giả số điểm dừng và nguồn lực | Nhóm yêu cầu theo ý định lấy và phần hàng; chỉ gộp lần đến khi có điều kiện tương thích |
| Gán vùng bằng tên quận hoặc điểm đầu tiên hệ thống tìm thấy | Phân công sai cổng, sai khả năng phục vụ | Xác minh điểm lấy, bản vùng và ngoại lệ có hiệu lực; giữ chờ nếu chưa rõ |
| Xếp giờ khách mong muốn dù hàng chưa sẵn sàng | Nhân viên đến nhưng không có hàng, phát sinh lấy lại | Dùng giao của khoảng bàn giao/sẵn sàng và đủ thời gian thực hiện; chốt lại với khách |
| Cộng cùng nhu cầu linh hoạt vào hai khung rồi cộng tổng | Một phần hàng giữ chỗ hai lần | Tách bảng ứng viên khỏi bảng phân bổ, gắn mỗi phần hàng một phân bổ hiệu lực |
| Coi thiếu kg hoặc m³ là 0 | Phương án có vẻ nhẹ nhưng thực tế quá tải | Ghi chưa biết và chặn quyết định phụ thuộc; dùng giả định chỉ khi được công khai, có cổng kiểm lại |
| Đã kết thúc lần đến thì đóng toàn bộ yêu cầu | Mất phần kiện chưa lấy và trách nhiệm theo dõi | Lưu kết quả từng kiện, phần còn mở, chính sách lấy tách và yêu cầu lịch tiếp |
| Dùng bản tin tới sau cùng làm sự thật hiện tại | Kết quả ngoại tuyến bị đảo hoặc ghi nhận hai lần | Định danh sự kiện, kiểm hiệu lực/thứ tự nghiệp vụ và giữ bằng chứng nguồn |
| Dùng COD kế hoạch làm tiền đã thu hoặc lấy đủ làm giao đủ | Báo cáo thiếu nộp giả, đóng sai đơn/vận đơn | Tách nhận giữ, POD, khoản thu và bảng kê; tổng hợp theo đúng phạm vi của mỗi loại |

## Bài thực hành

### Bài 1 — Tổng hợp đúng số việc và số lần đến

Tại 08:00 có U1: P10/vùng X, 2 kiện, 8 kg, 0,05 m³, khoảng 09:00–11:00, sẵn sàng 09:00; U2: cùng P10, khách khác, 3 kiện, 15 kg, 0,10 m³, khoảng 10:00–12:00, sẵn sàng 10:00. Hai khách cho phép nhận chung một lần đến, thời gian kiểm riêng là 6 và 7 phút, chuẩn bị điểm chung 4 phút. U3 ở P11/X có 1 kiện, 4 kg, 0,02 m³, khoảng 09:00–10:00 nhưng sẵn sàng 10:15. Có thêm bản gửi lại nguyên vẹn của U2.

Lập bảng đủ điều kiện/chờ xử lý, số yêu cầu duy nhất, số lần đến có thể gộp, lượng việc và khoảng thực hiện lần đến chung. Dịch vụ yêu cầu hoàn tất không muộn hơn giờ đóng, bao gồm mốc kết thúc; chưa có dữ liệu di chuyển.

### Bài 2 — Một nhu cầu linh hoạt xuất hiện ở hai khung

V1 có bốn kiện K1–K4, tổng 20 kg, được nhận trong 09:00–12:00. Bảng ứng viên hiển thị V1 ở khung S1 09:00–10:30 và S2 10:30–12:00. Phương án sau đó gán K1/K2 vào S1, K3/K4 vào S2; mỗi cặp 10 kg và khách cho nhận tách. Ngoài ra V2 có hai kiện/8 kg được gán S2. Sau lần đến S1, chỉ K1 được nhận thực tế; K2 chưa sẵn sàng.

Thiết kế hai bảng ứng viên và phân bổ, rồi báo cáo phần đã nhận/còn mở sau S1. Nêu dữ kiện cần thêm trước khi xếp K2 sang S2, không tự cộng nó vào cả hai khung.

### Bài 3 — Hủy khi kết quả lấy chưa về máy chủ

W1 có ba kiện K71–K73 đã được xếp sáng, COD dự kiến tương ứng 100.000/200.000/300.000 đồng. Lúc 09:50, nhân viên nhận giữ K71/K72 có biên bản đúng phạm vi, K73 chưa sẵn sàng; thiết bị mất mạng. Lúc 10:00 khách yêu cầu hủy cả W1, máy chủ chưa thấy kết quả lấy. Lúc 10:20, kết quả nhận đồng bộ và bị gửi lại; K73 vẫn ở khách. Giả định yêu cầu hủy chưa được phê duyệt; hàng đã nhận chỉ được đổi hướng theo quyết định có thẩm quyền. Ở một mốc sau, K71 đã giao có POD và thu 100.000 đồng, quỹ nhận nộp 95.000 đồng.

Lập bảng tình trạng từng kiện ở 10:00 theo dữ liệu đã biết và ở 10:20 sau xác minh. Chỉ rõ việc cần làm cho đề nghị hủy, phần nhu cầu lấy còn mở và phần tiền không được kết luận từ COD dự kiến.

### Bài 4 — Đổi vùng khi kết quả nhận từng phần chưa về

Tại 11:00, bản phân bổ đã được chấp thuận theo vùng V4 ghi T1 của khách A và T2 của khách B cùng điểm P20/vùng A, cùng khoảng bàn giao 13:00–14:00. T1 gồm K81: 4 kg và K82: 6 kg; T2 gồm K91: 5 kg. Tất cả ban đầu được báo sẵn sàng 13:00; được phép nhận tách, nhưng chứng từ từng khách riêng. Một lần đến chung có 4 phút chuẩn bị, thời gian kiểm riêng T1 là 5 phút và T2 là 3 phút; dịch vụ yêu cầu nhận xong không muộn hơn 14:00, bao gồm mốc kết thúc.

Nhân viên nhận K81 tại 13:05 bằng chứng hợp lệ nhưng thiết bị mất mạng; K82 chưa sẵn sàng, K91 chưa bàn giao. Bản vùng V5 hiệu lực từ 13:00 chuyển P20 sang vùng B cho quyết định điều phối mới; chính sách yêu cầu rà lại và ghi quyết định, không tự hủy phân công đã chấp thuận. Tại 13:10 máy chủ chưa có kết quả LK81; đề nghị chuyển cả ba kiện sang nhân viên vùng B vẫn chưa được duyệt. Tại 13:20 bằng chứng nhận K81 được xác minh và bản truyền lại đến cùng lúc. Khách A báo K82 chỉ sẵn sàng 14:15, chưa có khung mới được chấp thuận. K91 vẫn sẵn sàng trong 13:00–14:00; nếu phải đến riêng, cần 4 phút chuẩn bị + 3 phút kiểm. Chưa có dữ liệu di chuyển hay xác nhận thu hồi công việc cũ.

Lập bảng quyết định tại 13:10 và 13:20; tính số kiện/kg đã nhận và còn mở sau xác minh. Nêu phần nào cần xin khung mới, phần nào có thể là ứng viên phục vụ trước 14:00, mốc bắt đầu muộn nhất theo thời gian tại điểm và điều kiện còn thiếu trước khi giao nhân viên mới. Viết hai tiêu chí nghiệm thu chống nhận lại và chống sửa lịch sử vùng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** bảng kết quả phải tách đủ điều kiện khỏi tổng nhu cầu, vì bản gửi lại U2 không tạo ý định lấy mới.

   | Nhóm | Yêu cầu duy nhất | Lần đến được đề xuất | Kiện/kg/m³ | Quyết định |
   |---|---:|---:|---|---|
   | U1 + U2 | 2 | 1 | 5 / 23 / 0,15 | Đủ điều kiện thời gian để xét phương án chung |
   | U3 | 1 | Chưa xếp | 1 / 4 / 0,02 | Chờ khách đổi khoảng hoặc thay giờ sẵn sàng |
   | Tổng nhu cầu duy nhất | 3 | Chưa chốt toàn bộ | 6 / 27 / 0,17 | Không coi toàn bộ là tải đã phân bổ |

   Chuẩn bị 4 + kiểm 6 + kiểm 7 = **17 phút**, nên khoảng bắt đầu lần đến chung là **10:00–10:43**, hoàn tất không muộn hơn 11:00. U3 sẵn sàng 10:15 sau giờ đóng 10:00 nên chưa khả thi. Chưa có đường đi và năng lực nên không kết luận một xe/người đủ; việc đủ khoảng tại điểm mới là một điều kiện.

2. **Bài 2:** hai bảng phục vụ hai câu hỏi khác nhau; chỉ bảng phân bổ bảo toàn lượng duy nhất theo phần hàng.

   | Loại bảng | S1 | S2 | Cách đọc tổng |
   |---|---|---|---|
   | Ứng viên của V1 | K1–K4, 4 kiện/20 kg | K1–K4, 4 kiện/20 kg | Chồng lấp, vẫn là 4 kiện/20 kg, không cộng hai cột |
   | Phân bổ ban đầu | V1: K1/K2, 2 kiện/10 kg | V1: K3/K4, 2 kiện/10 kg; V2: 2 kiện/8 kg | 6 kiện/28 kg, mỗi phần hàng xuất hiện một lần |
   | Sau S1 | K1 đã nhận; K2 chưa nhận | K3/K4 và V2 chưa được báo nhận | 1 kiện đã nhận, 5 kiện còn mở trong phạm vi hai yêu cầu |

   Chỉ biết K1/K2 cùng 10 kg nên **chưa tính được kg thực nhận của K1** hoặc kg riêng K2; không chia đều. Muốn chuyển K2 cần biết giờ sẵn sàng mới, quyền nhận tách, khả năng S2 và bằng chứng chấp nhận chỉ dẫn. Khi đã được duyệt, lưu bản phân bổ thay thế cho K2, không thêm K1 hoặc để K2 đồng thời hiệu lực ở hai khung.

3. **Bài 3:** phải giữ mốc biết dữ liệu và mốc sự việc riêng để không hủy nhầm phần hãng đã nhận.

   | Mốc nhìn | K71/K72 | K73 | Việc hủy và nhu cầu lấy |
   |---|---|---|---|
   | 10:00, theo dữ liệu máy chủ đã biết | Kết quả hiện trường chưa rõ, không kết luận chưa nhận | Chưa có căn cứ nhận giữ; không tự kết luận việc hủy đã xong | Đề nghị chờ phê duyệt; xác minh hiện trường, không cấp lịch thay cho cả ba |
   | 10:20, sau xác minh | Đã nhận tại 09:50, đúng hai kiện | Chưa nhận, vẫn ở khách | Xử lý chỉ dẫn với hai kiện đã nhận theo thẩm quyền; K73 còn nhu cầu chờ quyết định hủy/lịch, chưa tự có lịch mới |

   Bản gửi lại không làm lượng nhận từ hai lên bốn. Việc chặn/đổi nhiệm vụ phải có người nhận chỉ dẫn; không sửa hai kiện thành chưa lấy để thuận tiện hủy. Tại mốc sau, POD và khoản thu của K71 chứng minh **100.000 đồng thực thu**, nộp **95.000 đồng**, chênh **5.000 đồng**. COD 500.000 đồng của K72/K73 chưa thu không phải tiền đã thu thất thoát; lấy đủ, giao đủ và nộp đủ là các kết luận độc lập.

4. **Bài 4:** chuyển vùng là thay căn cứ điều phối, không phải một lần bàn giao hàng cho nhân viên khác.

   | Mốc | K81 | K82 | K91 | Quyết định nguồn lực |
   |---|---|---|---|---|
   | 13:10 | Kết quả LK81 chưa rõ theo máy chủ | Chưa đủ căn cứ kết luận trạng thái hiện trường từ dữ liệu máy chủ | Tương tự, cần xác minh thay vì cấp lại toàn bộ | Giữ đề nghị chuyển ba kiện chờ duyệt; không coi V5 đã tự thu hồi nhiệm vụ cũ |
   | 13:20 | Đã nhận có hiệu lực tại 13:05; chỉ một lần nhận 4 kg | Chưa nhận 6 kg; sẵn sàng 14:15 nên ngoài khoảng cũ | Chưa nhận 5 kg, còn ứng viên trong khoảng 13:00–14:00 | Chỉ xét phần chưa nhận, xác minh năng lực và chỉ dẫn cũ trước phân công thay |

   Sau xác minh: **1 kiện/4 kg đã nhận**, **2 kiện/11 kg còn mở**, tổng giữ nguyên **3 kiện/15 kg**. K82 phải xin khoảng mới và kiểm khả năng, không tự xếp vào lịch sau 14:15. K91 cần 7 phút tại điểm, nên bắt đầu muộn nhất **13:53** nếu hoàn tất đúng 14:00; tại 13:20 chưa thể khẳng định phục vụ được vì thiếu thời gian di chuyển, nguồn lực và xác nhận không có công việc chồng lấp. Phương án mới dùng căn cứ vùng V5 khi phù hợp, vẫn lưu V4 của phân bổ 11:00 và quyết định rà lại.

   Hai tiêu chí nghiệm thu: (a) gửi lại bằng chứng LK81 không thêm nhận K81 hoặc đưa K81 vào việc lấy mới; (b) áp dụng V5 không sửa vùng của phân bổ 11:00, bằng chứng 13:05 hoặc tự xác nhận nhân viên B đang giữ ba kiện. Cần truy được bản vùng và quyết định thực sự đã dùng ở từng mốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai khách cùng điểm lấy có thể có một lần đến nhưng vẫn cần hai hồ sơ nhận hàng?
2. Một yêu cầu xuất hiện trong hai khung ứng viên có nghĩa nhu cầu đã tăng gấp đôi không?
3. Khi thiếu m³, có được ghi 0 nếu đã biết số kiện và kg không?
4. Nếu cần 12 phút kiểm nhận, điểm đóng 11:00 và phải hoàn tất không muộn hơn giờ đóng, bắt đầu 10:50 có khả thi không?
5. Kết quả nhận ngoại tuyến được xác minh sau bản phân công cũ thì bản nào được dùng để tính phần còn phải lấy?
6. Đã lấy đủ kiện có đủ căn cứ kết luận vận đơn đã giao và COD đã đối soát không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Một lần đến không gộp danh tính người gửi.** Có thể dùng chung thao tác tiếp cận khi khoảng và điều kiện tương thích, nhưng quyền bàn giao, phạm vi kiện, chứng từ và nghĩa vụ tiền của hai khách vẫn riêng để truy trách nhiệm.
2. **Không.** Tập ứng viên cho biết khả năng lựa chọn và có thể chồng lấp; chỉ phần hàng được phân bổ hiệu lực đúng một lần mới dùng để cộng tải chắc chắn giữa các khung.
3. **Không.** Chưa biết khác với không có thể tích; phải giữ dữ liệu thiếu và người xử lý, không để phương án lọt cổng tải vì số 0 giả. Ước tính chỉ dùng khi công khai và được chấp thuận cùng cổng kiểm lại.
4. **Không.** Bắt đầu 10:50 sẽ hoàn tất 11:02. Theo quy tắc giả định đã nêu, mốc bắt đầu muộn nhất là 10:48; còn phải xét di chuyển và điều kiện thực hiện khác.
5. **Dùng kết quả nhận đã được xác minh đúng phạm vi**, giữ thời điểm xảy ra và tiếp nhận riêng. Phân công cũ là lịch sử công việc, không được kéo kiện đã nhận về chưa lấy; bản truyền lại cùng kết quả không làm tăng lượng nhận.
6. **Không.** Bằng chứng lấy xác nhận nhận giữ tại đầu nguồn. Kết quả giao cần POD/phạm vi lần giao tương ứng, còn thu và nộp COD cần giao dịch cùng bảng kê riêng; không đóng các nghĩa vụ đó từ kế hoạch hoặc biên bản lấy.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhu cầu có mã ý định, khách, phiên bản và phạm vi hàng; bản gửi lại không tạo đầu việc mới.
- [ ] Điểm lấy/cổng và vùng được xác minh, có bản vùng hiệu lực; trường hợp chưa rõ có người xử lý.
- [ ] Khoảng khả thi xét giờ sẵn sàng, lịch mở/đóng, ý nghĩa mốc biên và đủ phút thao tác.
- [ ] Gộp lần đến chỉ khi điều kiện tương thích, vẫn giữ chứng từ và quyền bàn giao của từng khách.
- [ ] Bảng ứng viên ghi rõ chồng lấp; mỗi phần hàng chỉ có một phân bổ đang hiệu lực khi cộng tải.
- [ ] Tổng kiện, kg, m³ và phút cùng phạm vi/đơn vị; đại lượng chưa biết không được chuyển thành 0.
- [ ] Bằng chứng nhận tách chỉ ra kiện đã nhận, kiện còn ở người gửi và phần nhu cầu chờ quyết định tiếp.
- [ ] Đổi vùng/lịch/hủy khi ngoại tuyến không tự thu hồi công việc cũ; có xác minh, người duyệt và dấu vết chỉ dẫn.
- [ ] Gửi lại hoặc đến sai thứ tự không nhận hai lần, không đảo kết quả đã xác minh; báo cáo nêu mốc dữ liệu.
- [ ] Kết quả lấy, POD, thực thu và thực nộp COD đối chiếu riêng, chênh lệch có chủ thể xử lý.

## 9. Ghi nhớ khi bàn giao đầu vào cho điều phối

Đầu ra của xác định nhu cầu không phải một danh sách địa chỉ để chạy cho hết. Đó là bộ yêu cầu/phần hàng có danh tính, khu vực có căn cứ, khoảng khả thi, độ lớn việc, phiên bản và trạng thái có thể giải thích. Bảng tổng hợp phải dẫn xuống dữ liệu nguồn và đồng thời chỉ ra phần chưa đủ điều kiện, thay vì giấu nó bên ngoài kế hoạch.

Năm câu hỏi nên luôn trả lời được là: **lấy phần hàng nào; tại điểm nào; trong khoảng nào; dựa trên căn cứ nào; và phần nào đang chờ ai xử lý**. Sau khi ra hiện trường, đối chiếu bằng chứng nhận từng kiện để xác định nhu cầu còn lại. Không dùng số bản tin, số nhãn hoặc số lần đến để thay cho hàng thực nhận, và không đóng nghĩa vụ giao/COD chỉ vì đã lấy xong.

## Tài liệu tham khảo

- [UPS Việt Nam: Schedule a Parcel Collection](https://wwwapps.ups.com/apps/pickup/request?loc=en_VN): đối chiếu các nhóm dữ liệu điểm lấy, số kiện và khoảng sẵn sàng/lấy muộn nhất trên một dịch vụ cụ thể; điều kiện thực tế cần được kiểm theo ngày và dịch vụ, không lấy làm chính sách chung của tình huống.
- [DHL Việt Nam: Chuẩn bị gửi hàng trên MyDHL+](https://www.dhl.com/discover/vi-vn/starter-hub/prepare-shipment-on-mydhl): tham khảo quan hệ giữa tạo lô gửi, đề nghị ngày/giờ nhận và sắp xếp lấy tại đầu gửi; không dùng thời gian đề nghị làm bằng chứng đã được phục vụ.
- [GS1: EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra các khái niệm đối tượng, địa điểm sự kiện, địa điểm nghiệp vụ và mốc ghi nhận để phân tích dữ liệu nhận giữ; sơ đồ và quy tắc điều phối trong bài là mô hình học tập riêng.
