# Cân đo sau đóng gói và cập nhật thông tin kiện

> **Trọng tâm:** Chọn đúng bộ số đo của đúng kiện và phiên bản đóng gói để quyết định điều kiện dịch vụ, cập nhật nhãn và kiểm soát bàn giao. **Nguyên tắc cốt lõi:** Giữ nguyên bằng chứng đo gốc và chỉ thay bộ có hiệu lực sau kiểm tra, phê duyệt; cân đo không tự chứng minh kiện đã được bàn giao, giao thành công hay thu đủ COD.

## Mục tiêu học tập

- Xác định đối tượng cần cân đo và phân biệt số khai báo, số đo quan sát, số được duyệt và số dùng tính cước.
- Đặc tả quy tắc đơn vị, làm tròn, đo lại, kiểm tra chênh lệch và thẩm quyền xác nhận.
- Giữ thông tin kiện, nhãn, vận đơn và bảng kê cùng phiên bản trước khi bàn giao.
- Xử lý bản tin trùng, mất kết nối, cập nhật sai thứ tự và số đo đến sau khi đã đóng gói lại.
- Viết tiêu chí nghiệm thu dựa trên nhật ký quét mã, bằng chứng cân đo, bằng chứng giao hàng và bảng kê COD, không suy diễn trạng thái từ một lần cập nhật số đo.

## 1. Bối cảnh và phạm vi nghiệp vụ

Cân đo sau đóng gói không chỉ để điền ba kích thước và một con số khối lượng. Kết quả phải mô tả **đúng kiện vật lý, ở đúng phiên bản đóng gói**, đủ tin cậy để quyết định kiện có được nhận vào dịch vụ, phát hành nhãn, đưa lên bảng kê và bàn giao hay không. Khi có tranh chấp cước hoặc thiếu hàng, phải truy lại được ai đã đo, đo ở đâu, trước hay sau lần đóng gói lại nào, và bên nào đang sử dụng bộ số liệu nào.

Phạm vi là hàng hóa thông thường trong kho và mạng lưới giao nhận. Các con số ngưỡng, hệ số và cách tính trong tình huống dưới đây là **quy ước giả định để học**, không phải biểu cước hay điều kiện dịch vụ của một hãng cụ thể.

## 2. Đo cho đối tượng nào?

### 2.1. Bốn đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong bài | Quan hệ với việc cân đo |
|---|---|---|
| Đơn hàng | Cam kết xử lý các mặt hàng và số lượng khách đặt | Có thể chia thành nhiều kiện; tổng khối lượng đơn không thay thế số đo từng kiện |
| Kiện hàng | Đơn vị vật lý đã đóng gói, có mã để quét và theo dõi | Là đối tượng trực tiếp được cân, đo và gắn phiên bản đóng gói |
| Vận đơn | Hồ sơ vận chuyển liên kết với một hoặc nhiều kiện theo mô hình đã thỏa thuận | Nhận dữ liệu kiện để khai báo, chọn dịch vụ, tính cước; không đồng nghĩa một kiện |
| Lần giao | Một lần thực hiện giao nhận ở chặng cuối | Không phát sinh chỉ vì cân lại; một kiện có thể có nhiều lần giao |

Nếu đơn `DH-246` có ba kiện thì thao tác cân kiện thứ hai không được cập nhật cả ba. Nếu doanh nghiệp dùng một mã vận đơn chung cho nhiều kiện, màn hình vẫn cần chỉ rõ mã kiện con. Nếu đối tác dùng mỗi kiện một vận đơn, phải lưu quan hệ ánh xạ tương ứng. Không suy ra quan hệ chỉ bằng cách tách chuỗi mã.

### 2.2. Cần gắn với phiên bản đóng gói

Kiện `K02` ở phiên bản `v1` có thể được thay thùng, bổ sung chèn lót hoặc thu gọn thành phiên bản `v2`. Cùng mã kiện không có nghĩa số đo của `v1` còn hợp lệ cho `v2`.

Bộ nhận diện nghiệp vụ tối thiểu cho kết quả đo là:

```text
Mã kiện + Phiên bản đóng gói + Mã lần đo
K02     + v2                + M04
```

Trong tình huống của bài, thay bao bì nhưng không thay thành phần hàng được giữ mã kiện và tăng phiên bản. Nếu tách một kiện thành hai kiện hoặc gộp nhiều kiện, phải tạo quan hệ kiện trước–sau theo quy tắc quản lý mã của doanh nghiệp. Không được dùng tăng phiên bản để che việc thay đổi số kiện hoặc làm mất dấu hàng bên trong.

**Điểm phải hỏi rõ khi phân tích:** hành động nào làm mất hiệu lực số đo cũ? Ví dụ thay thùng, thêm vật liệu bảo vệ, thêm hoặc bớt mặt hàng, mở kiện rồi đóng lại. Quy tắc có thể yêu cầu đo lại toàn bộ hoặc một phần, nhưng phải xác định rõ trường hợp, bằng chứng và người chịu trách nhiệm. Trong bài, mọi thay đổi cấu hình đóng gói đều yêu cầu bộ cân đo mới trước bàn giao.

## 3. Phân biệt các loại số liệu

### 3.1. Không dùng một trường “khối lượng” cho mọi mục đích

| Loại số liệu | Ví dụ | Cách sử dụng và giới hạn |
|---|---|---|
| Khối lượng hàng thuần | Tổng khối lượng hàng bên trong, chưa bao bì | Phục vụ kiểm soát hàng; không tự động là khối lượng kiện sau đóng gói |
| Khối lượng bao bì | Thùng, túi, vật liệu chèn lót và thành phần bao gói | Chỉ cộng khi đã có cơ sở đo hoặc quy ước phù hợp; không trừ khỏi cân tổng nếu chưa có căn cứ |
| Khối lượng cả bì quan sát | Cân trực tiếp kiện đã hoàn tất đóng gói | Là số đo hiện trường; còn cần kiểm tra và duyệt trước khi có hiệu lực |
| Khối lượng khai báo | Số người gửi hoặc kế hoạch cung cấp | Giữ nguồn và thời điểm; dùng đối chiếu, không giả làm kết quả cân thực tế |
| Khối lượng quy đổi thể tích | Kết quả từ kích thước ngoài và hệ số của dịch vụ | Là đại lượng phục vụ tính cước, không phải khối lượng vật lý |
| Khối lượng tính cước | Kết quả chọn và làm tròn theo quy tắc dịch vụ | Phải truy về số đo và phiên bản quy tắc; không ghi đè khối lượng cả bì |

Một kiện quan sát được `3,25 kg` có thể có khối lượng quy đổi `7,875 kg` và khối lượng tính cước `8,0 kg`. Ba số này không mâu thuẫn vì trả lời ba câu hỏi khác nhau. Nếu báo cáo “khối lượng thực tế vận chuyển” lấy `8,0 kg`, bộ phận vận hành sẽ hiểu sai tải vật lý.

### 3.2. Bốn lớp trạng thái của dữ liệu

1. **Khai báo/dự kiến:** có trước khi kiện được đo thực tế.
2. **Quan sát:** số đo gốc, gắn người, thiết bị, thời điểm, đơn vị và bằng chứng.
3. **Được duyệt có hiệu lực:** bộ số đo được phép dùng cho phiên bản đóng gói hiện hành.
4. **Đã truyền và được bên nhận xác nhận:** bản chụp thông tin mà đối tác đã tiếp nhận theo cơ chế tích hợp hoặc chứng từ đã thỏa thuận.

Lớp thứ ba không tự chứng minh lớp thứ tư. Màn hình kho đã hiện kích thước mới nhưng đối tác còn giữ kích thước cũ thì hồ sơ chưa thống nhất. Ngược lại, xác nhận kỹ thuật “đã nhận bản tin” chưa chắc là xác nhận nghiệp vụ “đã chấp nhận sửa kiện”; cần mô tả chính xác ý nghĩa phản hồi.

## 4. Quy tắc cân đo cần chốt với vận hành

