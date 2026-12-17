# Thu phí người gửi, người nhận hoặc bên thứ ba theo hợp đồng

> **Trọng tâm bài học:** Xác định bên chịu ở cấp từng khoản phí và biến căn cứ hợp đồng thành chỉ dẫn thu cho kho, giao nhận và đối soát. **Nguyên tắc cốt lõi:** Không đồng nhất người nhận hàng với người trả cước, không nhập COD vào phí logistics và không để quét trùng hoặc đồng bộ muộn tạo thêm nghĩa vụ thu.

## Mục tiêu học tập

- Phân biệt bên chịu phí, người chuyển tiền, người giữ tiền và bên thụ hưởng COD trên cùng một vận đơn.
- Lập bảng phân công trách nhiệm cho cước đi, đóng gói, giao lại và phí dịch vụ COD theo phạm vi hợp đồng.
- Thiết kế chỉ dẫn thu có căn cứ, phiên bản, số tiền, thời điểm áp dụng và bằng chứng phê duyệt.
- Kiểm chứng chuyển trạng thái khi giao một phần, quét trùng, mất mạng hoặc dữ liệu đến sai thứ tự mà không thu lặp.
- Tính số dư phí và chênh lệch bàn giao COD; viết tiêu chí nghiệm thu để giữ đúng trách nhiệm thanh toán khi có sai lệch.

Trong một chuyến giao hàng, người giao kiện, người nhận kiện và người phải trả cước có thể là ba chủ thể khác nhau. Kho đã nhận hàng không có nghĩa người gửi đã trả phí; người nhận ký bằng chứng giao hàng không có nghĩa người nhận chấp nhận mọi phụ phí; một khoản tiền tài xế cầm về cũng chưa chứng minh tiền đó đã được phân bổ đúng cho cước hay thu hộ.

Bài này phân tích cách xác định **ai chịu từng khoản phí, thu lúc nào, bằng phương thức nào và dựa vào bằng chứng gì** trong chuỗi tiếp nhận đơn, xử lý kho, chia kiện, trung chuyển, giao nhận và hoàn hàng. Trọng tâm là quy tắc vận hành và tiêu chí nghiệm thu nghiệp vụ logistics, không phải thiết kế chính sách thuế, hạch toán doanh thu hay kỹ thuật cổng thanh toán.

Các mã, số tiền, hợp đồng và tình huống trong bài đều là giả định cho hàng hóa thông thường, không nguy hại. Các mức phí không phải báo giá thị trường. Chỉ sử dụng thông tin hợp đồng và hồ sơ mà đơn vị được phép truy cập; quyền xem chứng từ không đồng nghĩa quyền thay người chịu phí.

## 1. Xác định đúng đối tượng trước khi gắn người trả phí

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không thay thế cho nhau

| Đối tượng | Ý nghĩa trong phân tích phí | Nhầm lẫn cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của người bán hoặc chủ hàng, có thể được thực hiện qua nhiều vận đơn | Một đơn hàng không mặc nhiên chỉ có một khoản cước |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và quét qua các điểm bàn giao | Quét thêm kiện không mặc nhiên sinh thêm cước nguyên vận đơn |
| Vận đơn | Hồ sơ tổ chức vận chuyển theo phạm vi dịch vụ và các bên liên quan đã xác định | Không dùng mã đơn hàng thay cho mã vận đơn trong đối soát |
| Lần giao | Một lần thực hiện giao đối với phạm vi kiện cụ thể, có kết quả và bằng chứng riêng | Giao lại không tự động tạo thêm một vận đơn hoặc thêm toàn bộ cước |
| Khoản phí | Một nghĩa vụ có mã riêng, phạm vi tính, căn cứ, số tiền và bên chịu phí | Một vận đơn có thể có nhiều khoản phí và nhiều bên chịu các khoản khác nhau |
| Giao dịch thu, hoàn hoặc phân bổ tiền | Sự kiện tài chính thực hiện nghĩa vụ phí hoặc nghĩa vụ thu hộ | Một khoản thu có thể được phân bổ cho nhiều nghĩa vụ, nhưng tổng phân bổ không được vượt tiền thực nhận |

Ví dụ, đơn hàng `DH-601` được giao bằng vận đơn `VD-601`, gồm kiện `K-601A` và `K-601B`. Kiện A giao thành công ở lần giao `LG-01`, kiện B giao thành công ở `LG-02`. Nếu hợp đồng tính cước theo vận đơn, hai bằng chứng giao kiện không phải căn cứ thu hai lần cước vận đơn. Nếu hợp đồng có phụ phí giao lại, khoản đó cần điều kiện phát sinh và bên chịu phí riêng.

Trong thực tế, quan hệ giữa các đối tượng có thể phức tạp hơn ví dụ trên. Bài phân tích phải ghi rõ quan hệ đang dùng, đặc biệt khi tách một đơn thành nhiều vận đơn hoặc gom hàng nhiều đơn. Không suy ra quan hệ chỉ từ việc các mã xuất hiện cùng trên một bảng kê.

### 1.2. Tách cước logistics khỏi tiền thu hộ

Cần phân biệt tối thiểu ba nhóm:

- **Phí logistics:** cước vận chuyển, phí đóng gói, phí giao lại, phí hoàn hoặc dịch vụ bổ sung đã được thỏa thuận.
- **Tiền thu hộ hàng hóa, gọi tắt là COD:** tiền đơn vị vận chuyển được ủy quyền thu từ người nhận để quyết toán cho bên thụ hưởng.
- **Phí dịch vụ COD:** thù lao cho dịch vụ thu hộ nếu hợp đồng có quy định. Đây là phí logistics, không phải tiền hàng thu hộ.

Giả sử người nhận phải trả COD 800.000 đồng và cước 42.000 đồng. Tổng được phép thu là 842.000 đồng, nhưng hệ thống phải giữ hai nghĩa vụ khác nhau: 800.000 đồng tiền thu hộ và 42.000 đồng cước. Không ghi cả 842.000 đồng thành COD rồi tự suy ra phần cước khi tài xế nộp tiền.

Ngược lại, nếu cước do người gửi trả sau, người nhận chỉ phải trả COD 800.000 đồng. Không yêu cầu người nhận trả thêm cước vì màn hình tài xế chỉ hiển thị một con số tổng phí chưa được gắn bên chịu.

## 2. Ba mô hình bên chịu phí và những điều phải làm rõ

Bên chịu phí là chủ thể có trách nhiệm thanh toán theo thỏa thuận áp dụng. Người thực hiện chuyển tiền, người đang giữ tiền và người được nhận tiền có thể là các chủ thể khác.

| Mô hình | Tình huống điển hình | Căn cứ cần xác nhận | Rủi ro vận hành chính |
|---|---|---|---|
| Người gửi chịu phí | Cửa hàng gửi hàng và trả cước theo kỳ | Tài khoản hợp đồng của cửa hàng, phạm vi dịch vụ, kỳ thu, hạn mức nếu có | Tài xế thu lại cước từ người nhận dù người gửi đã chịu phí |
| Người nhận chịu phí | Hàng giao đến nơi, người nhận thanh toán cước đã được thông báo | Chỉ dẫn thu hợp lệ, số tiền được thu, điều kiện giao khi không thanh toán | Giao hàng rồi mới phát hiện chưa thu cước hoặc thu khác số đã chốt |
| Bên thứ ba chịu phí | Doanh nghiệp tài trợ vận chuyển cho đại lý hoặc khách hàng | Định danh bên thứ ba, ủy quyền hoặc hợp đồng, phạm vi đơn và thời hạn áp dụng | Dùng mã khách hàng không còn hiệu lực hoặc gắn phí ngoài phạm vi tài trợ |

Các câu hỏi bắt buộc phải trả lời cho từng khoản phí:

1. Bên chịu phí là tổ chức hoặc cá nhân nào? Người nhận thực tế có trùng người nhận dự kiến không?
2. Khoản phí nào thuộc trách nhiệm của bên đó: chiều đi, giao lại, hoàn, đóng gói hay phí COD?
3. Nghĩa vụ phát sinh ở mốc nào: nhận hàng, xác nhận khối lượng, một lần giao đủ điều kiện hay hoàn tất dịch vụ?
4. Phải thu trước, thu tại điểm giao hay thu theo kỳ? Ngày đến hạn là khi nào?
5. Ai được phép thay chỉ dẫn trả phí và thay đổi đó cần bằng chứng gì?
6. Nếu bên được chỉ định không trả, hàng được xử lý theo nhánh nào đã được chấp thuận?

**Bên chịu phí không phải phương thức thanh toán.** “Người gửi trả” có thể là chuyển khoản trước hoặc trả sau theo tháng. “Người nhận trả” có thể là tiền mặt hoặc thanh toán điện tử. “Bên thứ ba trả” không đồng nghĩa đơn vị vận chuyển được khấu trừ bất kỳ khoản tiền nào của bên đó.

### Một bên có thể chỉ chịu một phần phí

Ví dụ hợp đồng giả định quy định:

| Khoản phí của một vận đơn | Bên chịu | Cách thu |
|---|---|---|
| Cước chiều đi | Doanh nghiệp tài trợ `DN-TT01` | Ghi vào bảng kê cuối kỳ |
| Đóng gói theo yêu cầu tại điểm gửi | Người gửi | Thu trước khi bàn giao kiện vào luồng xử lý |
| Giao lại do điều kiện thuộc phạm vi hợp đồng | Người gửi | Ghi vào bảng kê riêng của người gửi |
| COD tiền hàng | Người nhận trả tiền cho bên thụ hưởng thông qua đơn vị vận chuyển | Thu theo chỉ dẫn COD |

Vì vậy, một trường `nguoi_tra_cuoc` ở đầu vận đơn có thể hữu ích để mặc định, nhưng không đủ làm bằng chứng cuối cùng cho mọi khoản phí. Cần thể hiện phân công trách nhiệm ở cấp khoản phí hoặc ở nhóm phí có cùng quy tắc rõ ràng.

## 3. Từ hợp đồng đến chỉ dẫn thu có thể thực thi

### 3.1. Bộ dữ liệu tối thiểu của một khoản phí

| Nhóm dữ liệu | Nội dung cần lưu | Mục đích vận hành |
|---|---|---|
| Định danh | Mã khoản phí; mã vận đơn; mã kiện, lần giao hoặc chặng nếu có | Biết phí thuộc phạm vi nào, tránh nhân bản khi quét |
| Căn cứ | Mã hợp đồng, phiên bản biểu phí, dịch vụ và điều kiện phát sinh | Giải thích được vì sao có khoản phí |
| Người chịu | Mã bên chịu phí và tài khoản thanh toán được phép sử dụng | Không chỉ lưu một tên tự do khó đối soát |
| Số tiền | Giá trị, loại tiền, thành phần phí và trạng thái tạm tính hoặc đã chốt | Không dùng phí ước tính để thu như phí đã duyệt |
| Mốc áp dụng | Thời điểm nghiệp vụ dùng để chọn hợp đồng và biểu phí | Xử lý đúng dữ liệu gửi lên trễ hoặc cập nhật sau |
| Chỉ dẫn thu | Thu trước, tại giao hay theo kỳ; kênh thu; hạn thanh toán | Kho và giao nhận biết được hành động tiếp theo |
| Phê duyệt | Người có quyền duyệt ngoại lệ, thời điểm, lý do, phạm vi chấp thuận | Kiểm soát đổi người chịu và phụ phí ngoài mặc định |
| Thực hiện | Mã giao dịch, số tiền phân bổ, biên nhận, người thu hoặc điểm thu | Nối bằng chứng thu với nghĩa vụ cụ thể |
| Điều chỉnh | Khoản gốc, phần tăng hoặc giảm, lý do và hồ sơ duyệt | Không xóa dấu vết khoản đã thu hoặc đã kê |

Không nhất thiết phải lưu toàn bộ hợp đồng trên thiết bị giao nhận. Thiết bị chỉ cần phần chỉ dẫn đã được phép cung cấp: khoản cần thu, số tiền, đối tượng cần trả, điều kiện hoàn tất và cách xử lý ngoại lệ. Hồ sơ hợp đồng chi tiết có thể chỉ được nhóm nghiệp vụ có thẩm quyền xem.

### 3.2. Chọn căn cứ theo thứ tự đã thống nhất

Không có một thứ tự ưu tiên đúng cho mọi doanh nghiệp. Một bộ quy tắc mẫu có thể là:

1. Áp dụng phụ lục hoặc chỉ dẫn riêng cho đúng lô hàng nếu còn hiệu lực và được bên có quyền chấp thuận.
2. Nếu không có ngoại lệ hợp lệ, áp dụng quy tắc của hợp đồng đang bao phủ khách hàng, tuyến và dịch vụ đó.
3. Chỉ dùng chính sách mặc định khi giao dịch thuộc phạm vi được phép dùng mặc định và các bên đã chấp thuận điều kiện cần thiết.
4. Nếu hai căn cứ xung đột hoặc chưa xác minh được tài khoản chịu phí, đưa khoản phí vào chờ xử lý, không tự chọn bên thuận tiện nhất để thu.

Bài đặc tả cần chỉ rõ mốc chọn phiên bản. Ví dụ: cước chiều đi dùng biểu phí có hiệu lực tại thời điểm tiếp nhận vận đơn được xác nhận; phụ phí giao lại dùng điều khoản gắn với lần giao đủ điều kiện. Đây là lựa chọn của tình huống, không phải quy tắc phổ quát.

Khi cập nhật biểu phí sau đó, những khoản đã chốt không được tự đổi chỉ vì màn hình đang đọc phiên bản mới nhất. Muốn điều chỉnh phải có quy tắc hồi tố được chấp thuận, danh sách khoản bị tác động và bằng chứng điều chỉnh tương ứng.

### 3.3. Kiểm tra bên thứ ba trước khi nhận trách nhiệm thu theo kỳ

Với bên thứ ba, cần kiểm tra ít nhất:

- Tài khoản có được phép thanh toán loại dịch vụ, tuyến và nhóm hàng của vận đơn này không?
- Thời hạn hợp đồng hoặc ủy quyền có bao phủ mốc nghiệp vụ đang xét không?
- Người nhập chỉ dẫn có quyền sử dụng mã thanh toán này không?
- Có điều kiện về hạn mức, trạng thái tài khoản hoặc xác nhận trước từng lô không?
- Phụ phí nào nằm ngoài cam kết và ai chịu phần ngoài đó?

Nếu một trong các kiểm tra bắt buộc không đạt, “bên thứ ba từ chối” không phải căn cứ tự chuyển cước cho người nhận. Phải đi qua nhánh đã thỏa thuận, chẳng hạn yêu cầu người gửi cung cấp chỉ dẫn mới, bổ sung phê duyệt hoặc tạm dừng trước điểm xử lý thích hợp. Không tự mặc định giữ hàng, giao không thu hoặc thu từ người khác khi chưa có chính sách được duyệt.

### 3.4. Luồng xác lập trách nhiệm và kiểm soát thu

Sơ đồ áp dụng cho **từng khoản phí**, không phải một lần duy nhất cho toàn vận đơn. Nhánh chờ xử lý không cấp quyền tự thu từ người khác; khi bổ sung căn cứ phải quay lại kiểm tra trách nhiệm trước khi phát hành chỉ dẫn mới.

```mermaid
flowchart TD
    A["Sự kiện phát sinh dịch vụ và bằng chứng"] --> B["Xác định khoản phí và phạm vi tính"]
    B --> C{"Căn cứ và bên chịu hợp lệ?"}
    C -->|Không| D["Chờ xác minh hoặc phê duyệt chỉ dẫn mới"]
    D --> C
    C -->|Có| E["Chốt phí và phiên bản chỉ dẫn thu"]
    E --> F{"Thu tại điểm giao?"}
    F -->|Có| G["Hiển thị cước người nhận tách khỏi COD"]
    F -->|Không| H["Thu trước hoặc lập bảng kê đúng bên chịu"]
    G --> I["Ghi giao dịch và kiểm tra gửi lại hoặc xung đột"]
    H --> I
    I --> J["Đối chiếu tiền xác nhận và tiền bàn giao"]
    J --> K{"Khớp nghĩa vụ và bằng chứng?"}
    K -->|Có| L["Cập nhật thanh toán và đối soát riêng trạng thái hàng"]
    K -->|Không| M["Mở sai lệch và giữ nguyên dấu vết gốc"]
```

## 4. Quy trình thu phí qua các điểm vận hành

### 4.1. Tiếp nhận đơn và xác nhận điều kiện gửi

Nhân viên tiếp nhận xác định bên chịu phí, phạm vi thu và hợp đồng áp dụng. Khoản tạm tính phải được phân biệt với khoản đã chốt. Nếu khối lượng hoặc kích thước chỉ được xác minh ở kho, chỉ dẫn cần nêu cách thông báo và duyệt chênh lệch sau cân đo.