### 4.1. Cân đo trạng thái đã đóng gói hoàn chỉnh

Trước khi đo, người thao tác quét mã kiện, kiểm tra đúng phiên bản và xác nhận bao gói đã hoàn tất theo quy trình kho. Phải tránh cân một phần hàng rời rồi gắn kết quả cho kiện đã thêm thùng, hoặc đo thùng chưa đóng nắp trong khi nhãn được in cho hình dạng cuối cùng.

Với kích thước, cần quy định cách nhận diện dài, rộng, cao; đo ở bề mặt nào; xử lý phần phồng hoặc phần nhô ra ra sao; và có cần ảnh ghi nhận hay không. Ví dụ, hướng dẫn UPS mô tả việc lấy kích thước theo các điểm ngoài cùng của kiện. Đây là tham chiếu cho cách xác định biên ngoài; khi vận hành thực tế vẫn phải dùng hướng dẫn đúng dịch vụ và loại bao gói đã chọn. [Nguồn: UPS, Shipping Dimensions and Weight](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight).

Không mặc định hộp có thông số in `40 × 30 × 20 cm` thì kiện hoàn tất cũng bằng đúng số đó. Kích thước danh mục bao bì là dữ liệu dự kiến; kết quả quan sát phải có nguồn riêng.

### 4.2. Chuẩn hóa đơn vị nhưng giữ số gốc

Nên tách ít nhất ba bước:

```text
Số gốc và đơn vị gốc
        ↓ Chuẩn hóa đơn vị
Số đo chuẩn để kiểm tra, so sánh
        ↓ Áp dụng quy tắc dịch vụ
Số dùng tính cước và kiểm tra điều kiện nhận
```

Ví dụ `3 250 g` chuẩn hóa thành `3,25 kg`; `450 mm` thành `45 cm`. Lưu cả số gốc và đơn vị tránh việc người xử lý sau không biết `450` là mm hay cm. Không tự sửa đơn vị chỉ vì số “trông quá lớn”. Nếu thiếu đơn vị, đưa vào hàng chờ xử lý thay vì đoán.

Cần thống nhất dấu thập phân khi nhập, khả năng nhận biết giá trị `3,25`, giá trị rỗng khác `0`, và không cho số âm. Độ phân giải hiển thị của cân không tự xác định độ chính xác nghiệp vụ. Bộ phận phụ trách thiết bị cung cấp tình trạng sử dụng và các kiểm tra cần thiết; BA chuyển chúng thành điều kiện được phép ghi nhận, cảnh báo và luồng xử lý, không tự đặt chu kỳ kiểm định hay ngưỡng kỹ thuật cho thiết bị.

### 4.3. Quy tắc giả định dùng xuyên suốt bài

Kho `WH-A` sử dụng dịch vụ `S10` cho hàng thông thường. Bài học giả định:

| Nội dung | Quy tắc áp dụng trong tình huống |
|---|---|
| Dữ liệu gốc | Khối lượng cả bì theo kg; kích thước ngoài theo cm |
| Kích thước dùng tính cước | Làm tròn lên từng cạnh tới cm nguyên trước khi tính thể tích |
| Hệ số quy đổi | `5 000 cm³/kg`, chỉ dùng cho dịch vụ giả định `S10` |
| Chọn khối lượng | Lấy lớn hơn giữa cả bì quan sát đã duyệt và khối lượng quy đổi |
| Bước làm tròn khối lượng tính cước | Làm tròn lên tới bội số `0,5 kg` sau bước chọn |
| Điều kiện nhận theo khối lượng | Khối lượng tính cước không quá `10,0 kg/kiện` |
| Điều kiện cạnh | Mỗi cạnh dùng tính cước không quá `60 cm` |
| Điều kiện khác | Giả định hàng và tuyến đã đủ điều kiện; không phát sinh phụ phí khác |
| Đóng gói lại | Tăng phiên bản và hủy hiệu lực bộ đo cũ đối với việc xuất kho |
| Bàn giao | Cần số đo hiện hành được duyệt, nhãn/bảng kê khớp và đối tác chấp nhận phiên bản cần dùng |

Với `D`, `R`, `C` là ba cạnh sau làm tròn lên, đơn vị cm:

```text
Khối lượng quy đổi (kg) = D × R × C / 5 000
Cơ sở tính cước (kg)    = max(khối lượng cả bì đã duyệt, khối lượng quy đổi)
Khối lượng tính cước    = ceil(cơ sở tính cước / 0,5) × 0,5
```

Không làm tròn khối lượng quy đổi xuống trước khi so sánh. Không cộng thể tích toàn đơn rồi làm tròn như thể chỉ có một kiện, vì quy tắc của tình huống áp dụng **từng kiện**. Khi thay dịch vụ, phải tính lại từ số đo gốc với phiên bản quy tắc mới, không lấy khối lượng tính cước cũ làm đầu vào cho công thức mới.

### 4.4. Chênh lệch không phải lúc nào cũng là lỗi

Nên đối chiếu các đại lượng cùng bản chất và cùng đơn vị. So khối lượng khai báo cả bì với cả bì đo được có thể phục vụ phát hiện chênh lệch. So khối lượng hàng thuần với khối lượng quy đổi để kết luận “thiếu hàng” là sai.

Nếu cần ngưỡng kiểm tra, đặc tả phải nói rõ đó là chênh lệch tuyệt đối, tương đối, hay kết hợp; mẫu số của tỷ lệ là số nào; và xử lý số gốc bằng không ra sao. Ngưỡng cảnh báo chỉ đưa kiện sang chờ xác minh, không đủ để kết luận mất hàng hoặc quy trách nhiệm.

Ví dụ quy tắc nội bộ giả định: khi hai lần cân độc lập của **cùng phiên bản** lệch hơn `0,10 kg`, giữ kiện chờ giám sát kiểm tra. Không tự lấy trung bình, lấy số thấp hơn để giảm cước, hoặc lấy bản tin tới sau cùng. Người kiểm tra cần xác nhận đúng kiện, tình trạng bao gói và bối cảnh đo trước khi chọn kết quả có hiệu lực.

## 5. Luồng nghiệp vụ và các điểm giữ kiện

```mermaid
flowchart TD
    A[Hoàn tất đóng gói và quét mã kiện] --> B[Kiểm tra đúng kiện và phiên bản]
    B --> C[Ghi nhận bộ cân đo và bằng chứng]
    C --> D{Dữ liệu hợp lệ và đủ tin cậy?}
    D -- Không --> E[Giữ kiện để xác minh hoặc đo lại]
    E --> C
    D -- Có --> F[Duyệt bộ số đo hiện hành]
    F --> G{Đủ điều kiện dịch vụ?}
    G -- Không --> H[Chờ quyết định đổi dịch vụ hoặc đóng gói lại]
    H -- Đóng gói lại --> A
    H -- Đổi dịch vụ --> G
    G -- Có --> I[Cập nhật nhãn, hồ sơ vận chuyển và bảng kê]
    I --> J{Phiên bản cần dùng đã được xác nhận?}
    J -- Chưa --> K[Chờ phản hồi và giữ bàn giao theo quy tắc]
    K --> J
    J -- Rồi --> L[Cho phép quét bàn giao thực tế]
```

Sơ đồ không có nhánh từ “cân đo xong” thẳng sang “đã giao”. Sự kiện bàn giao là bằng chứng chuyển trách nhiệm vật lý, còn cân đo là bằng chứng về đặc tính kiện. Hai loại sự kiện có thể cùng một trạm thao tác nhưng không được thay thế nhau.

### 5.1. Phân công trách nhiệm theo quyết định

| Vai trò | Trách nhiệm chính | Không tự động được phép |
|---|---|---|
| Nhân viên đóng gói/cân đo | Nhận diện kiện, ghi số đo, đính kèm bằng chứng, báo bất thường | Xóa lịch sử, bỏ giữ kiện ngoài quyền hạn |
| Giám sát kho | Xử lý chênh lệch, duyệt ngoại lệ trong phạm vi được giao, xác nhận đo lại | Tự sửa chứng từ đối tác đã chốt mà không theo luồng điều chỉnh |
| Điều phối vận chuyển | Chọn dịch vụ hợp lệ, xử lý nhãn và bảng kê, theo dõi phản hồi | Xem việc gửi dữ liệu thành công là bàn giao vật lý |
| Bộ phận đối soát | Kiểm tra cước đo lại của đối tác và chứng từ liên quan | Sửa số tiền COD đã thu chỉ vì điều chỉnh khối lượng |
| Bên nhận vận chuyển | Xác nhận tiếp nhận dữ liệu và hàng theo thỏa thuận | Được coi là đã nhận kiện chỉ vì có phản hồi cập nhật dữ liệu |

Doanh nghiệp phải quy định rõ trường hợp một người được kiêm nhiệm nhiều vai trò và trường hợp cần người duyệt độc lập. Không đưa mọi thay đổi vào một nút “sửa kiện” chung không có lý do hoặc dấu vết.

### 5.2. Kiện đã bàn giao nhưng phát hiện sai số

Không cho người dùng sửa trực tiếp lịch sử như thể số mới đã đúng từ đầu. Cần mở yêu cầu điều chỉnh có liên kết:

- Kiện và phiên bản đã bàn giao; bản chụp số đo trên bảng kê lúc bàn giao.
- Nguồn phát hiện: đo lại tại trạm, đối tác báo lại, hay nhập nhầm được xác minh.
- Số cũ, số đề xuất, chứng cứ, người đề nghị và người chấp thuận.
- Phạm vi thay đổi: thông tin vận hành, cước dự kiến, cước được chốt, chứng từ cần điều chỉnh.
- Kết quả phản hồi của đối tác và trạng thái tranh chấp nếu chưa thống nhất.

Kết quả đo lại của đối tác có thể là cơ sở xem xét cước theo hợp đồng nhưng không được tự viết lại số quan sát tại kho gửi. Cần phân biệt “đối tác đo được” với “doanh nghiệp đã chấp nhận làm căn cứ quyết toán”.

## 6. Dữ liệu và nhật ký cần truy vết

### 6.1. Hồ sơ một lần đo

Bảng dưới đây là mô hình nghiệp vụ minh họa, không bắt buộc triển khai theo một định dạng kỹ thuật cụ thể.

| Nhóm | Thuộc tính cần có | Câu hỏi vận hành được trả lời |
|---|---|---|
| Nhận diện | Mã lần đo, mã kiện, phiên bản đóng gói, liên kết lần đo trước nếu có | Số này thuộc kiện và cấu hình bao gói nào? |
| Quan hệ | Mã đơn, mã vận đơn hoặc liên kết vận đơn–kiện | Có ảnh hưởng những hồ sơ vận chuyển nào? |
| Số gốc | Cả bì, dài, rộng, cao, đơn vị của từng đại lượng | Người hoặc thiết bị đã thực sự ghi gì? |
| Bối cảnh | Trạm đo, thiết bị, người thao tác, phương pháp, bằng chứng | Có thể kiểm tra lại ở đâu và với ai? |
| Thời gian | Thời điểm xảy ra, thời điểm hệ thống nhận, múi giờ, thời điểm duyệt | Đo khi nào, tới hệ thống khi nào, có hiệu lực từ lúc nào? |
| Kiểm tra | Kết quả hợp lệ, cờ chênh lệch, lý do giữ, người xử lý | Vì sao được dùng hoặc không được dùng? |
| Hiệu lực | Bộ đo hiện hành, bị thay thế, bị bác, hoặc chỉ lưu lịch sử | Số nào đang điều khiển quyết định xuất kho? |
| Tính cước | Số đã chuẩn hóa, hệ số, cách làm tròn, phiên bản quy tắc, kết quả | Tái lập được kết quả tính bằng dữ liệu nào? |
| Đồng bộ | Phiên bản bản chụp gửi đi, trạng thái phản hồi, mã tham chiếu | Đối tác đang chấp nhận phiên bản nào? |

Nếu có ảnh, quyền xem và thời hạn lưu cần phù hợp mục đích kiểm chứng; tránh chụp thừa thông tin cá nhân. Bằng chứng phải liên kết được với mã kiện và lần đo, thay vì một thư mục ảnh không biết thuộc thao tác nào.

### 6.2. Thời điểm xảy ra khác thời điểm nhận

Một máy đo mất mạng có thể ghi kết quả lúc `08:06`, nhưng hệ thống chỉ nhận lúc `08:22`. Cả hai thời điểm đều có ý nghĩa. Phân biệt thời gian sự kiện với thời gian ghi nhận cũng là nguyên tắc có trong mô hình sự kiện EPCIS của GS1. Bài học vận dụng nguyên tắc này để phân tích luồng vận hành, không coi bộ trường minh họa ở đây là một thông điệp EPCIS hoàn chỉnh. [Nguồn: GS1, EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/2.0.1/).

Các quy tắc tiếp nhận cần làm rõ:

- Mã lần đo dùng để nhận diện truyền lại; gửi lại cùng mã và cùng nội dung không tạo lần đo độc lập.
- Cùng mã nhưng nội dung khác là xung đột cần điều tra, không im lặng ghi đè.
- Hai mã lần đo khác nhau vẫn có thể mô tả hai lần cân độc lập dù các giá trị giống nhau; không loại chỉ vì trùng số cân.
- Bản tin của phiên bản cũ được lưu để truy vết nhưng không làm số đo cũ có hiệu lực trở lại.
- Nếu thiết bị có thời gian đáng ngờ, không chỉ dựa vào đồng hồ thiết bị để chọn bản mới. Đưa vào xử lý theo phiên bản, chuỗi thao tác và bằng chứng liên quan.
- Lần đo mới cùng phiên bản chỉ thay bộ hiện hành sau khi đạt quy tắc kiểm tra và được duyệt; “đến sau” không đồng nghĩa “đúng hơn”.

### 6.3. Quét mã không đồng nghĩa một lần cân hợp lệ

Nhật ký nên phân biệt ít nhất: quét nhận diện tại bàn cân, ghi số đo, duyệt số đo, mở đóng gói lại, in nhãn, quét xuất kho và xác nhận bàn giao. Một lần quét mã trùng tại bàn cân không được tạo thêm kiện. Quét mã rồi mất kết nối trước khi lưu số đo cũng không được hiện “đã cân” chỉ vì có dòng quét trong nhật ký.

Màn hình thao tác nên trả lời được: “Kiện này đang thiếu số đo hay đang có số đo chờ duyệt?”, “Đang dùng v1 hay v2?”, “Đang bị giữ vì sai số, vì không đủ điều kiện dịch vụ, hay vì đối tác chưa chấp nhận bản cập nhật?”. Ba nguyên nhân giữ này có người xử lý và cách giải phóng khác nhau.

## 7. Sản phẩm mẫu: đặc tả cân đo ba kiện của đơn DH-246

### 7.1. Dữ kiện và quy ước

Đơn `DH-246` gồm hàng thông thường, được chia thành ba kiện. Mô hình giả định dùng một hồ sơ vận đơn nhiều kiện `VD-246`, trong đó từng kiện có mã riêng. Không gộp ba kiện thành một đối tượng cân đo.

| Kiện | Hàng đã phân bổ | Giá trị COD phân bổ |
|---|---|---:|
| K01 | 4 khăn, đơn giá 120.000 đồng | 480.000 đồng |
| K02 | 3 bộ sổ, đơn giá 150.000 đồng | 450.000 đồng |
| K03 | 2 hộp đựng đồ, đơn giá 180.000 đồng | 360.000 đồng |
| **Tổng** | **9 đơn vị hàng** | **1.290.000 đồng** |