Đầu ra không chỉ là nhãn “trả trước” hoặc “trả sau”, mà là chỉ dẫn có thể thực thi. Ví dụ: “Cước chiều đi do `DN-TT01` trả theo kỳ, không thu người nhận; COD 600.000 đồng do người nhận trả; phụ phí chưa duyệt không được cộng vào số tiền tài xế phải thu”.

### 4.2. Kho, chia kiện và trung chuyển

Kho quét mã để ghi nhận hàng vật lý và bàn giao trách nhiệm. Việc quét đúng kiện có thể là bằng chứng cho một mốc tính phí, nhưng **không phải mọi lần quét đều là một dịch vụ thu phí mới**.

Khi tách kiện hoặc đóng gói lại, cần xác định:

- Chỉ thay cấu trúc kiện để vận hành hay phát sinh một dịch vụ có phí đã được đặt?
- Cước tính theo vận đơn, kiện, khối lượng hay chặng?
- Ai xác nhận số đo và ai duyệt khoản tăng so với dự tính?
- Cước gốc giữ nguyên, phân bổ lại hay được thay bằng khoản khác theo quy tắc nào?

Với cước tính ở cấp vận đơn, có thể phân bổ cước xuống kiện để phân tích chi phí nhưng tổng phân bổ phải bằng cước gốc. Số phân bổ phục vụ báo cáo không tự trở thành các nghĩa vụ thu thêm tại từng kiện.

Trung chuyển giữa hai kho cũng không tự làm thay đổi người chịu phí. Bảng kê bàn giao kiện và bảng kê tiền là hai hồ sơ khác nhau; xác nhận đủ kiện không đồng nghĩa xác nhận đủ tiền.

### 4.3. Chuẩn bị và thực hiện giao

Trước khi xuất phát, nhân viên giao nhận cần thấy rõ:

- Danh sách kiện phải giao và lần giao đang thực hiện.
- Cước được phép thu từ người nhận, tách khỏi COD tiền hàng.
- Các khoản do người gửi hoặc bên thứ ba trả, có nhãn không thu tại điểm giao.
- Điều kiện giao một phần, từ chối nhận hoặc thiếu tiền, nếu hợp đồng và quy trình cho phép.
- Trạng thái dữ liệu trên thiết bị: bản chỉ dẫn nào, đã đồng bộ đến thời điểm nào.

Bằng chứng giao hàng xác nhận phạm vi kiện đã giao, người nhận, thời điểm và kết quả giao theo quy trình. Bằng chứng thu tiền phải xác nhận thêm khoản nào đã thu, số tiền, phương thức và mã tham chiếu. Một chữ ký nhận hàng không thay thế toàn bộ dữ liệu thu tiền.

Nếu khách trả ít hơn tổng yêu cầu, nhân viên không tự chia phần thiếu cho COD hay cước. Chỉ phân bổ theo chỉ dẫn được chấp thuận; nếu chưa có, ghi nhận ngoại lệ, giữ đúng trạng thái tiền chưa phân bổ và xử lý việc giao theo quy trình. Không sửa số COD xuống cho khớp số tiền đang cầm.

### 4.4. Kết ca và đối soát

Đối với tiền mặt, cần nối được các lớp bằng chứng:

1. Khoản phải thu đã giao cho nhân viên.
2. Khoản nhân viên ghi nhận thu theo vận đơn và loại nghĩa vụ.
3. Tiền bàn giao tại điểm kết ca, kèm bên giao và bên nhận.
4. Kết quả đối soát và phân bổ vào cước, COD hoặc tiền chưa rõ mục đích.

Đối với thanh toán điện tử, mã giao dịch phải được đối chiếu với nguồn xác nhận có thẩm quyền của kênh thu. Ảnh chụp màn hình từ người trả không tự thay thế xác nhận giao dịch thành công.

Đối với trả sau theo kỳ, hàng có thể đã giao nhưng khoản phí vẫn đang chờ đến hạn hoặc chờ bảng kê. Không gọi mọi khoản chưa thu tiền là “quá hạn”. Cần có hạn thanh toán và điều kiện công nhận bảng kê theo hợp đồng.

## 5. Tách trạng thái dịch vụ, nghĩa vụ phí và dòng tiền

Một trạng thái chung như “hoàn tất” không đủ để theo dõi tất cả nghĩa vụ. Nên mô tả các trục độc lập và quan hệ kiểm soát giữa chúng.

| Trục theo dõi | Trạng thái ví dụ | Bằng chứng để chuyển |
|---|---|---|
| Hàng hóa | Đã nhận kho, đang vận chuyển, giao một phần, đã giao, đang hoàn | Nhật ký quét, biên bản bàn giao, kết quả từng lần giao, bằng chứng giao hàng |
| Khoản phí | Tạm tính, đã chốt, chờ duyệt điều chỉnh, bị hủy hoặc được điều chỉnh | Hợp đồng, số đo đã xác nhận, sự kiện phát sinh phí, phê duyệt |
| Tiến độ thanh toán | Chưa đến hạn, đến hạn chưa thu, đã thu một phần, đã thu đủ | Hạn thanh toán, phân bổ các giao dịch thu và hoàn hợp lệ |
| Đối soát | Chưa đối soát, khớp, lệch, đang xử lý, đã giải quyết | Bảng kê, giao dịch thu, biên nhận bàn giao tiền và kết luận xử lý |

Các nhãn chỉ là ví dụ. Khi triển khai, phải định nghĩa rõ sự kiện vào, điều kiện ra và người có quyền xử lý từng trạng thái. “Đã thu” cũng cần phân biệt nhân viên báo thu, giao dịch đã xác nhận hay đơn vị đã nhận bàn giao tiền.

### 5.1. Các bất biến kiểm soát

- Mỗi khoản phí có bên chịu hợp lệ cho phần nghĩa vụ đang còn hiệu lực. Nếu chia trách nhiệm, các phần phải có số tiền hoặc quy tắc phân chia rõ và tổng không vượt nghĩa vụ.
- Một khoản thu không được dùng toàn bộ để tất toán hai nghĩa vụ khác nhau.
- Không được tính cước nguyên vận đơn lần nữa chỉ vì phát sinh một bản ghi quét hoặc một lần giao bổ sung.
- Không tự chuyển người chịu phí khi bên ban đầu chậm thanh toán hoặc tài khoản bị khóa.
- Không coi khoản phí đã đối soát xong chỉ vì vận đơn đã giao xong.
- Không xóa khoản thu đã xác nhận để làm mất sai lệch; hoàn tiền hoặc điều chỉnh phải có sự kiện riêng.
- Không khấu trừ COD để trả cước nếu chưa có quyền và quy tắc khấu trừ được chấp thuận.

Có thể dùng hai phép đối chiếu tách biệt:

```text
Nghĩa vụ phí hiện hành
  = Phí gốc đã chốt + Điều chỉnh tăng hợp lệ - Điều chỉnh giảm hợp lệ

Số tiền còn phải thanh toán cho khoản phí
  = Nghĩa vụ phí hiện hành - Tiền thu đã phân bổ hợp lệ + Tiền hoàn đã xác nhận
```

Trong công thức thứ hai, tiền hoàn là phần hoàn lại của chính khoản thu đã phân bổ cho khoản phí đó. Không cộng hoàn COD vào công thức cước. Nếu khoản thu và khoản hoàn đã được biểu diễn bằng số thu ròng thì không cộng hoàn thêm lần nữa.

Kết quả dương là phần còn phải thu theo nghĩa vụ hiện hành. Kết quả âm là phần thu vượt cần xử lý, không phải lý do tự phát sinh phí mới. Khi hủy toàn bộ một khoản đã thu, nghĩa vụ có thể về 0 nhưng tiền chưa được hoàn ngay; hệ thống phải còn nhìn thấy khoản phải hoàn.

## 6. Ví dụ hoàn chỉnh: bên thứ ba trả cước, người nhận trả COD

### 6.1. Dữ kiện và quy tắc giả định

Người gửi `SHOP-61` tạo đơn hàng `DH-601`, dùng vận đơn `VD-601` gồm hai kiện `K-601A` và `K-601B`. Bên tài trợ `DN-TT01` đã được xác nhận quyền thanh toán cho vận đơn này.