Người gửi thanh toán cước vận chuyển riêng. COD trong tình huống chỉ là tiền hàng đã phân bổ theo kiện; không có giảm giá, thu trước, phí thu hộ hay bù trừ cước vào COD. Doanh nghiệp đã cho phép giao từng kiện và thu đúng COD của phần giao được. Chính sách này phải được xác nhận trước khi áp dụng, không mặc định cho mọi đơn nhiều kiện.

### 7.2. Cân đo lần đầu và phát hiện kiện không đủ điều kiện

Các cạnh đo dưới đây đã là cm nguyên nên không thay đổi ở bước làm tròn cạnh.

| Lần đo | Kiện/phiên bản | Cả bì (kg) | D × R × C (cm) | Thể tích (cm³) | Quy đổi (kg) | Tính cước (kg) | Kết luận với S10 |
|---|---|---:|---|---:|---:|---:|---|
| M01 | K01/v1 | 2,40 | 40 × 30 × 20 | 24.000 | 4,800 | 5,0 | Đạt điều kiện cân đo |
| M02 | K02/v1 | 3,10 | 50 × 40 × 30 | 60.000 | 12,000 | 12,0 | Giữ: vượt 10,0 kg tính cước |
| M03 | K03/v1 | 5,80 | 30 × 25 × 20 | 15.000 | 3,000 | 6,0 | Đạt điều kiện cân đo |

K02 không đủ điều kiện dù cả bì chỉ `3,10 kg`. Người phân tích phải chỉ rõ ngưỡng dịch vụ đang so với đại lượng nào. Không tự giảm số cân hoặc đổi hệ số cho kiện qua cổng xuất kho.

Giám sát chấp thuận đóng gói lại K02 với bao gói phù hợp đã được kho xác nhận. Hàng bên trong vẫn là ba bộ sổ; không chia lại hàng và không thay COD. Kiện chuyển sang `v2`, số đo `M02` không còn đủ điều kiện dùng cho việc xuất phiên bản mới.

| Lần đo mới | Kiện/phiên bản | Cả bì (kg) | D × R × C (cm) | Thể tích (cm³) | Quy đổi (kg) | Tính cước (kg) |
|---|---|---:|---|---:|---:|---:|
| M04 | K02/v2 | 3,25 | 45 × 35 × 25 | 39.375 | 7,875 | 8,0 |

Tính cho K02/v2:

```text
45 × 35 × 25 = 39 375 cm³
39 375 / 5 000 = 7,875 kg
max(3,25; 7,875) = 7,875 kg
ceil(7,875 / 0,5) × 0,5 = ceil(15,75) × 0,5 = 8,0 kg
```

Khối lượng cả bì tăng `0,15 kg` nhưng khối lượng tính cước giảm `4,0 kg` do thay đổi thể tích. Không kết luận sai chỉ vì hai đại lượng biến động ngược chiều. Việc chọn cách đóng gói phải vẫn đáp ứng yêu cầu bảo vệ hàng của kho; không thu gọn bằng cách bỏ qua yêu cầu bao gói.

Sau khi M04 được duyệt, tổng cả bì hiện hành của ba kiện là `11,45 kg`; tổng khối lượng tính cước từng kiện là `19,0 kg`. Đây là hai tổng khác nhau. Không dùng `11,45 kg` thay cho `19,0 kg` trên báo cáo cước của tình huống.

### 7.3. Nhật ký sự kiện có mất mạng và cập nhật sai thứ tự

Tất cả thời gian sau là giờ địa phương `UTC+07:00` của ngày giả định D. `M02` được trạm ghi nhận tại chỗ trước khi đường truyền phục hồi; nhật ký cục bộ được giám sát sử dụng khi xử lý giữ kiện.

| Xảy ra | Hệ thống trung tâm nhận | Sự kiện/bằng chứng | Cách diễn giải đúng |
|---|---|---|---|
| 08:05 | 08:05 | M01 cho K01/v1, đủ bằng chứng | Sau duyệt, K01 có bộ số đo hiện hành |
| 08:06 | 08:22 | M02 cho K02/v1 được lưu tại trạm khi mất mạng | Là số đo v1, không được dùng cho v2 khi tới muộn |
| 08:08 | 08:08 | M03 cho K03/v1 | Sau duyệt, K03 có bộ số đo hiện hành |
| 08:10 | 08:10 | Giám sát xác nhận mở đóng gói lại K02, tạo v2 | Giữ bàn giao K02; v1 chỉ còn giá trị lịch sử |
| 08:14 | 08:14 | M04 cho K02/v2, được duyệt theo quy trình | Bộ hiện hành của K02 là M04, tính cước 8,0 kg |
| 08:16 | 08:16 | Gửi bản cập nhật thông tin K02 phiên bản hồ sơ r2 | Đang chờ đối tác chấp nhận; chưa đủ điều kiện bàn giao |
| 08:20 | 08:20 | Truyền lại M04, cùng mã và nội dung | Xác nhận đã có; không thêm một lần cân hoặc một kiện |
| 08:22 | 08:22 | Bản tin M02 tới trung tâm | Lưu lịch sử v1; không hạ phiên bản hoặc thay M04 |
| 08:25 | 08:25 | Bảng kê BG-01 và quét bàn giao có K01, K03 | Bàn giao hai kiện; K02 vẫn ở kho |
| 08:30 | 08:30 | Đối tác chấp nhận bản thông tin K02/r2 | Gỡ điểm giữ dữ liệu nếu các điều kiện khác còn hợp lệ |
| 09:05 | 09:05 | Bảng kê BG-02 và xác nhận nhận K02 | K02 mới chuyển trách nhiệm vật lý theo lần bàn giao này |

Hồ sơ r2 là phiên bản thông tin gửi đối tác; `v2` là phiên bản đóng gói. Hai bộ số phiên bản không bắt buộc bằng nhau. Cần lưu liên kết rõ thay vì so sánh số thứ tự như cùng một thang đo.

Tại `08:25`, không thể đánh dấu “toàn bộ đơn đã bàn giao” chỉ vì hai kiện đã xuất. Chỉ tiêu có thể hiển thị `2/3 kiện đã bàn giao`, đồng thời giữ rõ K02 đang nằm ở kho nào và ai theo dõi phản hồi. Nếu hệ thống mất mạng không xác minh được bộ số đo hiện hành, tình huống này yêu cầu giữ kiện; không mặc nhiên cho xuất bằng bản in cũ.

### 7.4. Nhãn và bảng kê sau khi sửa kiện

Sau khi chuyển K02 sang v2:

1. Bộ số đo M04 được duyệt là căn cứ tạo bản thông tin mới.
2. Nhãn cũ không còn phù hợp với phiên bản được phép sử dụng phải được đánh dấu hết hiệu lực trong hệ thống và xử lý tại hiện trường theo quy trình kho.
3. Nếu in lại, nhật ký lưu lần in, phiên bản dữ liệu và người thực hiện. In lại không tạo thêm kiện hay vận đơn mới nếu quan hệ nghiệp vụ không đổi.
4. Bảng kê BG-02 phải chụp đúng K02/v2, M04, r2 và kết quả tính cước tương ứng tại thời điểm chốt.
5. Tại bàn giao, quét đúng mã và kiểm tra nhãn đang dùng. Nếu phát hiện hai nhãn có thể gây nhầm nhận diện, đưa kiện về xử lý thay vì để trạm sau tự đoán.

Không sửa âm thầm bảng kê BG-01 để thêm K02 vào chuyến đã rời kho. Nếu cần điều chỉnh chứng từ đã chốt, tạo chứng từ hoặc phiên bản điều chỉnh có liên kết và người xác nhận.

### 7.5. Giao một phần, POD trùng và lệch COD

Ngày D+1, K01 và K03 được giao thành công; K02 có lần giao đầu chưa thành công vì người nhận vắng mặt. Giả định POD hợp lệ phải chỉ rõ mã kiện, mã lần giao, phần hàng thực giao, thời điểm và bằng chứng người nhận theo quy trình đã thống nhất.

| Kiện | Bằng chứng nhận được | Kết quả vận hành | COD theo phần đã giao |
|---|---|---|---:|
| K01 | POD-01, lần giao A01, giao đủ 4 khăn | Giao thành công | 480.000 đồng |
| K03 | POD-03, lần giao A03, giao đủ 2 hộp | Giao thành công | 360.000 đồng |
| K03 | POD-03 được gửi lại cùng nội dung | Trùng truyền; không giao thêm lần nữa | Không cộng thêm |
| K02 | Nhật ký A02 ghi chưa giao, chưa thu tiền | Chưa giao thành công | 0 đồng đã thu |

Tiền COD kỳ vọng đã thu là `480.000 + 360.000 = 840.000 đồng`. Phần tiền hàng còn chờ giao của K02 là `450.000 đồng`; tổng hai phần vẫn bằng `1.290.000 đồng`.

Bảng kê thu hộ `COD-D1` ghi nộp `830.000 đồng`, không có điều chỉnh được duyệt. Khi đó:

```text
COD kỳ vọng từ phần đã giao : 840.000 đồng
COD ghi nhận đã nộp         : 830.000 đồng
Chênh lệch cần làm rõ       :  10.000 đồng thiếu so với kỳ vọng
```

Giữ trạng thái đối soát chênh lệch, giao người phụ trách kiểm tra chứng từ thu và nộp. Không tự kết luận ai chiếm dụng tiền; cũng không tự coi `10.000 đồng` là cước cân đo tăng thêm. Theo giả định, cước do người gửi thanh toán riêng và không được bù trừ vào COD.

POD chứng minh nội dung giao nhận trong phạm vi bằng chứng hợp lệ; việc xác nhận tiền đã thu và tiền đã nộp vẫn cần các bản ghi tương ứng. Cân đo lại K02 không được làm K02 thành “đã giao”, không sửa COD K01/K03 và không giải quyết được khoản lệch tiền.

### 7.6. Sản phẩm đầu ra bàn giao cho đội triển khai

Bộ đặc tả mẫu gồm quy tắc S10 tại mục 4.3, hồ sơ lần đo tại mục 6, bảng chốt quyết định dưới đây và bộ tiêu chí NT-01–NT-12 tại mục 9. Bảng chốt không thay nhật ký: mỗi quyết định phải truy về các mã bằng chứng đã nêu trong tình huống.

| Điểm chốt | Dữ liệu có hiệu lực và tình trạng vật lý | Quyết định đầu ra | Bằng chứng nghiệm thu |
|---|---|---|---|
| Sau 08:22 ngày D | K02/v2 dùng M04, cả bì 3,25 kg, tính cước 8,0 kg; M02/v1 chỉ lưu lịch sử; r2 đang chờ chấp nhận | Không tạo thêm kiện khi M04 truyền lại; giữ bàn giao riêng K02, không giữ K01/K03 theo chính sách đã duyệt | Nhật ký v1→v2, quyết định duyệt M04, hai lần nhận M04 cùng mã/nội dung, lịch sử nhận muộn M02 và yêu cầu r2 |
| Sau 08:25 ngày D | K01/v1 và K03/v1 đã bàn giao; K02/v2 vẫn tại WH-A | Hiển thị 2/3 kiện bàn giao; không bổ sung K02 vào BG-01 đã chốt | BG-01 và quét/xác nhận nhận đúng K01, K03; hồ sơ giữ K02 |
| Sau 09:05 ngày D | K02/v2 có M04, r2 được chấp nhận 08:30; nhãn và BG-02 khớp; bên nhận đã xác nhận nhận | Bỏ điểm giữ dữ liệu và ghi bàn giao K02 tại 09:05; vận đơn đạt 3/3 kiện bàn giao, chưa đồng nghĩa đã giao người nhận | Phản hồi chấp nhận r2, nhãn hiện hành, BG-02, quét và xác nhận nhận K02 |
| Kết thúc đối chiếu ngày D+1 | K01/K03 có POD hợp lệ và COD kỳ vọng 840.000 đồng; K02 chưa giao, còn chờ 450.000 đồng; bảng kê nộp 830.000 đồng | Không cộng POD-03 truyền lại; giữ hồ sơ đối soát lệch thiếu 10.000 đồng, tách khỏi điều chỉnh cước cân đo | POD-01/A01, POD-03/A03, nhật ký A02, chứng từ thu tiền và COD-D1; người phụ trách khoản lệch |

### 7.7. Vì sao chọn các quyết định này?

1. **Tách phiên bản đóng gói v2 khỏi bản thông tin r2:** mỗi loại phiên bản kiểm soát một việc khác nhau. Nhờ liên kết rõ K02/v2–M04–r2, đội kiểm thử phát hiện được nhãn cũ ngay cả khi hai màn hình cùng hiện 8,0 kg.
2. **Giữ theo kiện, không giữ mặc định cả đơn:** DH-246 đã được phép xử lý từng kiện nên K01/K03 tiếp tục đi. Nếu hợp đồng yêu cầu giao đồng bộ cả bộ hàng, phải thay chính sách phạm vi giữ trước khi áp dụng bảng này.
3. **Tách chấp nhận dữ liệu khỏi bàn giao vật lý:** phản hồi r2 lúc 08:30 chỉ gỡ điều kiện dữ liệu; BG-02 và xác nhận nhận lúc 09:05 mới chốt việc chuyển trách nhiệm. Cách này ngăn việc báo K02 đã rời kho sớm hơn thực tế.
4. **Bảo toàn lịch sử khi gặp nhánh ngoại lệ:** M02 đến muộn không thay M04, M04 gửi lại không nhân bản lần đo, và POD-03 gửi lại không nhân COD. Cùng nguyên tắc nhận diện bằng chứng nhưng mỗi loại sự kiện chỉ tác động đúng trạng thái mà nó chứng minh.

## 8. Ma trận ngoại lệ và quyết định cần đặc tả

| Tình huống | Xử lý nghiệp vụ | Ai theo dõi/điều kiện gỡ giữ |
|---|---|---|
| Không tìm thấy mã kiện khi quét | Không gán số đo vào đơn gần nhất; kiểm tra nhận diện | Nhân viên và giám sát xác nhận đúng mã |
| Có mã kiện nhưng thiếu phiên bản | Không đưa thành bộ hiện hành bằng suy đoán | Xác minh lịch sử đóng gói trước khi chấp nhận |
| Số âm, số bằng không không hợp lệ, thiếu đơn vị | Không duyệt; giữ dữ liệu gốc và lỗi nhập | Người thao tác sửa bằng bản ghi có truy vết hoặc đo lại |
| Cân hai kiện cùng lúc nhưng ghi cho một kiện | Không dùng kết quả; tách đúng đơn vị vật lý và đo lại | Kho xác nhận từng kiện |
| Hai lần đo độc lập lệch quá ngưỡng | Chờ xác minh, không lấy trung bình tự động | Giám sát chọn hoặc yêu cầu lần đo khác kèm lý do |
| Truyền lại cùng mã đo và nội dung | Phản hồi đã tồn tại; không nhân bản kết quả | Tự động đóng yêu cầu truyền lại, vẫn có nhật ký nhận |
| Cùng mã đo nhưng khác nội dung | Xung đột; không ghi đè bản đã duyệt | Điều tra nguồn và quyết định điều chỉnh |
| Số đo v1 đến sau khi v2 đã được duyệt | Lưu lịch sử, không khôi phục hiệu lực v1 | Không cần đo lại chỉ vì bản tin tới muộn; giữ cảnh báo nếu có mâu thuẫn thực chất |
| Đối tác chỉ nhận r1 nhưng kho đã sửa thành r2 | Giữ bàn giao theo quy tắc S10 của bài | Điều phối nhận phản hồi chấp nhận r2 hoặc xử lý ngoại lệ có thẩm quyền |
| Đổi bao gói sau khi in nhãn | Vô hiệu hóa điều kiện xuất kho cũ, đo và tạo lại hồ sơ cần thiết | Kiểm tra phiên bản, nhãn và bảng kê trước quét xuất |
| Đối tác đo lại sau bàn giao và đề nghị tăng cước | Mở đối soát cước riêng, giữ hai nguồn số đo | Bộ phận đối soát chấp nhận hoặc tranh chấp có căn cứ |
| Sửa cân đo nhưng màn hình báo đã thu COD | Xác định lỗi liên kết trạng thái; không hợp thức hóa bằng số đo | Kiểm tra riêng nhật ký thu tiền, POD và bảng kê |