| Thành phần | Quy định của tình huống |
|---|---|
| Cước chiều đi | 48.000 đồng cho cả vận đơn, do `DN-TT01` trả sau theo kỳ |
| Phí đóng gói | 12.000 đồng cho cả vận đơn, do `SHOP-61` trả trước |
| COD tiền hàng | 600.000 đồng, thu từ người nhận, chuyển cho `SHOP-61` theo quy trình COD |
| Phí dịch vụ COD | 6.000 đồng cho vận đơn hoàn tất đủ COD, do `SHOP-61` trả sau |
| Giao một phần | Được phép theo chỉ dẫn đã duyệt; COD của A là 360.000 đồng, của B là 240.000 đồng |
| Cước chiều đi khi giao một phần | Không tính lại 48.000 đồng ở từng lần giao |
| Giao lại kiện B | Lần giao lại đầu tiên trong tình huống này không có phụ phí |
| Cơ chế khấu trừ | Không cho phép lấy COD để bù cước hoặc phí dịch vụ COD |

Trong nhánh này, điều kiện “đủ COD” để chốt phí dịch vụ được xét theo bằng chứng giao đủ hai kiện và các khoản thu từ người nhận đã được xác minh hợp lệ, không đợi kết ca. Điều đó không có nghĩa tiền đã được bàn giao đủ hoặc đã được quyết toán cho SHOP-61.

Tình huống chưa xét hàng hoàn, thuế hoặc các khoản khác. Nếu kiện B chuyển sang hoàn thay vì giao thành công, phải mở nhánh quy tắc hoàn riêng, không lấy kết quả bên dưới làm đáp án cho nhánh khác.

### 6.2. Diễn biến

1. Tại điểm gửi, `SHOP-61` trả đủ 12.000 đồng phí đóng gói và nhận biên nhận. Cước 48.000 đồng được chốt vào tài khoản `DN-TT01`, chưa đến hạn theo kỳ.
2. Kho nhận cả hai kiện. Máy quét gửi lại cùng một sự kiện nhận kiện A hai lần do kết nối chập chờn. Hệ thống nhận biết đó là một sự kiện được gửi lại, không sinh thêm cước.
3. Ở `LG-01`, người nhận chấp thuận nhận kiện A trước. Có bằng chứng giao A và ghi nhận thu COD 360.000 đồng. Kiện B chưa giao, lý do được ghi đúng thực tế.
4. Ở `LG-02`, kiện B được giao và thu COD 240.000 đồng. Nhân viên thực hiện khi mất mạng, lưu sự kiện và chỉ dẫn đang sử dụng trên thiết bị theo quy trình ngoại tuyến được cho phép.
5. Thiết bị đồng bộ muộn bản ghi `LG-02`. Hệ thống kiểm tra trùng và tính hợp lệ trước khi cập nhật. Cước vận đơn vẫn là 48.000 đồng; phí dịch vụ COD 6.000 đồng được chốt khi đã đủ điều kiện.
6. Khi kết ca, nhân viên chỉ bàn giao 590.000 đồng tiền mặt dù các bản ghi thu của hai lần giao cộng lại là 600.000 đồng.

### 6.3. Kết quả phải nhìn thấy

| Đối tượng theo dõi | Kết quả |
|---|---|
| Hàng hóa | Hai kiện đã giao, có bằng chứng riêng cho từng lần giao |
| Phí đóng gói | `SHOP-61` đã thanh toán đủ 12.000 đồng, không thu lại ở người nhận |
| Cước chiều đi | `DN-TT01` chịu 48.000 đồng, ghi vào đúng bảng kê, không phải 96.000 đồng |
| Phí dịch vụ COD | `SHOP-61` chịu 6.000 đồng theo kỳ khi điều kiện hoàn tất đã đạt |
| COD nhân viên báo thu | 360.000 + 240.000 = 600.000 đồng |
| COD bàn giao tiền mặt | 590.000 đồng |
| Lệch bàn giao tiền | Thiếu 10.000 đồng so với số báo thu; mở hồ sơ xử lý sai lệch |

Không sửa COD của kiện B thành 230.000 đồng để bảng kê khớp 590.000 đồng. Cũng không tự giảm số chuyển cho `SHOP-61` thêm 10.000 đồng hoặc thu bù từ người nhận khi chưa có căn cứ xử lý. Kết quả cuối cùng của khoản thiếu phụ thuộc việc kiểm tra biên nhận, giao dịch, tiền bàn giao và kết luận được phê duyệt.

Trong khi xử lý lệch tiền, trạng thái hàng có thể vẫn là đã giao. Trạng thái đối soát tiền phải là lệch hoặc đang xử lý. Nghĩa vụ cước của `DN-TT01` không bị đổi sang `SHOP-61` để “bù” cho khoản thiếu COD.

Tổng phí logistics của tình huống là 48.000 + 12.000 + 6.000 = **66.000 đồng**. Tổng COD tiền hàng là **600.000 đồng**, không phải 666.000 đồng. Hai con số có mục đích khác nhau và không được cộng thành một số liệu doanh thu hoặc một khoản phải thu duy nhất.

### 6.4. Sản phẩm đặc tả đầu-cuối

Các bảng ở 6.1 và 6.3 là đầu vào hợp đồng và kết quả đối soát của cùng một nhánh; bảng dưới đây là bộ quy tắc giao cho nhóm triển khai và nghiệm thu. Tất cả số tiền tính bằng đồng. Mã khoản phí chỉ dùng trong tình huống này, không phải mã giao dịch tiền.

| Mã nghĩa vụ | Phạm vi, căn cứ phát sinh | Bên chịu hoặc nghĩa vụ thu hộ | Chỉ dẫn và kết quả cuối nhánh |
|---|---|---|---|
| PH-601-DI | Một cước cho VD-601, chốt khi tiếp nhận theo hợp đồng đã xác nhận | DN-TT01 | 48.000 trả sau; không xuất thành khoản phải thu tại LG-01 hoặc LG-02 |
| PH-601-GOI | Dịch vụ đóng gói cả vận đơn đã đặt tại điểm gửi | SHOP-61 | 12.000 trả trước; gắn biên nhận, số dư phí bằng 0 |
| PH-601-COD | Dịch vụ thu hộ của vận đơn khi hoàn tất đủ COD theo điều kiện giả định | SHOP-61 | 6.000 trả sau; không khấu trừ từ tiền hàng, không chốt lại do gửi lại LG-02 |
| TH-601-A | COD phần kiện K-601A theo chỉ dẫn chia tiền đã duyệt | Thu người nhận, thụ hưởng SHOP-61 | Báo thu 360.000 tại LG-01; gắn giao dịch và bằng chứng giao A |
| TH-601-B | COD phần kiện K-601B theo chỉ dẫn chia tiền đã duyệt | Thu người nhận, thụ hưởng SHOP-61 | Báo thu 240.000 tại LG-02; đồng bộ muộn không nhân đôi khoản thu |
| DS-601 | Đối chiếu tổng báo thu với biên nhận kết ca của hai lần giao | Hồ sơ sai lệch, không phải khoản phí mới | 600.000 báo thu so với 590.000 bàn giao: thiếu 10.000; chờ kết luận, chưa coi tiền COD đã đối soát khớp |

Một số tiêu chí Given–When–Then dùng trực tiếp với sản phẩm này:

- **AC-01:** Cho trước PH-601-DI thuộc DN-TT01 và PH-601-GOI đã thu đủ, khi phát hành chỉ dẫn LG-01, thì phần cước thu người nhận bằng 0, COD cần thu cho A bằng 360.000; không cộng cả cước đi và đóng gói vào COD.
- **AC-02:** Cho trước bằng chứng giao A và chỉ dẫn giao một phần hợp lệ, khi xác nhận LG-01, thì vận đơn là giao một phần, COD còn phải thu người nhận 240.000 và PH-601-DI vẫn 48.000 cho cả vận đơn.
- **AC-03:** Cho trước thiết bị có quyền dùng chỉ dẫn ngoại tuyến còn hiệu lực cho LG-02, khi cùng sự kiện thu B được gửi hai lần với cùng định danh và cùng nội dung, thì chỉ một tác động thu 240.000 được công nhận; lưu dấu vết gửi lại. Nếu nội dung khác nhau thì chuyển nhánh xung đột để xác minh.
- **AC-04:** Cho trước hai khoản báo thu COD hợp lệ cộng 600.000, khi xác nhận bàn giao tiền mặt 590.000, thì mở DS-601 thiếu 10.000 và giữ nguyên cả TH-601-A, TH-601-B; không sửa COD, không ghi khớp và không chuyển trách nhiệm cước để che lệch.

**Vì sao thiết kế như vậy:**