Cần xác định rõ **phạm vi giữ**: giữ một kiện, cả vận đơn hay cả đơn. Trong tình huống DH-246, các kiện được phép đi độc lập nên giữ K02 không giữ K01/K03. Với cam kết phải giao đồng bộ cả bộ hàng, quyết định có thể khác; phải có chính sách được phê duyệt, không để từng màn hình tự hiểu.

## 9. Tiêu chí nghiệm thu theo bằng chứng

Các tiêu chí dưới đây bám vào quy tắc S10 giả định. Mỗi tiêu chí cần kiểm tra cả kết quả hiển thị, dữ liệu có hiệu lực và dấu vết quyết định, không chỉ thông báo “thành công”.

| Mã | Cho trước | Khi | Kết quả cần có |
|---|---|---|---|
| NT-01 | K02/v2 đang mở, M04 ghi 3.250 g và 450 × 350 × 250 mm | Duyệt bộ đo hợp lệ | Hiện 3,25 kg và 45 × 35 × 25 cm; giữ số và đơn vị gốc; tính cước 8,0 kg |
| NT-02 | Cùng dữ liệu với NT-01 nhưng thiếu đơn vị chiều dài | Gửi yêu cầu duyệt | Không đoán mm hay cm; không có bộ hiện hành mới; có lý do cần xử lý |
| NT-03 | M02 của K02/v1 cho 12,0 kg tính cước | Kiểm tra S10 | Giữ vì vượt 10,0 kg; không vì cả bì 3,10 kg mà cho qua |
| NT-04 | K02/v1 đã có số đo, sau đó mở v2 | Chưa có bộ đo v2 được duyệt | Không dùng M02 để xuất v2; giữ rõ lý do chờ cân đo phiên bản mới |
| NT-05 | M04 đã được nhận và duyệt | Nhận lại cùng mã M04, cùng nội dung | Chỉ một lần đo nghiệp vụ; kết quả tính cước và số kiện không thay đổi |
| NT-06 | M04 đã duyệt cho v2 | Nhận M02/v1 muộn lúc 08:22 | M04 vẫn hiện hành; M02 chỉ vào lịch sử; không tái tạo nhãn v1 |
| NT-07 | M04 đã duyệt | Nhận cùng mã M04 nhưng khối lượng khác | Báo xung đột; không thay số đã duyệt âm thầm |
| NT-08 | Hai mã đo khác nhau của v2, lệch cả bì 0,20 kg | Đánh giá ngưỡng 0,10 kg của tình huống | Chờ giám sát; không tự chọn số đến sau hoặc lấy trung bình |
| NT-09 | K02 có số đo v2 được duyệt, r2 đang chờ chấp nhận | Quét bàn giao | Từ chối bàn giao K02 với lý do rõ; K01/K03 vẫn xử lý theo chính sách giao từng kiện |
| NT-10 | Đối tác đã chấp nhận r2, nhãn và bảng kê khớp | Có xác nhận bàn giao thực tế K02 | Ghi bàn giao K02 đúng lần và chứng từ; không sửa thời điểm thành 08:25 |
| NT-11 | K01 và K03 có POD hợp lệ; K02 chưa giao | Nhận lại POD-03 và lập tổng COD đã thu theo chứng từ hợp lệ | Không cộng trùng; kỳ vọng 840.000 đồng, không phải 1.200.000 hoặc 1.290.000 đồng |
| NT-12 | Kỳ vọng COD 840.000 đồng, bảng kê nộp 830.000 đồng, chưa có điều chỉnh | Đối soát | Ghi lệch thiếu 10.000 đồng; không trừ tự động theo chênh lệch khối lượng |

Khi kiểm thử mất mạng, phải chứng minh được một kết quả đo đã lưu tại trạm, được gửi lại và có phản hồi sau khi kết nối phục hồi. Chỉ ngắt giao diện rồi mở lại mà không kiểm tra nhật ký sẽ không chứng minh được khả năng chống trùng hay xử lý sai thứ tự.

## Lỗi thường gặp và cách sửa

### 1. Ghi đè số cũ để “dữ liệu sạch hơn”

Ghi đè làm mất căn cứ giải thích vì sao nhãn cũ, bảng kê cũ và cước đối tác khác hiện tại. Cần giữ lịch sử quan sát và quyết định hiệu lực. Màn hình hiện tại có thể chỉ nổi bật một bộ số được dùng, nhưng người có trách nhiệm vẫn phải mở được các bộ trước và lý do thay thế.

### 2. Dùng thời điểm nhận bản tin để quyết định thứ tự vật lý

Bản tin tới trễ không chứng minh kiện vừa được cân hoặc vừa quay về trạng thái cũ. Phải xét mã kiện, phiên bản đóng gói, loại sự kiện, thời điểm xảy ra và bằng chứng. Nếu chuỗi sự kiện còn mâu thuẫn, đưa vào xử lý thay vì âm thầm sắp xếp theo thời gian nhận.

### 3. Gộp cổng cân đo với cổng xuất kho

“Đã có cân nặng” không đủ cho xuất kho: số có thể chưa duyệt, thuộc v1, vượt ngưỡng dịch vụ, chưa đồng bộ nhãn hoặc chưa được đối tác chấp nhận. Ngược lại, “đủ điều kiện xuất kho” mới là quyền được thao tác; chỉ sau bằng chứng bàn giao mới xác nhận chuyển trách nhiệm thực tế.

### 4. Cho rằng tăng cước sẽ tự làm tăng COD

Cước và COD có thể liên quan theo hợp đồng nhưng không phải cùng một khoản. Mọi thay đổi nghĩa vụ thu tiền cần quy tắc, thẩm quyền và thông tin người nhận phù hợp. Trong tình huống này, sửa khối lượng chỉ ảnh hưởng kiểm tra dịch vụ và cước người gửi chịu, không thay COD phân bổ.

### 5. Chỉ kiểm tra con số cuối cùng

Hai hệ thống cùng hiện `8,0 kg` vẫn có thể đang nói về hai phiên bản khác nhau hoặc một bên đã làm tròn từ dữ liệu sai. Nghiệm thu phải kiểm tra nguồn, đơn vị, công thức, phiên bản và xác nhận; không dừng ở việc hai màn hình trông giống nhau.

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện giữa bài. Tiếp tục dùng quy tắc S10 tại mục 4.3 trừ khi đề nói khác.

### Bài 1 — Số đo lẻ và thứ tự làm tròn

Kiện `P11/v1` có cả bì `4,26 kg`, kích thước ngoài quan sát `40,2 × 30,1 × 20,0 cm`. Dữ liệu hợp lệ và chưa có tranh chấp.

Yêu cầu:

1. Tính ba cạnh dùng tính cước, thể tích, khối lượng quy đổi và khối lượng tính cước.
2. Kết luận điều kiện cân đo của S10.
3. Chỉ ra dữ liệu nào phải giữ ngoài con số tính cước cuối cùng.

### Bài 2 — Số đo tới muộn và lần cân độc lập

Kiện `P22` được đóng gói lại từ v1 sang v2 lúc 10:00. Mã đo `T02` của v2 được ghi lúc 10:05, duyệt lúc 10:07, cả bì `2,80 kg`. Lúc 10:10 nhận `T01` của v1 có thời điểm xảy ra 09:50, cả bì `2,60 kg`. Lúc 10:12 nhận lại T02 cùng nội dung. Lúc 10:15 có lần cân độc lập `T03` cho v2, cả bì `3,05 kg`; kích thước không đổi. Áp dụng ngưỡng chênh lệch `0,10 kg` của bài. Hiện tại đối tác chỉ mới chấp nhận bản thông tin trước khi đóng gói lại.