1. **Khóa trách nhiệm ở cấp nghĩa vụ:** PH-601-DI, PH-601-GOI và PH-601-COD có ba căn cứ thu khác nhau; một nhãn người trả ở đầu vận đơn không thể đại diện đúng cho cả ba. TH-601-A/B tách riêng giúp tiền hàng không bị ghi thành phí.
2. **Giữ phạm vi vận đơn và phạm vi lần giao riêng:** cước đi chỉ có một nghĩa vụ, trong khi POD và COD có thể chia theo kiện/lần giao. Nhờ vậy giao một phần không làm cước thành 96.000 đồng.
3. **Phân biệt thời điểm xảy ra với thời điểm nhận:** bản ghi ngoại tuyến được kiểm tra theo chỉ dẫn hợp lệ tại thời điểm tác nghiệp và bằng chứng liên quan, không theo thứ tự gói tin đến; trạng thái đã giao không bị bản đang giao đến muộn làm lùi.
4. **Tách thu, bàn giao và đối soát:** 600.000 là số báo thu, không phải số tiền kho quỹ đã nhận. Khoản thiếu 10.000 phải được xác minh từ chứng từ và chuỗi giữ tiền, chưa đủ căn cứ quy trách nhiệm cuối cùng cho cá nhân hoặc giảm quyền lợi SHOP-61.

**Nhánh biên chưa đủ chứng cứ:** nếu giao dịch COD của B đến trước POD, lưu khoản báo thu liên kết LG-02 ở trạng thái chờ xác minh bộ chứng từ; chưa kết luận B đã giao hoặc phí dịch vụ COD đủ điều kiện chốt chỉ dựa trên khoản tiền đó. Khi POD hợp lệ tới, đánh giá lại điều kiện theo sự kiện thực tế; nếu chỉ dẫn ngoại tuyến hết hiệu lực hoặc có xung đột, chuyển người có thẩm quyền xử lý thay vì tự thu thêm hay tự xóa khoản thu.

## 7. Các ngoại lệ dễ làm thu sai người hoặc thu trùng

### 7.1. Quét trùng và gửi lại bản ghi thu

Cần phân biệt một sự kiện được gửi lại với hai sự kiện nghiệp vụ độc lập. Cùng mã kiện xuất hiện nhiều lần trong ngày chưa đủ để coi là trùng: kiện có thể thực sự được nhận tại kho rồi được xuất đi.

Đối với sự kiện thu tiền, cần giữ mã giao dịch hoặc định danh sự kiện ổn định qua các lần gửi lại, gắn với loại nghĩa vụ và phạm vi vận đơn. Khi nhận lại cùng sự kiện, kết quả không được tăng tổng tiền đã thu. Nếu hai bản ghi cùng định danh nhưng khác số tiền, đó là xung đột cần kiểm tra, không phải chọn ngẫu nhiên một bản hoặc cộng cả hai.

### 7.2. Cập nhật sai thứ tự

Ví dụ bản ghi thu tiền đến trước bằng chứng giao vì thiết bị đồng bộ từng phần. Không được xóa khoản thu hợp lệ chỉ vì chưa thấy bằng chứng giao, cũng không tự tạo bằng chứng giao để làm đủ bộ.

Cần lưu riêng thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận bản ghi. Bản ghi chưa đủ chứng cứ liên kết có thể chờ xác minh hoặc chờ bổ sung; trạng thái tổng hợp chỉ được chuyển khi thỏa điều kiện. Một bản ghi “đang giao” đến muộn không được làm lùi trạng thái “đã giao” đã được xác nhận, trừ khi có quy trình sửa sai rõ ràng.

### 7.3. Mất kết nối tại điểm giao

Quy trình cần quy định thiết bị được phép làm gì khi ngoại tuyến, dựa trên bản chỉ dẫn nào và trong thời hạn nào. Nếu chỉ dẫn hết hiệu lực hoặc chưa được tải đủ, không để nhân viên tự đoán số tiền.

Trong thời gian ngoại tuyến, phải ngăn thu lại ở thiết bị khác theo chính sách điều phối đã chọn hoặc có bước kiểm tra bắt buộc trước khi thu. Chỉ chống trùng khi đồng bộ là chưa đủ để ngăn khách thực tế trả hai lần. Nếu vẫn phát sinh hai khoản thu thật, ghi nhận cả hai giao dịch và mở xử lý thu vượt; không xóa một giao dịch chỉ để số dư nhìn có vẻ đúng.

Khi có yêu cầu đổi bên chịu phí trong lúc thiết bị đang ngoại tuyến, không giả định tài xế đã nhận thay đổi. Cần xác nhận thu hồi hoặc thay thế chỉ dẫn cũ trước khi áp dụng một chỉ dẫn có thể khiến cùng khoản phí bị thu ở hai bên.

### 7.4. Người nhận từ chối trả cước

Trước hết kiểm tra khoản cước đó có thực sự do người nhận chịu không, số tiền đã chốt và chỉ dẫn đã được thông báo ra sao. Nếu chỉ dẫn sai, phải sửa bằng quy trình có thẩm quyền. Nếu chỉ dẫn đúng nhưng người nhận không trả, ghi lý do và áp dụng nhánh giao hoặc không giao đã được chấp thuận.

Không dùng một mã “khách từ chối nhận” cho mọi trường hợp, vì từ chối hàng, tranh chấp cước và chưa xác minh thanh toán có ý nghĩa vận hành khác nhau. Cũng không chuyển khoản cước sang người gửi chỉ bằng một thao tác đổi nhãn sau khi tài xế về kho.

### 7.5. Bên thứ ba hết hạn hoặc vượt phạm vi thanh toán

Nếu trạng thái tài khoản thay đổi sau khi khoản phí đã được chấp nhận hợp lệ, cần phân biệt nghĩa vụ cũ với yêu cầu sử dụng tài khoản cho vận đơn mới. Không tự hồi tố hủy trách nhiệm cho mọi khoản đang chờ đối soát.

Nếu phát hiện ngay từ đầu tài khoản không đủ điều kiện, giữ khoản chưa được chấp thuận ở trạng thái chờ xử lý. Chỉ chuyển sang người gửi hoặc người nhận khi có căn cứ mới hợp lệ và chỉ dẫn thu tương ứng đã được cập nhật đến các điểm vận hành liên quan.

### 7.6. Giao lại, hoàn hàng và hủy phí sau thu

Một lần giao không thành công chỉ sinh phụ phí khi thỏa điều kiện hợp đồng. Cần xác minh nguyên nhân, lần giao thực sự đã diễn ra, bằng chứng và phạm vi miễn phí. Không lấy số lượng bản ghi kết quả giao làm số lần được tính phí nếu có gửi lại dữ liệu.

Với hàng hoàn, tách cước chiều đi, cước hoàn và khoản COD không còn cần thu. Bên chịu cước hoàn có thể khác bên chịu cước đi. Nếu một khoản đã thu được giảm hoặc hủy, cần thể hiện cả nghĩa vụ điều chỉnh và tiền phải hoàn; việc sửa khoản phí về 0 không chứng minh tiền đã đến lại người trả.

## 8. Hồ sơ đối soát và giới hạn truy cập

Một dòng bảng kê cước hữu ích cần nối được: bên chịu phí, kỳ thanh toán, vận đơn, loại phí, số tiền đã chốt, điều chỉnh, đã thu, còn phải thu và tham chiếu chứng từ. Nếu một vận đơn có nhiều bên chịu phí, mỗi bên chỉ xuất hiện với phần trách nhiệm của mình.

Bảng kê COD cần tách ít nhất số phải thu theo chỉ dẫn, số báo thu, số đã xác nhận, số bàn giao, chênh lệch và nghĩa vụ quyết toán cho bên thụ hưởng theo hợp đồng. Không dùng bảng kê cước làm thay bảng kê COD.

Khi chuyển chỉ dẫn người chịu phí, hồ sơ cần có:

- Khoản phí và số tiền bị tác động, không chỉ mã vận đơn.
- Bên chịu cũ, bên chịu mới, thời điểm hiệu lực và người phê duyệt có quyền.
- Căn cứ chấp thuận của các bên cần thiết theo hợp đồng.
- Tình trạng thu trước đó: chưa thu, đã thu một phần hay đã thu đủ.
- Cách xử lý khoản đã thu, bảng kê đã lập và thông báo tác nghiệp đang lưu trên thiết bị.

Nhân viên kho cần biết điều kiện được tiếp tục xử lý, không nhất thiết xem giá trị COD hoặc toàn bộ hợp đồng. Nhân viên giao nhận cần đúng số tiền được phép thu ở điểm giao. Nhóm đối soát cần chứng từ và dữ liệu tiền trong phạm vi nhiệm vụ. Bên tài trợ chỉ được nhận phần hồ sơ đã được phép chia sẻ, không mặc nhiên xem toàn bộ thông tin người nhận hoặc doanh số tiền hàng của người gửi.