Yêu cầu:

1. Phân loại T01, lần gửi lại T02 và T03.
2. Xác định bộ nào đang có hiệu lực và có được bàn giao ngay không.
3. Nêu bằng chứng và quyết định cần có để giải phóng kiện.

### Bài 3 — Sửa số đo không sửa kết quả giao tiền

Đơn `DH-303` có hai kiện; chính sách đã cho phép giao và thu COD theo kiện. P31 phân bổ `300.000 đồng`, P32 phân bổ `200.000 đồng`; cước người gửi trả riêng. P31 có POD hợp lệ và bản ghi thu `300.000 đồng`; POD này được gửi lại một lần. P32 có lần giao chưa thành công, chưa thu tiền. Đối tác đồng thời gửi yêu cầu điều chỉnh khối lượng tính cước P32 từ `4,0 kg` lên `4,5 kg`, chưa được chấp nhận. Bảng kê nộp tiền ghi `290.000 đồng`, không có khoản bù trừ được duyệt.

Yêu cầu:

1. Xác định COD kỳ vọng đã thu, số tiền còn chờ giao và chênh lệch cần xử lý.
2. Tách các luồng nghiệp vụ phải mở hoặc tiếp tục theo dõi.
3. Nêu ba hành động hệ thống tuyệt đối không được thực hiện tự động từ yêu cầu đổi khối lượng.

### Bài 4 — Thiết kế cổng bàn giao tại ngưỡng dịch vụ

Kho dùng S10: làm tròn lên từng cạnh đến cm nguyên; quy đổi theo 5.000 cm³/kg; lấy lớn hơn giữa cả bì và quy đổi rồi làm tròn lên bội 0,5 kg. Chỉ nhận khi tính cước không quá 10,0 kg và từng cạnh sau làm tròn không quá 60 cm. Đóng gói lại làm mất hiệu lực bộ đo cũ; bản thông tin hiện hành phải được đối tác chấp nhận, nhãn và bảng kê phải khớp trước bàn giao. Tất cả hàng là hàng thông thường và được phép xử lý theo kiện.

- P41/v1: cả bì 10,00 kg, kích thước 60,0 × 20,0 × 20,0 cm, bộ đo U41 đã duyệt; đối tác chấp nhận r1, nhãn và bảng kê BG41 khớp. Lần quét bàn giao E41 đã được ghi thành công trong BG41 kèm xác nhận bên nhận, sau đó thiết bị mất phản hồi và gửi lại E41 cùng mã/nội dung.
- P42/v2: cả bì 2,00 kg, kích thước 60,1 × 20,0 × 20,0 cm, bộ đo U42 đã duyệt. Đối tác chỉ chấp nhận bản r1 của v1; nhãn cũ vẫn trên kiện. Chưa có lần bàn giao thực tế.

Yêu cầu:

1. Lập bảng tính cạnh dùng tính cước, khối lượng quy đổi, khối lượng tính cước và từng điểm chặn của hai kiện.
2. Xác định kết quả khi E41 gửi lại và trạng thái P41 sau lần nhận lại này.
3. Viết ít nhất bốn tiêu chí Cho trước–Khi–Thì cho ngưỡng đúng bằng giới hạn, cạnh vượt giới hạn sau làm tròn, truyền lại E41 và việc đổi bao gói P42 lần nữa. Nêu rõ điều kiện gỡ giữ P42, không dùng thao tác in lại nhãn để bỏ qua giới hạn dịch vụ.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1

- Cạnh dùng tính cước: `41 × 31 × 20 cm`, do từng cạnh được làm tròn lên cm nguyên.
- Thể tích: `41 × 31 × 20 = 25.420 cm³`.
- Quy đổi: `25.420 / 5.000 = 5,084 kg`.
- Cơ sở tính cước: `max(4,26; 5,084) = 5,084 kg`.
- Tính cước: `ceil(5,084 / 0,5) × 0,5 = 5,5 kg`.
- Đạt điều kiện cân đo S10 vì `5,5 ≤ 10,0 kg` và mọi cạnh không quá `60 cm`. Điều này chưa tự chứng minh đủ mọi điều kiện xuất kho hoặc đã bàn giao.
- Giữ số đo gốc, đơn vị, mã kiện/phiên bản/lần đo, bối cảnh và bằng chứng, người duyệt, số chuẩn hóa, quy tắc áp dụng, kết quả và phiên bản đã truyền. Không chỉ lưu `5,5 kg`.

### Bài 2

- T01 là số đo v1 tới muộn: lưu lịch sử, không dùng thay T02 của v2.
- Lần gửi lại T02 là truyền trùng: không tạo lần cân nghiệp vụ mới.
- T03 là lần cân độc lập cùng v2; không phải truyền trùng dù cùng kiện. Chênh cả bì `3,05 − 2,80 = 0,25 kg`, vượt ngưỡng `0,10 kg`, cần giữ để xác minh.
- T02 là bộ đã được duyệt gần nhất của v2 nhưng không vì vậy mà kiện được tự động xuất: đang có điểm giữ do T03 chưa giải quyết và đối tác chưa chấp nhận bản hiện hành. T03 chưa được tự thay thế T02.
- Cần kiểm tra đúng kiện, tình trạng đóng gói, nguồn thiết bị và bằng chứng của hai lần cân; giám sát quyết định bộ có hiệu lực hoặc yêu cầu đo lại. Sau đó tính lại điều kiện dịch vụ nếu cần, hoàn tất nhãn/bảng kê, được đối tác chấp nhận phiên bản cần dùng và mới cho quét bàn giao thực tế.

### Bài 3

- COD kỳ vọng đã thu: `300.000 đồng`; POD gửi lại không làm thành `600.000 đồng`.
- Tiền hàng còn chờ giao: `200.000 đồng` của P32. Tổng phân bổ đơn vẫn là `500.000 đồng`.
- Chênh lệch tiền nộp: `300.000 − 290.000 = 10.000 đồng` thiếu so với kỳ vọng, cần đối soát chứng từ; chưa đủ căn cứ kết luận trách nhiệm cá nhân.
- Theo dõi riêng: kết quả giao/POD và lần giao tiếp của P32; thu–nộp COD cùng khoản lệch; yêu cầu đối soát số đo/cước P32 với bằng chứng và phản hồi chấp nhận hoặc tranh chấp.
- Không tự đánh dấu P32 đã giao; không cộng phí hoặc lấy chênh cước bù vào COD; không ghi đè số đo kho gửi hoặc coi yêu cầu của đối tác là điều chỉnh đã được duyệt. Mỗi thay đổi phải theo đúng quyết định của luồng tương ứng.

### Bài 4

| Kiện | Cạnh tính cước (cm) | Quy đổi | Tính cước | Kết luận |
|---|---|---:|---:|---|
| P41/v1 | 60 × 20 × 20 | 24.000 / 5.000 = 4,8 kg | max(10,00; 4,8), làm tròn = 10,0 kg | Đạt cả hai giới hạn; r1/nhãn/BG41 khớp nên lần bàn giao E41 ban đầu hợp lệ |
| P42/v2 | 61 × 20 × 20 | 24.400 / 5.000 = 4,88 kg | max(2,00; 4,88), làm tròn = 5,0 kg | Giữ vì cạnh 61 cm vượt 60 cm; thêm điểm giữ do đối tác chưa chấp nhận hồ sơ v2 và nhãn cũ |

E41 truyền lại không phải lần bàn giao mới: P41 vẫn đã bàn giao đúng một lần, không tăng số kiện, không tạo thêm bảng kê hoặc dời thời điểm bàn giao sang thời điểm gửi lại. Cần trả lời để thiết bị biết E41 đã được ghi nhận và giữ nhật ký nhận bản tin lặp.

Bốn tiêu chí mẫu:

1. **Cho trước** P41 có 10,0 kg tính cước, cạnh lớn nhất 60 cm và đủ các điều kiện dữ liệu, **khi** kiểm tra S10 trước E41, **thì** không giữ vì dùng sai dấu so sánh; ngưỡng cho phép bằng giới hạn. Trạng thái bàn giao chỉ phát sinh khi có E41 cùng xác nhận nhận thực tế.
2. **Cho trước** P42 có cạnh quan sát 60,1 cm và 5,0 kg tính cước, **khi** kiểm tra S10, **thì** giữ vì cạnh tính cước là 61 cm; không vì khối lượng đạt mà bỏ qua điều kiện cạnh.
3. **Cho trước** E41 đã ghi thành công, **khi** nhận lại cùng mã/nội dung, **thì** phản hồi đã tồn tại, giữ một lần bàn giao và bằng chứng gốc vì đây là truyền lại, không phải thao tác vật lý mới.
4. **Cho trước** P42 được chấp thuận đóng gói lại thành v3, **khi** v3 được mở, **thì** U42/v2 không được dùng xuất v3; phải cân đo v3, kiểm tra lại giới hạn, duyệt bộ mới, xử lý nhãn cũ, tạo nhãn/bảng kê khớp và có phản hồi chấp nhận bản thông tin hiện hành trước khi gỡ đủ điểm giữ. Nếu vẫn vượt S10, điều phối phải chọn dịch vụ hợp lệ theo thẩm quyền hoặc tiếp tục giữ, không chỉ in lại nhãn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng khối lượng tính cước để kết luận kiện bị thiếu hàng?
2. Bộ số đo đã duyệt có đồng nghĩa đối tác đã chấp nhận bản thông tin kiện không?
3. Hai lần cân có giá trị giống nhau nhưng khác mã lần đo có luôn là bản tin trùng không?
4. Tại sao thời điểm hệ thống nhận không đủ để chọn bộ số đo hiện hành?
5. Khi đối tác đo lại sau bàn giao, có nên sửa kết quả quan sát tại kho gửi để hai bên bằng nhau không?
6. Vì sao việc sửa kích thước kiện không thể tự khép hồ sơ lệch tiền COD?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Khối lượng tính cước có thể được quyết định bởi thể tích và bước làm tròn, không phản ánh riêng khối lượng vật lý hay thành phần hàng. Muốn xác minh thiếu hàng phải dùng dữ liệu cùng bản chất, cùng phiên bản và bằng chứng kiểm hàng liên quan.
2. Không. Phê duyệt nội bộ cho phép dùng bộ số đo tại kho; đối tác chấp nhận là một quyết định khác, phải có phản hồi đúng bản thông tin. Kiện vẫn có thể bị giữ bàn giao trong khoảng giữa hai quyết định.
3. Không. Khác mã có thể là hai lần cân độc lập; cần kiểm tra nguồn và bối cảnh thay vì xóa vì trùng con số. Truyền lại cùng mã và cùng nội dung mới được xử lý như một kết quả đã tồn tại theo quy tắc bài này.
4. Mất mạng có thể đưa số đo v1 đến sau v2. Phải đối chiếu phiên bản đóng gói, lần đo, thời điểm xảy ra, bằng chứng và quyết định duyệt; lấy bản tới sau có thể phục hồi dữ liệu đã hết hiệu lực.
5. Không. Giữ riêng số quan sát kho gửi, số đối tác đo lại và quyết định chấp nhận hoặc tranh chấp. Việc đối soát cước không cho phép viết lại lịch sử hiện trường.
6. Kích thước phục vụ kiểm tra dịch vụ/cước; COD là nghĩa vụ thu–nộp theo phần hàng giao và thỏa thuận thu tiền. Phải đối chiếu POD, chứng từ thu/nộp và điều chỉnh được duyệt; theo giả định bài này không được bù cước vào COD.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng lần đo với đúng mã kiện, phiên bản đóng gói và mã lần đo; không gán chung theo mã đơn hoặc vận đơn.
- [ ] Truy xuất được số đo và đơn vị gốc, nguồn thiết bị/người thao tác, bằng chứng, thời điểm xảy ra, nhận và duyệt.
- [ ] Tái tính được khối lượng quy đổi và tính cước theo đúng thứ tự chuẩn hóa, làm tròn cạnh, so sánh và làm tròn khối lượng của phiên bản quy tắc.
- [ ] Kiểm thử riêng ngưỡng bằng giới hạn, vượt giới hạn sau làm tròn, số âm, số không bất hợp lệ và thiếu đơn vị; không có nhánh tự đoán đơn vị.
- [ ] Mở phiên bản đóng gói mới làm mất hiệu lực xuất kho của số đo cũ; chỉ bộ đo mới được duyệt mới đủ điều kiện xét tiếp.
- [ ] Gửi lại cùng mã/nội dung không nhân bản kết quả; cùng mã khác nội dung phát sinh xung đột có người xử lý, không ghi đè.
- [ ] Mô phỏng mất mạng và bản tin phiên bản cũ tới muộn, xác nhận bộ hiện hành không bị lùi và nhật ký vẫn giữ hai thời điểm.
- [ ] Kiểm tra từng điểm giữ có phạm vi, người xử lý và điều kiện gỡ rõ; chênh hai lần cân không tự được lấy trung bình.
- [ ] Đối chiếu bản thông tin được đối tác chấp nhận với nhãn/bảng kê trước bàn giao; phản hồi kỹ thuật đơn thuần không thay xác nhận nghiệp vụ.
- [ ] Chỉ xác nhận bàn giao thực tế bằng quét/chứng từ và bên nhận theo quy trình; truyền lại không thêm lần bàn giao hay sửa thời điểm gốc.
- [ ] Kiểm thử giao từng kiện, POD trùng và COD thiếu; không chuyển toàn đơn thành đã giao hoặc tự bù chênh lệch bằng cước cân đo.
- [ ] Yêu cầu điều chỉnh sau bàn giao giữ số cũ/số đề xuất, bằng chứng, người duyệt và phản hồi; không làm mất bản chụp lúc chốt bảng kê.

## 10. Tổng kết

Một đặc tả cân đo đáng tin cậy phải nối được chuỗi: **kiện vật lý → phiên bản đóng gói → lần đo có bằng chứng → bộ số đo được duyệt → quy tắc dịch vụ → bản thông tin được chấp nhận → bàn giao thực tế**. Mỗi mắt xích trả lời một câu hỏi khác nhau và có thể có trạng thái chờ riêng.

Khi có số đo tới muộn, trùng bản tin hoặc đóng gói lại, ưu tiên giữ đúng nhận diện, lịch sử và quyền quyết định, không ưu tiên cho màn hình “xanh” nhanh hơn. Khi kiện bước sang giao một phần hoặc đối soát COD, tiếp tục dùng đúng bằng chứng của giao hàng và tiền; không kéo kết luận từ dữ liệu cân đo sang những trạng thái mà nó không chứng minh được.

## Tài liệu tham khảo

1. [UPS — Shipping Dimensions and Weight](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight): Tra cách xác định kích thước ngoài, phân biệt khối lượng quan sát với khối lượng quy đổi và tính cước từng kiện. Điều kiện từng dịch vụ cần đọc riêng; không coi S10 giả định của bài là biểu cước UPS.
2. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.1/): Tra mô hình sự kiện truy vết và ý nghĩa eventTime/recordTime để tách thời điểm hiện trường khỏi thời điểm hệ thống ghi nhận. Dùng làm cơ sở đặt câu hỏi nghiệp vụ về bằng chứng và cập nhật muộn, không phải yêu cầu triển khai toàn bộ EPCIS.
3. [OIML R 76-1:2006 — Non-automatic weighing instruments](https://www.oiml.org/en/files/pdf_r/r076-1-e06.pdf): Tra thuật ngữ và yêu cầu đối với cân không tự động khi làm việc với bộ phận phụ trách thiết bị. Đây là tài liệu đo lường tham chiếu, không tự xác lập chu kỳ kiểm định địa phương hoặc biến ngưỡng chênh lệch 0,10 kg giả định thành sai số cho phép của cân.