Các thay đổi quan trọng phải có lịch sử để truy ngược ai đã thay, thay gì, vì sao và dựa vào chứng cứ nào. Lịch sử này phục vụ xác minh nghiệp vụ; không phải lý do thu thập thêm dữ liệu cá nhân không cần thiết.

## 9. Tiêu chí nghiệm thu theo rủi ro vận hành

Các tiêu chí dưới đây dùng dữ liệu giả định của bài. Khi áp dụng cho đơn vị thực tế, thay các điều kiện hợp đồng bằng điều kiện đã được duyệt, không chỉ đổi số tiền.

| Mã | Đầu vào hoặc sự kiện | Kết quả bắt buộc |
|---|---|---|
| NT-01 | `VD-601` có cước đi 48.000 đồng do `DN-TT01` chịu và COD 600.000 đồng | Chỉ dẫn giao không yêu cầu người nhận trả cước đi; COD hiển thị riêng |
| NT-02 | Tài khoản bên thứ ba chưa được xác nhận cho dịch vụ | Không tự chuyển người chịu sang người nhận; khoản phí chờ xử lý theo nhánh đã duyệt |
| NT-03 | Phí đóng gói 12.000 đồng đã thu người gửi | Các lần quét kho và giao không tạo thêm yêu cầu thu khoản này |
| NT-04 | Cùng sự kiện nhận kho kiện A được gửi hai lần | Có thể truy ra bản gửi lại; chỉ có một tác động nghiệp vụ, cước đi vẫn 48.000 đồng |
| NT-05 | Giao A, thu COD 360.000 đồng với chỉ dẫn giao một phần hợp lệ | A đã giao, B chưa giao; COD còn phải thu 240.000 đồng; không thu lại cước đi |
| NT-06 | Giao B ngoại tuyến rồi đồng bộ đúng sự kiện hai lần | Chỉ ghi nhận một kết quả giao và một khoản COD 240.000 đồng; giữ thông tin thời điểm xảy ra và thời điểm nhận |
| NT-07 | Một bản ghi “đang giao” đến sau bằng chứng giao B đã xác nhận | Không tự làm lùi trạng thái giao hoặc mở lại khoản COD phải thu |
| NT-08 | Hai bản cùng định danh thu tiền nhưng khác số tiền | Có ngoại lệ xung đột, không cộng cả hai và không âm thầm ghi đè |
| NT-09 | Báo thu COD 600.000 đồng, bàn giao tiền mặt 590.000 đồng | Chênh 10.000 đồng được hiển thị; không sửa COD gốc, không đổi bên chịu cước |
| NT-10 | Thay biểu phí sau khi cước vận đơn đã chốt | Khoản 48.000 đồng giữ căn cứ cũ; chỉ đổi khi có quy trình điều chỉnh hợp lệ |
| NT-11 | Đề nghị chuyển một khoản đã thu từ người nhận sang người gửi | Không tất toán kép; cần phê duyệt, xử lý tiền đã thu và cập nhật chỉ dẫn còn hiệu lực |
| NT-12 | Bảng kê trả sau chưa đến hạn | Không gắn “quá hạn”; vẫn truy được số tiền và bên chịu theo kỳ |
| NT-13 | Có hai khoản thu thật cho cùng nghĩa vụ do phối hợp ngoại tuyến sai | Giữ cả hai bằng chứng thu, hiển thị phần thu vượt và theo dõi xử lý hoàn, không xóa một khoản |
| NT-14 | Đề nghị lấy COD để trừ 6.000 đồng phí dịch vụ trong tình huống này | Không thực hiện vì không có cơ chế khấu trừ được cho phép |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn “người nhận trả” cho toàn vận đơn vì người nhận ký POD | Đồng nhất nhận hàng với chấp nhận phí; thu sai cả khoản bên thứ ba đã chịu | Sai: POD làm đổi DN-TT01 thành người nhận. Đúng: giữ PH-601-DI thuộc DN-TT01; POD chỉ chứng minh phần hàng đã giao, thay bên chịu cần căn cứ và phê duyệt riêng |
| Ghi tổng 842.000 là COD dù gồm COD 800.000 và cước 42.000 | Không tách loại nghĩa vụ; bảng kê tiền hàng và số phải chuyển người gửi đều sai | Tạo hai nghĩa vụ, hai phần phân bổ có tham chiếu cùng giao dịch nếu thu chung; kiểm tra tổng phân bổ bằng tiền thực nhận khi đã phân bổ hết |
| Mỗi lần giao hoặc quét lại đều sinh thêm cước nguyên vận đơn | Dùng số bản ghi thay phạm vi tính phí; khách bị đòi hai lần 48.000 | Gắn cước với mã nghĩa vụ cấp vận đơn; chỉ tạo phí giao lại khi có điều kiện hợp đồng và lần giao thực sự đủ bằng chứng |
| Cộng lại giao dịch ngoại tuyến khi thiết bị gửi lần hai | Nhầm gửi lại dữ liệu với trả tiền lần hai; số báo thu tăng giả | Giữ định danh sự kiện ổn định qua gửi lại; cùng định danh/cùng nội dung chỉ có một tác động; khác nội dung mở xung đột. Hai giao dịch trả thật phải được giữ và xử lý thu vượt |
| Đánh “đã giao, đã thu đủ” vì đã thấy dòng tiền tới trước POD | Gom trục hàng và tiền; thiếu bằng chứng giao vẫn chốt dịch vụ | Lưu sự kiện tiền chờ liên kết chứng từ; chỉ chốt trạng thái hàng và phí có điều kiện khi đủ POD. Bản đang giao đến muộn không tự làm lùi kết quả đã xác nhận |
| Đổi COD 600.000 thành 590.000 để khớp tiền bàn giao | Che chênh lệch 10.000 và làm sai nghĩa vụ với bên thụ hưởng | Giữ số báo thu 600.000, biên nhận bàn giao 590.000; mở hồ sơ sai lệch, phân công xác minh và lưu kết luận riêng; không bù cước bằng COD khi chưa được phép |
| Sửa khoản đã thu về 0 rồi đánh “đã hoàn”, hoặc đổi bên chịu để đóng hồ sơ | Sửa nghĩa vụ không phải hoàn tiền; có thể che khoản phải hoàn hoặc tạo tất toán kép | Tách điều chỉnh phí, giao dịch hoàn đã xác nhận và thay đổi người chịu có phê duyệt. Đối chiếu số dư và cập nhật chỉ dẫn tại thiết bị trước khi cho phép thu từ bên mới |

## Bài thực hành

Bốn bài độc lập dưới đây dùng các hợp đồng giả định riêng, không cộng số tiền hay tái sử dụng kết luận giữa các bài. Mọi khoản tính bằng đồng, không xét thuế và không có khoản ngoài dữ kiện.

### Bài 1 — Phân công bên chịu và số phải thu

**Đầu vào:** VD-710 có cước đi 80.000 do DN-710 trả cuối kỳ, phí đóng gói 20.000 do SHOP-710 trả trước và đã có biên nhận đủ. COD tiền hàng 1.200.000 thu người nhận; phí dịch vụ COD 8.000 do SHOP-710 trả cuối kỳ khi thu đủ COD. Giao toàn bộ thành công, COD đã thu đủ; không cho phép khấu trừ COD để trả phí.

**Đầu ra:** lập bảng bốn nghĩa vụ với bên chịu/thụ hưởng, số tiền, thời điểm thu và số còn phải trả phí sau giao; tính số được phép thu ở người nhận và tổng phí logistics. Nêu liệu tài xế có được đòi thêm 108.000 từ người nhận không.

### Bài 2 — Giao một phần, gửi lại và dữ liệu sai thứ tự

**Đầu vào:** VD-720 có hai kiện A/B; cước đi 50.000 cho cả vận đơn do bên tài trợ trả sau, không có phụ phí. COD 500.000 được duyệt chia A 200.000 và B 300.000. Thiết bị được dùng ngoại tuyến với chỉ dẫn v2 còn hiệu lực, có phân công độc quyền thu trong thời gian đó. Không có giao dịch trả thật thứ hai. Hệ thống nhận các bản ghi theo thứ tự dưới đây; chứng từ không xung đột, chỉ đến trễ.

| Thứ tự nhận | Bản ghi |
|---|---|
| 1 | POD-A hợp lệ cho lần giao 1 |
| 2 | TX-A: báo thu COD A 200.000, chứng từ thu hợp lệ |
| 3 | TX-B: báo thu COD B 300.000 ở lần giao 2 ngoại tuyến, chứng từ thu hợp lệ |
| 4 | TX-B gửi lại cùng định danh, cùng số tiền và cùng nội dung |
| 5 | POD-B hợp lệ của lần giao 2 tới muộn |
| 6 | Bản ghi “đang giao B” có thời điểm nghiệp vụ trước POD-B nhưng tới sau cùng |

**Đầu ra:** chỉ rõ tác động của từng dòng đối với hàng, tiền báo thu và kiểm tra chứng từ. Nêu trạng thái sau dòng 4, sau dòng 6; tổng COD báo thu, tổng cước và việc có được kết luận đối soát tiền khớp khi chưa có biên nhận bàn giao hay không.

### Bài 3 — Điều chỉnh nghĩa vụ và tiền phải hoàn

**Đầu vào:** VD-730 có một cước 70.000 do người nhận chịu, đã thu và xác nhận đủ 70.000. Phê duyệt hợp lệ giảm nghĩa vụ còn 50.000. Đã hoàn lại đúng khoản cước này 10.000, có xác nhận người nhận tiền hoàn. COD 400.000 của vận đơn là nghĩa vụ khác, chưa được thu; không cho phép bù trừ giữa COD và cước. Chưa có phê duyệt thay người chịu.

**Đầu ra:** dùng công thức ở mục 5 tính số dư cước, xác định còn phải thu hay phải hoàn bao nhiêu và giữ trạng thái COD ra sao. Viết một tiêu chí Given–When–Then ngăn hệ thống đánh “hoàn đủ” chỉ vì đã giảm phí. Đánh giá yêu cầu tự chuyển cước sang người gửi để đóng hồ sơ.

### Bài 4 — Đặc tả tổng hợp trách nhiệm và đối soát

**Đầu vào:** VD-740 gồm một kiện. DN-740 đã nhận chịu cước đi 60.000 theo kỳ tại mốc tiếp nhận hợp lệ; việc khóa tài khoản sau đó chỉ chặn vận đơn mới, không hồi tố nghĩa vụ cũ. SHOP-740 đã trả phí đóng gói 15.000. Hợp đồng quy định phụ phí giao lại 10.000 do SHOP-740 chịu nếu lần giao trước thực sự thất bại vì nguyên nhân thuộc phạm vi tính phí và có bằng chứng. Lần giao 1 đủ điều kiện này, nhưng cùng bản ghi kết quả được gửi hai lần. Lần giao 2 có POD hợp lệ, thu COD 900.000 cho SHOP-740; nhân viên báo thu đủ nhưng bàn giao tiền mặt 890.000. Không có phí dịch vụ COD, không cho khấu trừ hoặc đổi người chịu khi chưa có phê duyệt mới.

**Đầu ra:** lập bảng ba khoản phí và một nghĩa vụ COD với số tiền/bên chịu/bằng chứng/trạng thái; tính chênh lệch bàn giao. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ tài khoản bị khóa, gửi lại kết quả lần giao, giao/thu COD và lệch tiền. Nêu hồ sơ cần xác minh và dữ liệu tối thiểu được chia sẻ cho DN-740, không gửi toàn bộ bảng kê COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng nghĩa vụ sau khi giao và ghi nhận thu đủ COD:

| Nghĩa vụ | Bên chịu hoặc thụ hưởng | Số tiền | Thu khi nào | Số dư phí |
|---|---|---|---|---|
| Cước đi | DN-710 chịu | 80.000 | Theo kỳ | 80.000 chưa thu |
| Đóng gói | SHOP-710 chịu | 20.000 | Trả trước, đã có biên nhận | 0 |
| Phí dịch vụ COD | SHOP-710 chịu | 8.000 | Theo kỳ, đã đủ điều kiện phát sinh | 8.000 chưa thu |
| COD tiền hàng | Thu người nhận, SHOP-710 thụ hưởng | 1.200.000 | Tại giao, đã thu đủ theo đề | Không phải số dư phí; chờ chứng từ quyết toán riêng |

Tổng phí logistics là 108.000; SHOP-710 còn phải thanh toán phí 8.000, DN-710 còn 80.000 nhưng chưa mặc nhiên quá hạn. Tài xế chỉ được thu 1.200.000 ở người nhận, không thêm 108.000 vì không khoản phí nào của bài giao trách nhiệm cho người nhận. Thu đủ từ người nhận không tự chứng minh tiền đã chuyển cho SHOP-710.

**Bài 2.** Dòng 1 chứng minh A đã giao; B chưa giao, vận đơn giao một phần. Dòng 2 cộng một khoản báo thu 200.000. Dòng 3 lưu TX-B 300.000 có chứng từ thu, tổng báo thu 500.000 nhưng còn chờ POD-B để hoàn tất kiểm tra liên kết; chưa kết luận B đã giao. Dòng 4 là gửi lại nên không tăng tiền hoặc cước: sau dòng này vẫn giao một phần theo bộ bằng chứng đã nhận, tổng báo thu 500.000 và bộ chứng từ B còn thiếu POD. Dòng 5 bổ sung bằng chứng giao B, cả hai kiện đã giao; hết phần COD chưa ghi nhận thu, nhưng chưa kết luận bàn giao tiền khớp. Dòng 6 chỉ bổ sung lịch sử trước khi giao B, không làm lùi trạng thái. Cuối cùng COD báo thu 500.000, cước đi 50.000 do bên tài trợ chịu; chưa có biên nhận bàn giao thì đối soát tiền còn chờ chứng cứ, không được gắn khớp chỉ dựa báo thu.

**Bài 3.** Nghĩa vụ hiện hành 50.000; số dư = 50.000 − 70.000 + 10.000 = −10.000. Còn phải hoàn 10.000 cước cho người đã trả, không phải thu thêm; COD 400.000 vẫn chưa thu, không giảm thành 390.000. Tiêu chí mẫu: Cho trước đã thu cước 70.000 và đã duyệt giảm còn 50.000, khi mới xác nhận hoàn 10.000, thì hiển thị còn phải hoàn 10.000 và chưa đánh hoàn đủ. Vì điều chỉnh nghĩa vụ và chuyển tiền là hai sự kiện độc lập, phải chờ xác nhận hoàn thêm 10.000 mới hết số dư. Không tự chuyển cước sang người gửi khi thiếu phê duyệt; đổi nhãn cũng không làm mất khoản phải hoàn đang tồn tại.

**Bài 4.** Bảng kết quả tối thiểu:

| Nghĩa vụ | Bên chịu hoặc thụ hưởng | Số tiền và trạng thái | Bằng chứng cần nối |
|---|---|---|---|
| Cước đi | DN-740 chịu | 60.000 trả sau, chưa có tiền thanh toán trong đề | Hợp đồng, mốc chấp nhận tài khoản và dòng bảng kê |
| Đóng gói | SHOP-740 chịu | 15.000 đã thu đủ | Biên nhận tại điểm gửi |
| Giao lại | SHOP-740 chịu | 10.000 trả sau, chỉ một khoản | Bằng chứng thất bại hợp lệ của lần giao 1 và căn cứ hợp đồng; dấu vết bản gửi lại |
| COD | Người nhận trả, SHOP-740 thụ hưởng | 900.000 báo thu; 890.000 bàn giao, chờ xử lý thiếu 10.000 | POD lần giao 2, giao dịch thu, bảng kê COD và biên nhận bàn giao tiền |

Tổng phí logistics 85.000, đã thu 15.000, còn phí phải thanh toán 70.000 theo đúng bên chịu và kỳ; khoản thiếu COD không biến thành phí 10.000 mới. Bốn tiêu chí mẫu: (1) Cho trước DN-740 đã chấp nhận hợp lệ và khóa tài khoản chỉ áp dụng vận đơn mới, khi tài khoản bị khóa, thì vẫn giữ cước đi 60.000 ở DN-740, không tự chuyển người gửi/người nhận. (2) Cho trước một lần giao thất bại đủ điều kiện tính phí, khi gửi lại cùng bản ghi, thì chỉ có một phí giao lại 10.000. (3) Cho trước lần giao 2 có POD và chứng từ thu hợp lệ, khi xác nhận, thì hàng đã giao, COD báo thu 900.000 nhưng chưa gắn đối soát khớp chỉ vì giao xong. (4) Cho trước báo thu 900.000, khi xác nhận bàn giao 890.000, thì mở thiếu 10.000, giữ nguyên nghĩa vụ và không tự khấu trừ COD.

Hồ sơ xác minh gồm giao dịch thu, POD, bảng kê được giao cho nhân viên, biên nhận và chuỗi bàn giao tiền, người xử lý/lý do/kết luận được phê duyệt. Chưa đủ căn cứ quy lỗi cuối cùng cho ai. DN-740 chỉ nhận dòng cước 60.000 và tham chiếu dịch vụ được phép xem để xác minh trách nhiệm của mình; không mặc nhiên nhận COD 900.000, chứng từ tiền hàng hoặc toàn bộ thông tin người nhận.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống VD-601 cho câu 1–4; các câu này kiểm tra quy tắc, không phải bài thực hành độc lập mới.

1. Sau LG-01, người nhận còn phải trả bao nhiêu? Cước đi đã được phép thu từ người nhận chưa?
2. Nếu nhân viên quét lại kiện B tại kho vì sửa nhãn, sự kiện đó có tự tạo thêm 48.000 đồng cước không? Cần xem căn cứ nào?
3. Nếu cuối kỳ DN-TT01 chưa đến hạn thanh toán 48.000 đồng, có được đổi thành “người gửi trả” để đóng hồ sơ không?
4. TX của LG-02 đã được ghi nhận 240.000 đồng rồi được gửi lại nguyên vẹn. Tổng COD báo thu đúng là bao nhiêu? Khác gì trường hợp người nhận thực sự trả thêm 240.000 đồng bằng giao dịch khác?
5. Vì sao một POD hợp lệ không đủ chứng minh cước đã được thu đúng và bên chịu phí đã thay đổi?
6. Điều gì xảy ra nếu chỉ dẫn đổi bên chịu đã được duyệt tại trung tâm nhưng tài xế ngoại tuyến chưa xác nhận nhận bản mới?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. COD còn 240.000 đồng. Cước đi do DN-TT01 chịu, không được thu từ người nhận theo dữ kiện đã cho; việc giao A không đổi người chịu cước.
2. Không. Cần kiểm tra quy tắc tính phí, phạm vi cước và dịch vụ có thực sự phát sinh. Việc sửa nhãn hoặc gửi lại quét không phải căn cứ mặc định để thu thêm cước.
3. Không. Khoản chưa đến hạn vẫn thuộc trách nhiệm đã xác lập; việc thay bên chịu cần căn cứ và phê duyệt riêng. Chưa đến hạn khác với quá hạn hoặc mất khả năng thu.
4. Nếu chỉ gửi lại cùng khoản thu, tổng đúng vẫn là 600.000 đồng, gồm 360.000 và 240.000 đồng. Nếu có thêm khoản trả thật 240.000, tổng tiền thực nhận là 840.000 đồng: giữ cả hai giao dịch, xác minh phần vượt và xử lý hoàn hoặc phân bổ hợp lệ, không che giao dịch bằng quy tắc loại bản ghi trùng.
5. POD chứng minh phạm vi giao nhận theo quy trình, không xác nhận đầy đủ loại tiền, số tiền, giao dịch thu hoặc sự chấp thuận thay bên chịu. Phải nối chứng từ thu và căn cứ/phê duyệt đổi trách nhiệm riêng; không dùng chữ ký nhận hàng thay cả hai.
6. Không được coi chỉ dẫn cũ đã bị thu hồi tại thiết bị. Phải kiểm soát ngừng thu/chuyển chỉ dẫn và xác nhận tiếp nhận theo quy trình đã duyệt trước khi tạo khả năng thu ở bên mới; nếu đã có tiền thực thu, giữ bằng chứng và xử lý thu vượt/hoàn theo thẩm quyền, không xóa giao dịch.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản phí chỉ rõ mã nghĩa vụ, phạm vi vận đơn/kiện/lần giao và căn cứ phát sinh; quét mã đơn thuần không tạo khoản mới.
- [ ] Mỗi phần trách nhiệm có bên chịu hợp lệ, căn cứ hợp đồng/ủy quyền, mốc chọn phiên bản và người được quyền duyệt thay đổi.
- [ ] Chỉ dẫn thu tách cước, phí dịch vụ COD và COD tiền hàng; khoản người gửi hoặc bên thứ ba chịu không xuất hiện như cước thu người nhận.
- [ ] Kịch bản giao một phần xác định được kiện đã giao, kiện còn lại và phần COD tương ứng mà không nhân cước nguyên vận đơn.
- [ ] Thử gửi lại cùng định danh/cùng nội dung chỉ tạo một tác động; cùng định danh/khác nội dung phải mở xung đột; hai khoản trả thật không bị xóa như bản trùng.
- [ ] Thử bản ghi đến sai thứ tự giữ được cả thời điểm nghiệp vụ lẫn thời điểm tiếp nhận, không tự tạo POD và không làm lùi kết quả giao đã xác nhận.
- [ ] Luồng ngoại tuyến quy định hiệu lực chỉ dẫn, quyền thu, phối hợp giữa thiết bị và xác nhận thu hồi bản cũ trước khi cho thu ở bên mới.
- [ ] Đối chiếu được tiền báo thu, tiền xác nhận, tiền bàn giao và chênh lệch; ca thiếu 10.000 không sửa COD hoặc đổi người chịu phí để khớp.
- [ ] Điều chỉnh sau thu lưu khoản gốc, phê duyệt và giao dịch hoàn riêng; công thức số dư không cộng hoàn hai lần hoặc lấy hoàn COD bù cước.
- [ ] Bảng kê theo kỳ phân biệt chưa đến hạn/quá hạn, chỉ chia sẻ phần trách nhiệm và chứng từ được phép xem cho từng bên, không tự khấu trừ COD khi chưa được chấp thuận.

## Kết luận

Thu phí đúng trong logistics không chỉ là chọn một nhãn “người gửi”, “người nhận” hay “bên thứ ba”. Mỗi khoản cần có phạm vi, bên chịu, căn cứ hợp đồng, mốc chốt và bằng chứng thực hiện riêng. Dữ liệu quét giúp xác định hàng và sự kiện vận hành; bằng chứng giao xác định phần dịch vụ đã thực hiện; chứng từ thu và bảng kê xác định tiền đã đi đến đâu.

Khi ba lớp này được nối đúng nhưng không nhập làm một, doanh nghiệp có thể giao một phần, giao lại, làm việc ngoại tuyến và xử lý lệch COD mà không thu trùng, không đổi người chịu phí tùy tiện và không đánh dấu đã đối soát chỉ vì hàng đã giao.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây phục vụ đối chiếu cấu trúc điều kiện vận chuyển và chứng từ; không thay thế hợp đồng giả định của bài hoặc áp đặt điều khoản một hãng cho mọi đơn vị. Các ví dụ điều khoản theo thị trường Hoa Kỳ chỉ để học cách đọc căn cứ và ngoại lệ; khi áp dụng phải kiểm tra đúng quốc gia, dịch vụ và phiên bản điều khoản của hợp đồng.

1. [FedEx — Service Guide 2025, Terms and Conditions](https://www.fedex.com/content/dam/fedex/us-united-states/services/Service_Guide_2025.pdf): Tra phần Billing về chỉ định người gửi, người nhận hoặc bên thứ ba trả phí; dùng để đặt câu hỏi về điều kiện tài khoản và trách nhiệm khi bên được chỉ định không trả. Đây là bản tham khảo có năm xác định, không mặc định là điều khoản hiện hành cho mọi giao dịch.
2. [UPS WorldShip — Bill-To Information and Codes](https://www.ups.com/worldshiphelp/WSA/ENU/AppHelp/mergedProjects/CORE/Codes/Bill-To_Information_and_Codes.htm): Tra trường Bill Transportation To và các lựa chọn Shipper, Receiver, Third Party để đối chiếu dữ liệu chỉ định bên trả cước; phân biệt trường này với bên trả thuế/phí nhập khẩu.
3. [DHL Express — Terms and Conditions of Carriage, Hoa Kỳ](https://www.dhl.com/us-en/home/express/help-and-support/terms-and-conditions/terms-and-conditions-of-carriage.html): Tra phần 5 “Shipment Charges, Duties and Fees” để rà căn cứ tính phí và trách nhiệm khi người nhận không thanh toán; dùng như ví dụ phải đọc điều khoản, không suy diễn từ nhãn bên trả trên màn hình.
4. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cấu trúc sự kiện, định danh và thời điểm sự kiện để mô tả bằng chứng quét/bàn giao và dữ liệu đến trễ. EPCIS hỗ trợ diễn đạt sự kiện hàng hóa, không tự quyết định bên chịu phí hoặc thay thế chứng từ thu tiền.
