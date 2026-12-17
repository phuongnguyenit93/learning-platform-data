# Đối soát giao dịch ngân hàng với biên nhận và hợp đồng

> **Trọng tâm:** Đối soát phí bảo hiểm không kết thúc ở việc tìm một số tiền bằng nhau trên sao kê và trên biên nhận. BA phải chứng minh được khoản tiền thực nhận nào đã được ghi nhận một lần, đang phục vụ nghĩa vụ phí nào của hợp đồng nào, phần nào còn treo hoặc đã bị đảo, đồng thời không biến kết quả đối soát thành một quyết định bảo hiểm ngoài thẩm quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giao dịch ngân hàng, biên nhận thu phí, phân bổ phí và nghĩa vụ phí của hợp đồng.
- Xây dựng chuỗi đối chiếu ba phía có đủ định danh, trạng thái, số tiền và mốc thời gian.
- Chọn điều kiện được tự động khớp, điều kiện chỉ được gợi ý và điều kiện phải dừng để tra soát.
- Xử lý quan hệ một khoản tiền cho nhiều hợp đồng, nhiều khoản tiền cho một kỳ phí và tiền thực nhận chưa có đích phân bổ.
- Kiểm tra các đẳng thức bảo toàn tiền mà không trộn phí dịch vụ, tiền đảo và số dư kỳ trước.
- Đặc tả việc nhập lại dữ liệu, sửa phân bổ, đảo giao dịch và đóng kỳ mà không mất lịch sử.
- Bàn giao bằng chứng phí cho quản lý hợp đồng và giải quyết quyền lợi mà không suy diễn hiệu lực, người thụ hưởng hay hạn mức.

## 1. Đối soát đang trả lời câu hỏi nghiệp vụ nào?

Một khách hàng báo đã chuyển tiền. Bộ phận chăm sóc khách hàng nhìn thấy ảnh chuyển khoản, bộ phận thu phí nhìn thấy biên nhận, còn màn hình hợp đồng vẫn báo thiếu phí. Ba màn hình có thể đều hiển thị đúng những gì từng hệ thống biết nhưng chưa cùng chứng minh một sự kiện nghiệp vụ.

Câu hỏi cần trả lời không phải chỉ là “có khoản 10 triệu đồng không?”, mà là:

1. Tiền đã đến đúng tài khoản thu được phép của doanh nghiệp hay mới có lệnh chuyển?
2. Dòng ngân hàng đó đã xuất hiện trong một nguồn dữ liệu khác chưa?
3. Biên nhận nào ghi nhận khoản thu đó và có còn hiệu lực không?
4. Phân bổ nào nối khoản thu tới đúng hợp đồng, đúng kỳ phí và đúng loại nghĩa vụ?
5. Có khoản đảo, hoàn, sửa sai hoặc chênh lệch chưa được phản ánh không?
6. Kết quả này cho phép cập nhật điều gì, và việc gì vẫn phải do nghiệp vụ hợp đồng quyết định?

**Đối soát ba phía** trong bài là việc nối và kiểm tra **dòng tiền ngân hàng → biên nhận thu phí → nghĩa vụ phí của hợp đồng**, thông qua các bản ghi phân bổ. Đó là một thiết kế nghiệp vụ minh họa, không phải tên gọi bắt buộc của một hệ thống hay quy trình pháp luật.

Luật Kinh doanh bảo hiểm tách nội dung hợp đồng, bằng chứng giao kết và nghĩa vụ cấp hóa đơn thu phí thành những nội dung riêng. Vì vậy, không nên coi một biên nhận vận hành là bằng chứng đủ cho mọi kết luận về hợp đồng hoặc là hóa đơn trong mọi trường hợp. Xem Điều 17, 18 và 20 của [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Bài tập trung vào phân tích nghiệp vụ thu và phân bổ phí bảo hiểm. Các phương pháp BA cơ bản, cách hạch toán chi tiết theo chế độ kế toán, thiết kế giao thức kết nối ngân hàng và việc xử lý tranh chấp thực tế không được thay thế bằng các ví dụ trong bài.

## 2. Bốn đối tượng phải giữ riêng

### 2.1. Giao dịch ngân hàng

Đây là biến động tiền được xác nhận theo nguồn ngân hàng và thỏa thuận cung cấp dữ liệu. Một thông báo ghi Có, một dòng sao kê và một bản tin kết nối có thể cùng mô tả **một** giao dịch chứ không phải ba lần thu.

Cần phân biệt:

- Bản tin thông báo hoặc tệp nhập là **sự kiện dữ liệu đầu vào**.
- Giao dịch ngân hàng là **sự kiện tài chính mà các bản tin đề cập**.
- Dòng điều chỉnh hoặc ghi Nợ đảo là **sự kiện tài chính liên quan**, không phải lý do để xóa giao dịch ghi Có ban đầu.

Khóa giao dịch không nên chỉ là một chuỗi tham chiếu đứng riêng. Phạm vi duy nhất có thể cần ngân hàng, tài khoản nhận, mã giao dịch và những thành phần được ngân hàng cam kết. BA phải xác nhận quy ước thực tế; không giả định mọi ngân hàng cấp mã duy nhất trên toàn bộ tài khoản và toàn bộ thời gian.

### 2.2. Biên nhận thu phí

Biên nhận là bản ghi doanh nghiệp dùng để quản lý một khoản thu. Tùy quy trình, có thể có biên nhận tạm, biên nhận chờ xác nhận, biên nhận đã xác nhận hoặc biên nhận được điều chỉnh.

Một số tiền xuất hiện trên biên nhận chưa đủ chứng minh tiền đã được ngân hàng ghi Có. Ngược lại, tiền đã về ngân hàng nhưng chưa có biên nhận là một ngoại lệ cần xử lý, không phải tiền không tồn tại.

Phải định nghĩa rõ giá trị của từng loại chứng từ. Biên nhận vận hành, xác nhận nghĩa vụ phí, hóa đơn và chứng từ ngân hàng không mặc nhiên thay thế cho nhau. Bài dùng “biên nhận” theo nghĩa bản ghi thu phí nội bộ, không mặc định đó là hóa đơn thuế.

### 2.3. Nghĩa vụ phí của hợp đồng

Nghĩa vụ phí phải có đích nhận tiền đủ cụ thể, chẳng hạn:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mã hợp đồng | Khoản thu phục vụ hợp đồng nào, không chỉ khách hàng nào? |
| Mã nghĩa vụ hoặc kỳ phí | Phí ban đầu, kỳ tiếp theo, phí bổ sung hay khoản khác? |
| Sản phẩm và cấu phần | Phần hợp đồng chính hay phần tăng thêm được xác định riêng? |
| Phiên bản áp dụng | Mức phí và điều kiện đang được đối chiếu phát sinh từ bản nào? |
| Ngày đến hạn và điều kiện ghi nhận | Dùng ngày nào để đánh giá nghĩa vụ theo quy tắc đã được duyệt? |
| Số phải thu, đã phân bổ, còn thiếu | Có đang cộng cả số tiền chưa được duyệt hoặc đã bị đảo không? |
| Loại tiền | Các số liệu có cùng đơn vị tiền tệ và quy tắc quy đổi không? |

Mã khách hàng không thay thế mã nghĩa vụ. Một bên mua có thể có nhiều hợp đồng, một hợp đồng có nhiều người được bảo hiểm, và mỗi kỳ phí có thể liên quan nhiều cấu phần.

### 2.4. Phân bổ phí

Phân bổ là quyết định đưa một phần của khoản thu vào một nghĩa vụ phí cụ thể. Bản ghi phân bổ tối thiểu phải truy được về nguồn tiền, biên nhận, nghĩa vụ đích, số tiền, thời điểm, căn cứ và trạng thái.

Ví dụ: một khoản thu 14.000.000 đồng có một biên nhận nhưng được phân bổ 8.000.000 đồng cho hợp đồng B và 6.000.000 đồng cho hợp đồng C. Không cần tạo ra hai giao dịch ngân hàng giả để thể hiện hai đích phân bổ.

Ngược lại, một kỳ phí 12.000.000 đồng có thể được hoàn tất bằng khoản thu trước 2.000.000 đồng và khoản thu sau 10.000.000 đồng. Hai giao dịch vẫn giữ nguyên danh tính, dù cùng phục vụ một nghĩa vụ.

## 3. Dữ liệu tối thiểu cho một quyết định khớp có thể giải thích

Bảng dưới là cấu trúc nghiệp vụ đề xuất. Tên trường mang tính minh họa và phải được ánh xạ với hệ thống thực tế.

| Nhóm | Thông tin cần giữ | Lý do trong nghiệp vụ bảo hiểm |
|---|---|---|
| Nguồn ngân hàng | Ngân hàng, tài khoản nhận, mã giao dịch, chiều tiền, loại tiền, số tiền, trạng thái | Không nhầm một khoản thu với tiền ra, tài khoản khác hoặc bản ghi chưa hoàn tất |
| Dấu vết nhập | Nguồn kết nối, mã tệp hoặc bản tin, số dòng, thời điểm nhận, phiên bản dữ liệu | Phân biệt gửi lại dữ liệu với phát sinh thêm tiền |
| Tham chiếu nộp phí | Mã yêu cầu thu, tài khoản định danh nếu có, nội dung chuyển khoản nguyên gốc | Tạo căn cứ tìm đúng nghĩa vụ thay vì chỉ so tên và số tiền |
| Chủ thể chuyển | Thông tin người chuyển theo quyền được tiếp cận và kết quả xác minh liên quan | Phát hiện nộp hộ, sai đích hoặc cần kiểm tra thêm, không tự đổi vai trò hợp đồng |
| Biên nhận | Mã, loại, số tiền, ngày lập, trạng thái, quan hệ điều chỉnh | Biết khoản ghi nhận đã xác nhận, tạm giữ hay đã bị đảo |
| Phân bổ | Mã phân bổ, số tiền, nghĩa vụ đích, trạng thái, người duyệt, phiên bản quy tắc | Chứng minh tiền đã vào đúng kỳ phí và chưa bị sử dụng hai lần |
| Hợp đồng | Mã, bên mua, sản phẩm, trạng thái và lịch sử phiên bản liên quan | Không gắn tiền vào hợp đồng sai, đã thay đổi hoặc không nhận loại phí đó |
| Ngoại lệ | Mã vụ việc, loại chênh lệch, số tiền ảnh hưởng, bằng chứng thiếu, chủ xử lý | Không để tiền treo biến mất giữa các nhóm vận hành |
| Quyết định đối soát | Kết quả, căn cứ khớp, quy tắc áp dụng, thời điểm, người hoặc cơ chế thực hiện | Giải thích được vì sao một khoản được tự động nhận hoặc bị giữ lại |

Không sao chép toàn bộ thông tin hợp đồng, sức khỏe hoặc người thụ hưởng sang dữ liệu đối soát nếu không cần thiết. Người xử lý dòng ngân hàng thường chỉ cần đủ dữ liệu định danh đích thu và liên hệ đã được phân quyền, không cần hồ sơ y tế của người được bảo hiểm.

**Nộp hộ không làm thay đổi tư cách tham gia bảo hiểm.** Người chuyển tiền có thể khác bên mua; người được bảo hiểm và người thụ hưởng lại có thể là các cá nhân khác. Một giao dịch nộp hộ được chấp nhận theo quy định không tự biến người chuyển thành bên mua hoặc người nhận quyền lợi.

### 3.1. Những dữ liệu không được tự “làm sạch” đến mất nghĩa

- Giữ nội dung chuyển tiền nguyên gốc bên cạnh bản đã chuẩn hóa phục vụ tìm kiếm.
- Giữ số tiền nguyên gốc và loại tiền; không sửa thành số đang cần khớp.
- Giữ ngày giờ theo nguồn, múi giờ và cách chuyển đổi khi trình bày.
- Giữ thông tin quan hệ đảo hoặc điều chỉnh, không chỉ số dư ròng cuối cùng.
- Nếu ngân hàng gửi bản thay thế, giữ được bản cũ, bản mới và lý do chọn bản có giá trị hiện tại.

Thông tư về thanh toán không dùng tiền mặt yêu cầu kiểm soát tính hợp pháp, hợp lệ, toàn vẹn và bảo mật dữ liệu chứng từ điện tử; đồng thời quy định việc xử lý sai sót và tra soát. Đây là cơ sở để BA hỏi về bằng chứng và quy trình điều chỉnh, không phải căn cứ tự đặt quyền sửa sao kê. Xem Điều 4–6 trong [bản hợp nhất 75/VBHN-NHNN](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf).

## 4. Chọn nguồn bằng chứng và mốc thời gian

### 4.1. Không có thứ tự tin cậy chung cho mọi kênh

Doanh nghiệp phải thống nhất với ngân hàng và các bộ phận nội bộ nguồn nào được dùng để xác nhận tiền thực nhận, trạng thái nào là tạm thời, dữ liệu nào dùng đóng kỳ và cách xử lý khi các nguồn mâu thuẫn.

Một quy tắc minh họa có thể là:

- Thông báo trực tiếp từ kết nối được xác thực dùng để nhận biết sớm giao dịch.
- Dữ liệu giao dịch đã hoàn tất hoặc sao kê theo thỏa thuận dùng xác nhận dòng tiền và đối chiếu kỳ.
- Ảnh do khách hàng gửi được dùng mở yêu cầu tra soát, không tự tạo tiền thực nhận.
- Thông báo ngân hàng về điều chỉnh được đưa vào quy trình sửa sai có kiểm soát, không bị loại chỉ vì trái với kết quả hôm trước.

Đây là cách tổ chức bằng chứng của ví dụ, không phải quy tắc “mọi sao kê luôn thắng mọi dữ liệu khác”. Nếu tệp bị thiếu trang hoặc chỉ là bản tạm, tên tệp “sao kê” không làm nó đủ điều kiện đóng kỳ.

### 4.2. Bốn đồng hồ khác nhau

| Mốc | Ý nghĩa | Điều không được suy diễn |
|---|---|---|
| Khách hàng khởi tạo chuyển tiền | Thời điểm thao tác hoặc lập lệnh | Không tự chứng minh bên nhận đã có tiền |
| Ngân hàng ghi sổ hoặc ngày giá trị | Các mốc theo dữ liệu và định nghĩa của ngân hàng | Không mặc định hai khái niệm này giống nhau |
| Doanh nghiệp nhận dữ liệu | Thời điểm hệ thống có bằng chứng để xử lý | Không dùng để giả vờ tiền chỉ đến vào lúc nhập tệp |
| Thời điểm ghi nhận nghĩa vụ phí | Kết luận theo quy tắc hợp đồng, sản phẩm và bằng chứng hợp lệ | Không lấy thời điểm thao tác viên bấm nút làm quy tắc cho mọi sản phẩm |

Có thể có thêm thời điểm duyệt phân bổ và thời điểm phát hành xác nhận. Cần giữ các mốc này để giải thích độ trễ, nhưng không tráo chúng với ngày thực nhận theo căn cứ đã được chấp thuận.

Ví dụ độc lập: lệnh chuyển được lập lúc 23:58 ngày 16/12, ngân hàng ghi Có lúc 00:02 ngày 17/12 và hệ thống doanh nghiệp nhận tệp lúc 08:00 ngày 17/12. Nếu quy tắc hợp đồng minh họa căn cứ thời điểm ghi Có đủ điều kiện, không được gán 16/12 chỉ vì khách hàng gửi ảnh lệnh hoặc gán 08:00 vì đó là lúc tệp đến. Trường hợp sát hạn phải chuyển tới người có thẩm quyền đánh giá theo đúng điều kiện áp dụng.

## 5. Từ tìm ứng viên đến được phép tự động khớp

### 5.1. Điều kiện chặn phải đi trước điểm giống nhau

Một cách làm nguy hiểm là tính điểm tương đồng rồi tự động nhận mọi dòng đạt ngưỡng. Trong bảo hiểm, ứng viên có điểm rất cao vẫn có thể sai vì thuộc một hợp đồng khác hoặc nghĩa vụ không còn nhận phí.

Trước khi xét gợi ý, kiểm tra ít nhất:

1. Tài khoản nhận thuộc phạm vi thu được cho phép.
2. Chiều tiền và trạng thái ngân hàng phù hợp với loại thao tác.
3. Loại tiền phù hợp hoặc đã có cơ chế quy đổi được duyệt.
4. Giao dịch chưa được ghi nhận lần thứ hai dưới nguồn dữ liệu khác.
5. Biên nhận không bị hủy hoặc đã thay thế mà vẫn được dùng như bản hiện hành.
6. Nghĩa vụ đích còn tồn tại và còn số tiền được phép nhận.
7. Không có chỉ dấu mâu thuẫn về mã hợp đồng, yêu cầu thu hoặc chỉ dẫn phân bổ.
8. Không có tình trạng đang bị khóa để điều tra hoặc điều chỉnh làm cho tự động khớp không còn an toàn.

Nếu một điều kiện chặn không đạt, số tiền trùng khít và tên gần giống cũng không được bỏ qua nó.

### 5.2. Thang bằng chứng minh họa

| Mức | Dữ kiện | Cách xử lý đề xuất |
|---|---|---|
| Khớp mạnh | Mã yêu cầu thu duy nhất, đúng tài khoản nhận, đúng nghĩa vụ, đúng tiền và không xung đột | Tự động trong phạm vi quy tắc đã phê duyệt; lưu căn cứ |
| Khớp mạnh nhưng có phần dư | Đích đã xác định nhưng tiền vượt số còn phải nộp | Ghi nhận khoản thu; chỉ phân bổ phần hợp lệ, giữ riêng phần dư |
| Khớp có cấu trúc một-nhiều | Có bảng kê chi tiết được xác minh và tổng từng dòng bằng tiền nhận | Kiểm tra từng nghĩa vụ, tổng và thẩm quyền trước khi phân bổ |
| Ứng viên cần xác minh | Chỉ có mã hợp đồng nhưng thiếu kỳ phí, hoặc có nộp hộ chưa đủ căn cứ | Gợi ý cho người xử lý; không tự chốt đích |
| Mơ hồ | Cùng số tiền có nhiều nghĩa vụ có thể nhận; nội dung tên phổ biến | Treo chờ làm rõ, giữ danh sách ứng viên và lý do |
| Mâu thuẫn | Mã yêu cầu thu trỏ A nhưng nội dung chuyển khoản trỏ B | Dừng tự động; không chọn tùy tiện một nguồn |
| Không đủ bằng chứng tiền | Chỉ có ảnh chuyển khoản hoặc trạng thái đang xử lý | Mở tra soát; không tạo khoản thực thu đã xác nhận |

Ngưỡng giá trị cho phép duyệt tự động, yêu cầu kiểm tra bổ sung và thời hạn xử lý phải do doanh nghiệp xác định theo rủi ro, sản phẩm, thỏa thuận và pháp luật. Không lấy ngưỡng minh họa trong bài làm quy tắc mặc định.

### 5.3. Vì sao cần tách “khớp tiền” và “phân bổ hợp lệ”?

Một khoản 14.000.000 đồng đã chắc chắn về ngân hàng nhưng chưa có bảng kê của hai hợp đồng vẫn có thể được xác nhận là **đã nhận tiền, chưa phân bổ**. Không cần trì hoãn việc thừa nhận có tiền; cũng không được vì muốn hết tiền treo mà gán cả khoản cho hợp đồng đầu tiên tìm thấy.

Kết quả đối soát nên thể hiện hai chiều độc lập: độ chắc chắn của nguồn tiền và mức hoàn tất liên kết nghiệp vụ. Một nhãn “đã khớp” duy nhất không đủ cho chăm sóc khách hàng, kế toán và quản lý hợp đồng cùng sử dụng.

## 6. Luồng đối soát có kiểm soát

```mermaid
flowchart TD
    A["Nhận dữ liệu ngân hàng"] --> B["Kiểm tra nguồn và phạm vi tệp"]
    B --> C{"Dữ liệu đủ và hợp lệ?"}
    C -- Không --> D["Cách ly dữ liệu và mở xử lý nguồn"]
    C -- Có --> E["Nhận diện giao dịch đã có"]
    E --> F{"Trùng dữ liệu hay tiền mới?"}
    F -- Trùng --> G["Gắn thêm bằng chứng, không tăng khoản thu"]
    F -- Tiền mới --> H{"Ghi Có hay đảo hoặc tiền ra?"}
    H -- Đảo hoặc tiền ra --> I["Liên kết giao dịch gốc và kiểm soát điều chỉnh"]
    H -- Ghi Có --> J["Đối chiếu biên nhận và đích nghĩa vụ"]
    J --> K{"Đích rõ và đủ điều kiện?"}
    K -- Không --> L["Ghi nhận chưa phân bổ và mở ngoại lệ"]
    K -- Có --> M["Kiểm tra số còn phải thu và tiền còn sử dụng"]
    M --> N{"Cần duyệt thủ công?"}
    N -- Có --> O["Người có thẩm quyền xác minh và phê duyệt"]
    N -- Không --> P["Ghi phân bổ một lần"]
    O --> P
    P --> Q["Kiểm tra bảo toàn tiền và nghĩa vụ"]
    I --> Q
    L --> Q
    G --> Q
    Q --> R["Báo cáo kết quả và bàn giao đúng phạm vi"]
```

Hai điểm dừng quan trọng:

- **Dữ liệu đầu vào không đủ:** chưa thể kết luận “không có tiền” chỉ vì tệp trống, tệp thiếu hoặc một trang chưa đến. Phải ghi nhận lỗi độ đầy đủ của nguồn.
- **Có tiền nhưng chưa rõ đích:** giữ số tiền có chủ xử lý và bằng chứng, không tạo nghĩa vụ giả để làm sạch báo cáo.

Luồng duyệt thủ công cũng không được đi tắt điều kiện tài chính. Một người được phép duyệt ngoại lệ không vì thế được phân bổ 15.000.000 đồng từ khoản thu chỉ có 10.000.000 đồng khả dụng.

## 7. Bảo toàn tiền và bảo toàn nghĩa vụ

### 7.1. Theo từng khoản thu

Trong mô hình minh họa, tại một thời điểm kiểm tra:

```text
Tiền thuần còn lại của khoản thu
  = Ghi Có đã xác nhận liên quan
    - Ghi Nợ đảo hoặc hoàn đã xác nhận liên quan

Tiền thuần còn lại
  = Phân bổ đang có hiệu lực
    + Tiền chưa phân bổ còn giữ
```

Các thành phần cùng loại tiền, cùng phạm vi nguồn và cùng thời điểm cắt dữ liệu. Khi có tiền đã duyệt hoàn nhưng chưa thực chi, nó vẫn là tiền đang giữ thuộc nhóm chưa phân bổ hoặc một tiểu trạng thái chờ hoàn; không trừ lần thứ nhất khi duyệt rồi trừ lần thứ hai khi ngân hàng thực chi.

Nếu doanh nghiệp hạch toán các khoản phí dịch vụ hoặc bù trừ trong cùng một cơ chế khác, phải mở rộng mô hình để giải thích đủ các thành phần, không ép mọi dòng vào hai nhóm trên.

Ví dụ độc lập: nhận 10.000.000 đồng, đã phân bổ 7.000.000 đồng, còn giữ 3.000.000 đồng. Duyệt hoàn 1.000.000 đồng chưa chuyển tiền không làm tiền ngân hàng giảm còn 9.000.000 đồng. Sau khi chi hoàn được xác nhận, tiền thuần còn lại là 9.000.000 đồng, gồm 7.000.000 đồng phân bổ và 2.000.000 đồng chưa phân bổ.

### 7.2. Theo nghĩa vụ phí

```text
Còn phải thu theo nghĩa vụ
  = Số phải thu hợp lệ của nghĩa vụ
    - Tổng phân bổ đang có hiệu lực vào nghĩa vụ
```

Phải chỉ rõ xử lý số dư âm: trong mô hình bài học, không cho phân bổ vào nghĩa vụ vượt số được phép nhận; phần vượt trở thành tiền dư ngoài nghĩa vụ. Nếu sản phẩm cho phép trả trước, khoản trả trước phải có đích và quy tắc riêng chứ không được giấu trong số âm.

Khi nghĩa vụ được điều chỉnh bởi thay đổi hợp đồng, phải giữ lịch sử số phải thu và phân bổ liên quan. Không sửa im lặng số phải thu cũ để chứng minh rằng một phân bổ sai trước đây bỗng trở thành đúng.

### 7.3. Theo phạm vi kỳ đối soát

Cần chốt phạm vi gồm ngân hàng, tài khoản, loại tiền, khoảng ghi sổ, trạng thái giao dịch và phiên bản nguồn. Kiểm tra tổng tiền chỉ có ý nghĩa khi cả hai vế dùng cùng phạm vi.

Ba đối chiếu khác nhau không được thay thế nhau:

1. **Đầy đủ nguồn:** số giao dịch và tổng biến động có phù hợp dữ liệu ngân hàng cung cấp không?
2. **Đầy đủ ghi nhận:** mỗi giao dịch đủ điều kiện đã được quản lý bởi khoản thu, điều chỉnh hoặc ngoại lệ nào?
3. **Đúng phân bổ:** số tiền đang phân bổ và chưa phân bổ có bảo toàn dòng tiền, đồng thời từng nghĩa vụ không bị nhận sai không?

Tổng tiền cân vẫn có thể phân bổ sai: chuyển nhầm 8 triệu của B sang C và 8 triệu của C sang B không làm thay đổi tổng. Vì vậy, đẳng thức tài chính không thay thế kiểm tra danh tính đích.

### 7.4. Phí ngân hàng và tiền thực nhận

Nếu bảng kê thu hộ ghi tổng thu 10.000.000 đồng, phí dịch vụ 20.000 đồng và ngân hàng chuyển ròng 9.980.000 đồng, cần đối chiếu **cả bảng kê và thỏa thuận thanh toán** để biết cơ chế đúng. Không tự kết luận khách hàng thiếu 20.000 đồng, cũng không tự tăng sao kê thành 10.000.000 đồng.

Cần phân biệt ít nhất: doanh nghiệp chịu phí, người nộp chịu phí, phí bị trừ ngoài dự kiến, hoặc dữ liệu gộp có khoản khác. Chỉ khi cơ chế đã được chứng minh mới thể hiện tiền thu gộp, phí và số chuyển ròng thành những thành phần có liên kết và có kiểm soát riêng.

## 8. Ví dụ hoàn chỉnh: tiền cân nhưng một phân bổ vẫn sai

### 8.1. Dữ kiện và quy tắc của tình huống

Toàn bộ mã, chủ thể, số tiền và chính sách dưới đây là **dữ liệu giả lập độc lập**. Đơn vị tiền là VND; thời điểm chốt dữ liệu ban đầu là 18:00 ngày 17/12/2026. Tài khoản nhận TA-THU-01 là tài khoản thu được phép của doanh nghiệp bảo hiểm giả lập An Tín.

Các hợp đồng đã được phát hành; tình trạng bảo hiểm do hệ thống quản lý hợp đồng cung cấp độc lập. Đây không phải ví dụ dùng một khoản chuyển tiền để tự quyết định phát hành hoặc khôi phục hiệu lực.

| Hợp đồng | Bên mua | Người được bảo hiểm | Nghĩa vụ phí đang xét | Số phải thu | Đã phân bổ trước phạm vi hôm nay | Còn phải thu đầu ngày |
|---|---|---|---|---:|---:|---:|
| HD-A120 | Mai | Mai | KY-A-12 | 12.000.000 | 2.000.000 | 10.000.000 |
| HD-B121 | Bình | Con của Bình | KY-B-12 | 8.000.000 | 0 | 8.000.000 |
| HD-C122 | Chi | Chi | KY-C-12 | 6.000.000 | 0 | 6.000.000 |
| HD-D123 | Dũng | Dũng | KY-D-12 | 9.000.000 | 0 | 9.000.000 |

Quy tắc minh họa đã được chủ nghiệp vụ phê duyệt:

- Nhận tiền theo dữ liệu ngân hàng đủ điều kiện; ảnh chuyển khoản chỉ mở tra soát.
- Không phân bổ vượt số còn phải thu của từng nghĩa vụ.
- Một khoản chuyển được chia cho nhiều hợp đồng khi có chỉ dẫn phân bổ hợp lệ đã xác minh.
- Nộp hộ được chấp nhận khi thỏa điều kiện kiểm tra của quy trình; không làm thay đổi các bên trong hợp đồng.
- Tiền dư không tự chuyển sang kỳ tiếp theo và không tự hoàn; phải có quyết định đúng thẩm quyền.
- Dòng đảo liên kết giao dịch gốc; các số tiền đã bị đảo không còn là nguồn khả dụng cho phân bổ mới.

### 8.2. Dữ liệu ngân hàng và biên nhận

| Mã giao dịch tài chính | Chiều | Số tiền | Bằng chứng, nội dung | Tình hình ghi nhận ban đầu |
|---|---|---:|---|---|
| T101 | Có | 10.000.000 | Mã yêu cầu thu duy nhất của KY-A-12 | R101 đã ghi nhận đúng 10.000.000 |
| T102 | Có | 14.000.000 | Người chuyển là tổ chức nộp hộ; bảng kê được xác minh ghi B: 8 triệu, C: 6 triệu | R102 đúng số thu; đề xuất phân bổ nháp lại gán cả 14 triệu vào B |
| T103 | Có | 1.000.000 | Nội dung chỉ ghi “nop phi”; không đủ xác định hợp đồng | Chưa có biên nhận và chưa có đích |
| T104 | Có | 2.000.000 | Khách nộp thêm cho A sau khi T101 đã đủ nghĩa vụ | Cùng giao dịch được báo qua kết nối sớm và tệp cuối ngày |
| T105 | Có | 5.000.000 | Một khoản nhận khác, chưa được phép phân bổ vào nghĩa vụ nào | R105 đã ghi nhận thu, tiền còn treo |
| T106 | Nợ | 5.000.000 | Ngân hàng xác nhận đảo toàn bộ T105 và có liên kết rõ ràng | Chưa có điều chỉnh tương ứng của R105 |

Riêng Dũng gửi ảnh lệnh chuyển 9.000.000 đồng cho D, nhưng đến mốc chốt chưa có giao dịch đủ điều kiện trên tài khoản thu. Không đưa 9.000.000 đồng này vào tổng thực nhận để làm báo cáo khớp.

Hai bản tin của T104 có cùng căn cứ định danh giao dịch theo thỏa thuận. Đây là **một khoản tiền 2.000.000 đồng**, không phải hai khoản chuyển giống nhau tình cờ. Nếu có hai mã giao dịch thực sự khác nhau, phải xác minh là hai lần chuyển trước khi kết luận trùng tiền.

### 8.3. Quyết định từng dòng

| Dòng | Quyết định | Kết quả tài chính và nghiệp vụ |
|---|---|---|
| T101/R101 | Khớp đúng nguồn, đúng yêu cầu thu, đúng số còn thiếu | Phân bổ 10.000.000 vào KY-A-12; cộng khoản trước 2.000.000 thì A hoàn tất nghĩa vụ 12.000.000 |
| T102/R102 | Giữ biên nhận thu đúng 14.000.000; từ chối đề xuất nháp gán 14.000.000 vào B | Theo bảng kê đã xác minh, lập hai phân bổ: B 8.000.000 và C 6.000.000 |
| T103 | Ghi nhận khoản thu chưa phân bổ và mở ngoại lệ xác định đích | Tiền treo 1.000.000; không gán cho D chỉ vì D đang hỏi |
| T104 | Hợp nhất hai bằng chứng vào một giao dịch và một biên nhận R104 | A đã đủ nên giữ dư 2.000.000 ngoài KY-A-12; không thu lần hai và không tăng phân bổ vào A |
| T105/T106/R105 | Xác minh quan hệ đảo, lập điều chỉnh liên kết, giữ lịch sử | Thu 5.000.000 và đảo 5.000.000 có ảnh hưởng thuần bằng 0; không còn tiền khả dụng từ khoản này |
| Ảnh của D | Mở vụ việc tra soát và ghi rõ chưa đủ bằng chứng thực nhận | KY-D-12 vẫn còn thiếu 9.000.000 theo dữ liệu hiện có; không kết luận gian lận hoặc lỗi của khách |

**Lưu ý về R102:** lỗi nằm ở đích phân bổ nháp, không nằm ở việc nhận đủ 14.000.000 đồng. Hủy một biên nhận thu đúng chỉ để thay một đích phân bổ sai sẽ làm đứt chuỗi bằng chứng không cần thiết.

Nếu phân bổ sai 14 triệu đã được ghi sổ thay vì mới ở nháp, đây là **nhánh điều chỉnh riêng**: phải đảo hoặc điều chỉnh đúng bản ghi phân bổ cũ theo quy trình đã duyệt, rồi ghi phân bổ mới 8 triệu và 6 triệu, có lịch sử và quyền phê duyệt. Không sửa âm thầm khóa hợp đồng trên phân bổ cũ; không thu thêm 14 triệu từ khách hàng.

### 8.4. Kiểm tra số học

Trong đúng phạm vi các giao dịch T101–T106:

```text
Tổng ghi Có = 10.000.000 + 14.000.000 + 1.000.000 + 2.000.000 + 5.000.000
            = 32.000.000
Tổng ghi Nợ đảo đã xác nhận = 5.000.000
Tiền thuần còn lại = 32.000.000 - 5.000.000 = 27.000.000

Phân bổ mới có hiệu lực = A 10.000.000 + B 8.000.000 + C 6.000.000
                        = 24.000.000
Tiền chưa phân bổ còn giữ = T103 1.000.000 + tiền dư T104 2.000.000
                          = 3.000.000

Kiểm tra: 27.000.000 = 24.000.000 + 3.000.000
```

Khoản 2.000.000 đồng A đã nộp trước hôm nay không nằm trong tổng ghi Có 32.000.000 đồng của phạm vi này. Nó chỉ được đưa vào phép tính mức hoàn tất **nghĩa vụ của A**:

```text
KY-A-12: 12.000.000 - (2.000.000 trước ngày + 10.000.000 hôm nay) = 0
KY-B-12:  8.000.000 - 8.000.000 = 0
KY-C-12:  6.000.000 - 6.000.000 = 0
KY-D-12:  9.000.000 - 0 = 9.000.000
```

Nếu cộng thêm ảnh chuyển tiền của D, báo cáo sẽ tăng thực nhận sai 9 triệu. Nếu tính hai lần T104, sẽ tăng sai 2 triệu. Nếu quên T106, sẽ còn 5 triệu tiền treo không có cơ sở. Cả ba sai lệch đều có thể được phát hiện từ kiểm tra bảo toàn tiền, nhưng lỗi phân bổ R102 cần thêm kiểm tra đích từng nghĩa vụ.

### 8.5. Ba quyết định thiết kế và lý do

1. **Một giao dịch, nhiều bằng chứng, không nhiều khoản thu.** T104 có hai nguồn xác nhận nhưng chỉ có một ảnh hưởng tiền. Thiết kế này vừa chống nhân đôi vừa giữ được nguồn đối chiếu khi cần giải thích.
2. **Một biên nhận có thể có nhiều phân bổ rõ ràng.** R102 vẫn phản ánh đúng khoản thu 14 triệu, còn phân bổ B và C giữ số tiền riêng. Nhờ vậy có thể sửa đích mà không dựng thêm giao dịch ngân hàng.
3. **Cho phép “đã nhận, chưa phân bổ” như một kết quả hợp lệ.** T103 và phần dư T104 vẫn hiện trên báo cáo, có người xử lý và chưa tạo quyền lợi hợp đồng ngoài căn cứ. Không cần che giấu ngoại lệ để đạt tỷ lệ khớp đẹp.

### 8.6. Ba nhánh ngoại lệ độc lập

- **Bảng kê T102 chưa được xác minh:** vẫn xác nhận thu 14 triệu nếu nguồn tiền đủ điều kiện, nhưng chưa phân bổ B và C. Khi đó tiền chưa phân bổ tăng 14 triệu và phân bổ mới giảm 14 triệu; tổng thuần vẫn 27 triệu. Không lấy kết quả của nhánh đã có bảng kê để áp dụng sớm.
- **T106 đến sau khi đã chốt báo cáo:** mở điều chỉnh kỳ theo quy trình, liên kết báo cáo cũ với bản cập nhật và thông báo các bộ phận đã nhận kết quả. Không xóa T105 khỏi dữ liệu lịch sử hay giả vờ báo cáo cũ chưa từng được phát hành.
- **Hai nguồn về T104 có số tiền khác nhau:** không còn là trường hợp gửi lại thông tin giống nhau. Tạo xung đột nguồn, xác minh với dữ liệu đủ thẩm quyền và ngăn ghi thêm tiền trong lúc chưa rõ; không chọn số lớn hơn để có lợi cho báo cáo thu.

## 9. Ma trận ngoại lệ cần có trong đặc tả

| Ngoại lệ | Điều phải giữ nguyên | Hành động phù hợp | Điều không được tự làm |
|---|---|---|---|
| Có tiền, chưa có biên nhận | Dòng ngân hàng và dấu vết nhập | Tạo khoản ghi nhận theo quy trình, chống trùng trước khi cấp biên nhận | Bỏ tiền ra khỏi báo cáo vì thiếu bản ghi nội bộ |
| Có biên nhận, chưa thấy tiền | Biên nhận, nguồn hình thành và trạng thái hiện có | Kiểm tra độ đầy đủ của nguồn, tình trạng tạm thu, độ trễ và tra soát | Tự tạo dòng ngân hàng để khớp |
| Đúng số tiền, sai tài khoản nhận | Tài khoản và thông tin nguồn nguyên gốc | Xác minh tài khoản có được phép thu hoặc chuyển điều tra | Coi tiền đã đến đúng nơi chỉ vì thuộc cùng một tập đoàn |
| Nhiều hợp đồng cùng số phí | Các ứng viên và bằng chứng mơ hồ | Tìm tham chiếu mạnh hơn hoặc lấy xác nhận phân bổ hợp lệ | Chọn hợp đồng tạo sớm nhất |
| Nộp hộ cho nhiều hợp đồng | Người chuyển và chỉ dẫn nộp hộ | Kiểm tra điều kiện nộp hộ, bảng kê, từng đích và tổng | Đổi bên mua theo tên tài khoản chuyển |
| Nhận thiếu | Số thực nhận và số phải thu | Phân bổ phần được phép, theo dõi còn thiếu và chuyển đánh giá hợp đồng nếu cần | Đánh dấu nghĩa vụ hoàn tất vì chênh ít |
| Nhận dư | Phần nghĩa vụ được phép nhận và phần tiền dư | Giữ dư có định danh, xin chỉ dẫn hoặc quyết định phù hợp | Tự tăng quyền lợi hay mua thêm bảo hiểm |
| Ngân hàng trừ phí | Số tiền ròng thực tế và bảng kê nếu có | Tách vấn đề tổng thu, phí dịch vụ và số quyết toán | Coi phí dịch vụ luôn là nợ phí của khách |
| Giao dịch đảo | Liên kết giữa ghi Có, ghi Nợ và phân bổ liên quan | Kiểm soát điều chỉnh tiền và tác động đã bàn giao | Xóa giao dịch gốc hoặc trừ tiền hai lần |
| Phân bổ nhầm hợp đồng | Khoản thu thực tế và lịch sử phân bổ | Điều chỉnh đúng lớp phân bổ, có duyệt và thông báo tác động | Sửa trực tiếp sao kê hoặc thu lại từ khách |
| Dữ liệu đến muộn hoặc nhập lại | Giao dịch gốc, phiên bản báo cáo và thời điểm dữ liệu đến | Bổ sung bằng chứng hoặc điều chỉnh theo kỳ, bảo đảm một ảnh hưởng tiền | Ghi thêm thu vì khác tên tệp |
| Hợp đồng thay đổi trong lúc chờ duyệt | Phiên bản được dùng lúc đề xuất và trạng thái mới nhất liên quan | Kiểm tra lại nghĩa vụ trước khi ghi phân bổ | Chốt theo ảnh chụp cũ dù nghĩa vụ đã bị thay thế |

Mỗi ngoại lệ cần có người chịu trách nhiệm, thời hạn nội bộ phù hợp, bằng chứng còn thiếu và điều kiện đóng. Thời hạn xử lý nội bộ không thay thế thời hạn tra soát, khiếu nại theo pháp luật và thỏa thuận áp dụng với tổ chức thanh toán.

## 10. Đồng thời, điều chỉnh và đóng kỳ

### 10.1. Hai người cùng xử lý một khoản thu

Giả sử khoản thu R201 có 6.000.000 đồng chưa phân bổ. Hai người cùng mở màn hình, người thứ nhất phân bổ 4.000.000 đồng cho nghĩa vụ X, người thứ hai định phân bổ 4.000.000 đồng cho nghĩa vụ Y.

Nếu mỗi màn hình chỉ kiểm tra số dư đã nhìn thấy lúc mở, tổng có thể thành 8.000.000 đồng từ nguồn 6.000.000 đồng. Yêu cầu nghiệp vụ phải nêu rõ: tại thời điểm chấp nhận thao tác, kiểm tra lại số tiền khả dụng và bảo đảm việc sử dụng tiền không bị chồng lấn. Thao tác thứ hai phải bị từ chối hoặc yêu cầu xác nhận lại số khả dụng mới 2.000.000 đồng, không tự sửa số người dùng đã nhập rồi coi là được phê duyệt.

Tương tự, hai khoản thu khác nhau cùng hướng vào một nghĩa vụ còn thiếu 5.000.000 đồng không được cùng phân bổ đủ 5 triệu nếu tổng làm vượt nghĩa vụ. Kiểm soát đồng thời phải bảo vệ cả **nguồn tiền** lẫn **đích nghĩa vụ**.

### 10.2. Mất phản hồi sau khi đã ghi nhận

Nếu lệnh phân bổ đã được hệ thống tiếp nhận nhưng màn hình không nhận phản hồi, thao tác thử lại phải trả về hoặc truy được kết quả của lần thực hiện trước trong đúng phạm vi yêu cầu. Không lập thêm một phân bổ giống hệt, không phát sinh khoản thu mới và không yêu cầu khách thanh toán lại chỉ vì giao diện đang quay chờ.

Khả năng “lặp thao tác mà không tăng ảnh hưởng tiền lần hai” cần được mô tả như một kết quả nghiệp vụ có thể kiểm thử. Việc chọn công nghệ thực hiện là bước thiết kế sau đó.

### 10.3. Sửa đúng lớp đang sai

| Chỗ sai | Lớp cần xem xét điều chỉnh |
|---|---|
| Dòng ngân hàng bị hiểu nhầm hoặc được ngân hàng đính chính | Nguồn và bản diễn giải giao dịch, có bằng chứng ngân hàng |
| Biên nhận cấp trùng | Quan hệ biên nhận và giao dịch, giữ dấu vết bản trùng và bản còn hiệu lực |
| Nguồn tiền đúng nhưng sai kỳ phí | Phân bổ, không tạo thêm giao dịch tiền |
| Nghĩa vụ phí tính sai do thay đổi hợp đồng | Nghĩa vụ và phiên bản hợp đồng liên quan, sau đó đánh giá lại phân bổ |
| Báo cáo thiếu dữ liệu đến muộn | Phiên bản báo cáo và điều chỉnh kỳ, không đổi ngày dữ liệu gốc tùy ý |

Không để quyền sửa phân bổ trở thành quyền sửa mọi bằng chứng. Một thao tác viên phân bổ không mặc nhiên có quyền sửa thời điểm ghi Có ngân hàng hay điều khoản hiệu lực hợp đồng.

### 10.4. Đóng kỳ không đồng nghĩa xóa ngoại lệ

Báo cáo đóng kỳ phải nói rõ phạm vi, phiên bản nguồn, tổng tiền, số lượng giao dịch, kết quả khớp, phần treo và các điểm còn phụ thuộc dữ liệu. Có thể đóng công việc đối soát một phạm vi dữ liệu với các ngoại lệ được công khai và bàn giao đúng quy trình, nhưng không được gắn nhãn “mọi khoản đã phân bổ” khi vẫn còn tiền treo.

Các chỉ tiêu hữu ích gồm số tiền và tuổi ngoại lệ, tiền thực nhận chưa có biên nhận, biên nhận chưa có bằng chứng tiền, phân bổ sai đích, dữ liệu trùng bị chặn và ảnh hưởng từ điều chỉnh sau chốt. Tỷ lệ khớp cao không có giá trị nếu đạt được bằng cách ép ghép các khoản chưa rõ.

## 11. Bàn giao sang quản lý hợp đồng và giải quyết quyền lợi

### 11.1. Gói bằng chứng phí cần chuyển

Một kết quả đủ dùng nên cho biết:

- Nghĩa vụ nào đã nhận bao nhiêu phân bổ đang có hiệu lực, còn thiếu bao nhiêu.
- Giao dịch và biên nhận nguồn, căn cứ xác nhận tiền, các mốc thời gian liên quan.
- Phần nào đang chờ xác minh, đang bị đảo hoặc có khả năng ảnh hưởng kết quả đã bàn giao.
- Quy tắc và phiên bản dùng để xác định đích phân bổ; trạng thái hợp đồng được tham chiếu.
- Người hoặc bộ phận chịu trách nhiệm khi có điều chỉnh và hệ thống nào đã nhận thông tin.

Không chỉ gửi “đã đóng phí = có”. Một nhãn nhị phân thiếu phạm vi sẽ khiến bộ phận sau không biết đó là phí cho kỳ nào, hợp đồng nào hoặc phần tăng thêm nào.

### 11.2. Đối soát không tự cấp hiệu lực bảo hiểm

Hợp đồng được phát hành, đang có hiệu lực, đang chờ điều kiện, đã thay đổi hoặc cần khôi phục phải được đánh giá theo pháp luật, thỏa thuận và quy tắc sản phẩm áp dụng. Tiền đã đối soát là bằng chứng đầu vào, không phải quyền tự đổi trạng thái hợp đồng.

Nếu liên quan bảo hiểm tạm thời trong bảo hiểm nhân thọ, cần xem đủ yêu cầu bảo hiểm và phí tạm tính đã được nhận, cùng phạm vi, điều kiện, thời hạn và căn cứ kết thúc đã thỏa thuận. Nếu xét gia hạn đóng phí theo Điều 37 khoản 2, phải đúng bối cảnh hợp đồng nhân thọ đóng nhiều lần đã đóng một hoặc một số kỳ mà không thể đóng các kỳ tiếp theo; không phổ quát thành quy tắc cho mọi khoản phí đầu tiên hoặc mọi sản phẩm. Căn cứ: [Điều 36–37, Luật Kinh doanh bảo hiểm hợp nhất](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20).

### 11.3. Không để sửa phí làm sai phạm vi và hạn mức chi trả

Trong một tình huống giả lập khác, hợp đồng có bản V2 áp dụng cho sự kiện ngày 14/12 và bản V3 bắt đầu từ 15/12. Đến 17/12, một khoản thu mới được đối soát xong. Không vì màn hình hiện V3 mà dùng quyền lợi của V3 cho sự kiện ngày 14/12.

Bộ phận giải quyết quyền lợi phải nhận đủ dữ kiện để chọn phiên bản có hiệu lực tại ngày xảy ra sự kiện, xem phạm vi, loại trừ, mức khấu trừ, giới hạn và số tiền còn được chi trả theo quy tắc sản phẩm. Việc sửa đích phân bổ không tự tạo một hạn mức mới, cũng không xóa số quyền lợi đã sử dụng.

Nếu một hồ sơ được bổ sung chứng từ, khoản đề nghị tăng phải được xem như phần chênh lệch của hồ sơ liên quan theo quy tắc, không coi cả hồ sơ là một yêu cầu mới độc lập để sử dụng lại hạn mức. Nếu phát hiện hồ sơ trùng, phải liên kết và ngăn chi trả lặp. Khi nhiều hồ sơ cùng sử dụng một hạn mức, việc kiểm tra và giữ chỗ hạn mức cần xét tổng sử dụng đồng thời, không để mỗi hồ sơ đọc cùng một số dư rồi cùng vượt nó.

Đây là ranh giới bàn giao: đối soát cung cấp bằng chứng phí chính xác và thông báo điều chỉnh; quyết định quyền lợi vẫn nằm ở luồng chuyên môn đúng thẩm quyền. Người nộp tiền không tự trở thành người thụ hưởng của hồ sơ chi trả.

## 12. Tiêu chí nghiệm thu minh họa

Các tiêu chí sau dùng để làm rõ hành vi mong đợi, không phải một đặc tả công nghệ hoàn chỉnh.

1. **Đúng nguồn:** Khi nhập dòng ghi Có đủ điều kiện trên tài khoản được phép thu, kết quả phải truy được về nguồn và dòng dữ liệu gốc; dòng tài khoản ngoài phạm vi không được tự nhận như khoản thu hợp lệ.
2. **Nhập lại không thu thêm:** Khi thông báo và tệp cùng mô tả T104, hệ thống chỉ có một ảnh hưởng tiền 2 triệu, đồng thời giữ được cả hai bằng chứng đầu vào.
3. **Không khớp bằng số tiền đơn độc:** Khi hai nghĩa vụ cùng còn thiếu 5 triệu và giao dịch chỉ có số tiền này, hệ thống đưa ra ngoại lệ hoặc ứng viên cần xác minh, không tự chọn một nghĩa vụ.
4. **Tách một-nhiều có căn cứ:** Với T102 và bảng kê hợp lệ, tổng hai phân bổ là 14 triệu, B nhận 8 triệu, C nhận 6 triệu và cả hai truy về cùng R102/T102.
5. **Không vượt nghĩa vụ:** Đề xuất 14 triệu cho nghĩa vụ B còn thiếu 8 triệu phải bị chặn hoặc chuyển xử lý để lập phân bổ đúng; không tự tạo nợ âm 6 triệu cho B.
6. **Tiền dư không mất:** Với T104 khi A đã đủ phí, 2 triệu vẫn được theo dõi là tiền dư chưa phân bổ, không tự mua quyền lợi hoặc nhận sang kỳ khác.
7. **Tiền thiếu có thể giải thích:** Khoản thu một phần phải hiện số đã phân bổ và số còn thiếu của đúng nghĩa vụ; không đánh dấu toàn bộ nghĩa vụ hoàn tất nếu không có căn cứ điều chỉnh hợp lệ.
8. **Đảo có liên kết:** T106 phải làm tiền khả dụng liên quan T105 về 0 sau điều chỉnh thích hợp, giữ lịch sử thu và đảo, đồng thời không làm giảm thêm một lần do thao tác nhập lại.
9. **Thử lại không nhân phân bổ:** Khi mất phản hồi của một yêu cầu đã thành công, gửi lại cùng yêu cầu không làm tăng tổng phân bổ hoặc yêu cầu khách đóng phí lại.
10. **Đồng thời bảo vệ hai đầu:** Hai thao tác không được cùng sử dụng vượt nguồn tiền hoặc làm nghĩa vụ nhận vượt số được phép; thao tác không còn phù hợp phải được trả kết quả rõ ràng.
11. **Sửa đúng lớp:** Nếu nguồn thu đúng mà sai kỳ phí, thao tác điều chỉnh giữ nguyên giao dịch ngân hàng và lịch sử, thay đổi phân bổ theo thẩm quyền, không sửa trực tiếp dữ liệu gốc để che lỗi.
12. **Bằng chứng chưa đủ:** Ảnh của D mở được vụ việc tra soát nhưng chưa tăng tổng thực nhận; khi nguồn ngân hàng còn thiếu dữ liệu phải nêu rõ giới hạn kết luận.
13. **Sau chốt có dấu vết:** Điều chỉnh đến muộn phải liên kết được kỳ, báo cáo và kết quả đã bàn giao, không ghi đè mất phiên bản cũ.
14. **Không vượt thẩm quyền bảo hiểm:** Hoàn tất đối soát không tự đổi bên mua, người được bảo hiểm, người thụ hưởng, phiên bản quyền lợi hoặc số dư hạn mức của hồ sơ bồi thường.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả cụ thể | Cách sửa trong đặc tả |
|---|---|---|
| So khớp bằng số tiền và tên gần giống | Gán tiền sang hợp đồng khác có cùng mức phí | Dùng tham chiếu mạnh, điều kiện chặn và cơ chế xử lý mơ hồ |
| Coi mỗi bản tin là một lần thu | T104 tạo hai khoản 2 triệu và tăng số dư giả | Tách sự kiện dữ liệu khỏi giao dịch tài chính, kiểm tra định danh liên nguồn |
| Coi hai giao dịch thật giống số tiền là dữ liệu trùng | Bỏ mất lần chuyển tiền thứ hai của khách | Xác minh danh tính giao dịch và quan hệ nguồn, không loại chỉ vì nội dung giống |
| Biên nhận có thì tiền chắc chắn có | Ghi hoàn tất phí từ chứng từ tạm hoặc lỗi nội bộ | Quản lý loại, trạng thái và bằng chứng tiền tương ứng |
| Có tiền là phải phân bổ hết ngay | Tiền chưa rõ đích bị ép vào hợp đồng bất kỳ | Cho phép chưa phân bổ, có chủ xử lý và tuổi ngoại lệ |
| Một khoản thu chỉ được gắn một hợp đồng | Bảng kê nộp hộ bị chia giả thành nhiều dòng ngân hàng | Giữ nguồn thu và mở các phân bổ có số tiền riêng |
| Sửa sai phân bổ bằng hủy khoản thu đúng | Mất dấu dòng tiền và phát sinh điều chỉnh không cần thiết | Xác định lớp sai rồi điều chỉnh đúng lớp đó |
| Phần dư tự thành phí kỳ sau | Khách bị sử dụng tiền ngoài chỉ dẫn, quyền lợi bị hiểu sai | Giữ tiền dư, yêu cầu căn cứ cho đích mới hoặc hoàn |
| Số dư kỳ trước cộng vào thực thu hôm nay | Báo cáo ngày tăng dù không có dòng tiền mới | Tách phạm vi giao dịch khỏi phép tính hoàn tất nghĩa vụ |
| Phí ngân hàng luôn tính khách thiếu | Cảnh báo nợ phí sai và ảnh hưởng hợp đồng | Kiểm tra thỏa thuận thu gộp, phí dịch vụ và tiền quyết toán |
| Xóa giao dịch khi có đảo | Không thể giải thích vì sao kết quả phí đã thay đổi | Giữ thu gốc, dòng đảo, phân bổ và điều chỉnh liên quan |
| Coi thu phí xong là mọi quyền lợi có hiệu lực | Dùng sai phiên bản hợp đồng hoặc tự khôi phục bảo hiểm | Bàn giao bằng chứng; giữ quyết định hiệu lực và quyền lợi trong luồng đúng thẩm quyền |

## 14. Bài thực hành

Các bài dưới đây **độc lập**, không cộng dồn số tiền hoặc giả định giữa các bài. Tất cả dữ kiện là giả lập; chỉ dùng các quy tắc đã nêu trong từng đề.

### Bài 1. Nhập lại dữ liệu hay hai lần chuyển?

Ngân hàng gửi thông báo M1 về giao dịch X90 trên tài khoản TA-01, ghi Có 4.000.000 đồng. Tệp cuối ngày có dòng S1 cũng tham chiếu đúng X90, cùng tài khoản, chiều tiền, loại tiền và số tiền. Theo quy ước của ngân hàng, hai dòng cùng xác định một giao dịch. Một dòng S2 tham chiếu X91 ghi Có thêm 4.000.000 đồng, đã được xác minh là giao dịch riêng. Khách chỉ còn thiếu 4.000.000 đồng cho kỳ phí đang xét và chưa cho phép trả trước kỳ sau.

Hãy xác định tổng thực thu, số được phân bổ vào kỳ hiện tại và số tiền cần xử lý riêng. Nêu bằng chứng phải giữ cho M1 và S1.

<details>
<summary>Đáp án gợi ý bài 1</summary>

- M1 và S1 là hai bằng chứng của X90 nên chỉ ghi nhận 4 triệu một lần.
- X91 là giao dịch riêng thêm 4 triệu; tổng thực thu là 8 triệu, không phải 12 triệu và cũng không phải 4 triệu.
- Chỉ phân bổ 4 triệu vào nghĩa vụ hiện tại còn thiếu 4 triệu.
- Phần 4 triệu còn lại phải được giữ và xử lý theo chỉ dẫn hoặc quyết định hợp lệ, không tự chuyển kỳ.
- Giữ định danh M1, S1, dữ liệu nguyên gốc và mối liên kết cả hai tới X90. Có thể chọn nguồn dùng xác nhận theo thỏa thuận nhưng không xóa nguồn còn lại.

</details>

### Bài 2. Một khoản nộp hộ cho hai hợp đồng

Có giao dịch thực nhận 15.000.000 đồng và biên nhận đúng số tiền. Bảng kê nộp hộ được xác minh ghi hợp đồng P nhận 9.000.000 đồng, hợp đồng Q nhận 6.000.000 đồng. Nghĩa vụ P còn thiếu 9 triệu, Q còn thiếu 6 triệu. Quy trình cho phép nộp hộ và chia khoản thu khi có bảng kê hợp lệ. Màn hình gợi ý đặt cả 15 triệu vào P.

Hãy nêu quyết định đúng, phép kiểm tra tiền và cách xử lý nếu bảng kê chưa được xác minh. Có cần hủy biên nhận thu chỉ vì gợi ý phân bổ sai không?

<details>
<summary>Đáp án gợi ý bài 2</summary>

- Chặn gợi ý phân bổ cả 15 triệu vào P vì vượt nghĩa vụ và sai chỉ dẫn.
- Với bảng kê đã hợp lệ, lập phân bổ P 9 triệu và Q 6 triệu, cùng truy về giao dịch và biên nhận nguồn.
- Kiểm tra 15 = 9 + 6 triệu; mỗi đích không vượt số được phép nhận và khoản thu không bị sử dụng lại.
- Không cần hủy biên nhận đúng số tiền chỉ để sửa một gợi ý nháp. Nếu phân bổ sai đã ghi nhận, điều chỉnh lớp phân bổ có lịch sử và thẩm quyền.
- Nếu bảng kê chưa được xác minh, xác nhận có khoản thực thu 15 triệu khi đủ căn cứ nhưng để chưa phân bổ; không dùng kết quả của nhánh đã xác minh.
- Người chuyển tiền vẫn là người nộp hộ, không tự trở thành bên mua hoặc người thụ hưởng của P và Q.

</details>

### Bài 3. Đảo một khoản đã từng phân bổ

Khoản thu R300 ghi Có 7.000.000 đồng, đã phân bổ 5.000.000 đồng vào nghĩa vụ U, còn giữ 2.000.000 đồng chưa phân bổ. Sau đó ngân hàng xác nhận đảo toàn bộ 7 triệu, có bằng chứng và liên kết đầy đủ. Giả định không có khoản thay thế hay nguồn tiền khác. Kết quả đã được bàn giao cho quản lý hợp đồng hôm trước.

Hãy chỉ ra số tiền thuần còn lại, vì sao không thể chỉ trừ 2 triệu tiền treo, và những liên kết cần xử lý trước khi đóng vụ việc. Không tự đưa ra kết luận về hiệu lực hợp đồng U.

<details>
<summary>Đáp án gợi ý bài 3</summary>

- Thuần của nguồn là 7 - 7 = 0 triệu.
- Chỉ giảm 2 triệu tiền treo sẽ vẫn để 5 triệu phân bổ không còn nguồn tiền hỗ trợ. Phải đưa cả phân bổ 5 triệu vào quy trình điều chỉnh phù hợp và đánh giá tác động đã bàn giao.
- Giữ giao dịch Có, giao dịch đảo, R300, phân bổ vào U và các bản ghi điều chỉnh liên kết; không xóa chứng từ gốc.
- Sau điều chỉnh, nguồn không còn tiền khả dụng và không còn phân bổ có hiệu lực dựa trên chính khoản đã đảo, trừ khi có nghiệp vụ thay thế hợp lệ được ghi nhận riêng; đề không cho nguồn thay thế.
- Thông báo thay đổi bằng chứng phí cho các bộ phận đã nhận, giữ kỳ và phiên bản báo cáo liên quan, cập nhật ngoại lệ.
- Quyết định về nghĩa vụ còn thiếu, thu hồi xác nhận hoặc trạng thái hợp đồng cần theo thẩm quyền và điều kiện áp dụng, không tự suy “đảo tiền là hợp đồng vô hiệu”.

</details>

### Bài 4. Tách phạm vi báo cáo và nghĩa vụ phí

Nghĩa vụ V là 11.000.000 đồng. Đã phân bổ từ tháng trước 3.000.000 đồng. Hôm nay có một giao dịch thực nhận 8.500.000 đồng, không có phí ngân hàng hay khoản đảo. Quy trình chỉ cho phân bổ tối đa số còn thiếu của nghĩa vụ này; chưa có chỉ dẫn cho kỳ sau.

Hãy tính thực thu hôm nay, phân bổ mới, tiền dư, tổng đã phân bổ của nghĩa vụ và số còn phải thu. Viết một đẳng thức bảo toàn đúng phạm vi hôm nay.

<details>
<summary>Đáp án gợi ý bài 4</summary>

- Thực thu hôm nay: 8.500.000 đồng.
- Đầu ngày nghĩa vụ còn thiếu: 11.000.000 - 3.000.000 = 8.000.000 đồng.
- Phân bổ mới: 8.000.000 đồng; dư chưa phân bổ: 500.000 đồng.
- Tổng phân bổ nghĩa vụ sau xử lý: 3.000.000 + 8.000.000 = 11.000.000 đồng; còn phải thu bằng 0.
- Đẳng thức đúng cho hôm nay: 8.500.000 = 8.000.000 + 500.000 đồng.
- Không ghi thực thu hôm nay thành 11.500.000 đồng bằng cách cộng số đã thu từ tháng trước; không tự đưa 500.000 đồng vào quyền lợi mới.

</details>

### Bài 5. Bằng chứng phí đến muộn và bàn giao quyền lợi

Hợp đồng W có V1 áp dụng cho sự kiện ngày 10/12 và V2 bắt đầu áp dụng từ 12/12 theo hồ sơ hợp đồng được cấp có thẩm quyền xác nhận. Khách khởi tạo một lệnh chuyển ngày 11/12, ngân hàng ghi Có ngày 12/12, doanh nghiệp nhận dữ liệu ngày 13/12. Bộ phận thu phí đang tra soát nghĩa vụ liên quan; đề không cung cấp điều khoản đủ để kết luận tác động của khoản tiền tới bảo hiểm. Một hồ sơ yêu cầu quyền lợi cho sự kiện ngày 10/12 được bổ sung chứng từ vào ngày 14/12. Màn hình hiện tại chỉ hiển thị V2.

Hãy nêu gói thông tin phải chuyển và ba kết luận không được tự đưa ra. Cần lưu ý gì nếu có một hồ sơ khác nghi trùng sự kiện hoặc cùng sử dụng một hạn mức?

<details>
<summary>Đáp án gợi ý bài 5</summary>

- Chuyển các mốc khởi tạo, ghi Có, nhận dữ liệu; nguồn ngân hàng, biên nhận, nghĩa vụ, tình trạng phân bổ, nội dung tra soát còn mở và lịch sử hợp đồng liên quan.
- Cung cấp hoặc dẫn chiếu V1 cho việc xác định phạm vi tại ngày sự kiện 10/12, không chỉ gửi màn hình V2 hiện tại.
- Không tự kết luận lệnh khởi tạo 11/12 đã là tiền thực nhận ngày 11/12; không tự kết luận khoản phí làm bảo hiểm có hiệu lực hồi tố; không tự áp quyền lợi V2 cho sự kiện 10/12.
- Đề thiếu điều khoản nên không thể kết luận chấp nhận hay từ chối quyền lợi chỉ từ ba mốc tiền.
- Chứng từ bổ sung phải liên kết hồ sơ gốc và phần đề nghị bổ sung; nghi trùng phải được kiểm tra, không tạo lượt chi trả mới tự động.
- Nếu nhiều hồ sơ dùng chung hạn mức, bàn giao định danh và biến động liên quan để luồng giải quyết quyền lợi kiểm tra tổng sử dụng và số còn lại đồng thời, không tái lập hạn mức do một lần sửa phí.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao hai bản tin cùng mô tả một giao dịch không được tạo hai lần thu?
2. Tiền đã về ngân hàng nhưng chưa rõ hợp đồng có thể được ghi nhận theo trạng thái nào?
3. Trường hợp nào một biên nhận đúng số tiền vẫn có phân bổ sai?
4. Vì sao chỉ kiểm tra tổng tiền cân chưa đủ chứng minh khớp đúng hợp đồng?
5. Khi tiền dư đã được duyệt hoàn nhưng chưa thực chi, vì sao không trừ ngay khỏi số tiền ngân hàng thực giữ?
6. Phải kiểm soát gì khi hai người cùng dùng một nguồn tiền hoặc cùng phân bổ vào một nghĩa vụ?
7. Đối soát xong có tự thay đổi bên mua, người thụ hưởng hoặc hiệu lực hợp đồng không?
8. Khi điều chỉnh phí sau chốt ảnh hưởng một hồ sơ quyền lợi đã bàn giao, cần giữ và chuyển những gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Bản tin là bằng chứng đầu vào; giao dịch mới là sự kiện tài chính. Chỉ một giao dịch thì chỉ một ảnh hưởng tiền, còn các bản tin được liên kết cùng nó.
2. Đã xác nhận nhận tiền nhưng chưa phân bổ, có ngoại lệ xác định đích, chủ xử lý và điều kiện đóng. Không ép vào hợp đồng bất kỳ.
3. R102 thu đúng 14 triệu nhưng gợi ý đặt cả 14 triệu vào B thay vì B 8 triệu và C 6 triệu. Sai ở phân bổ, không nhất thiết sai ở biên nhận.
4. Tiền có thể bị tráo đích giữa hai hợp đồng mà tổng không đổi. Cần kiểm tra danh tính nghĩa vụ, chỉ dẫn, điều kiện nhận và từng phân bổ.
5. Quyết định hoàn không đồng nghĩa ngân hàng đã chi. Cần quản lý trạng thái chờ hoàn riêng và chỉ ghi ảnh hưởng thực chi khi có căn cứ, tránh trừ hai lần.
6. Kiểm tra số khả dụng của nguồn và số còn được nhận của nghĩa vụ tại lúc chấp nhận; không cho các thao tác chồng lấn tạo tổng vượt giới hạn, đồng thời kiểm soát thử lại.
7. Không. Đó là bằng chứng phí cho luồng nghiệp vụ đúng thẩm quyền; danh tính các bên và quyết định bảo hiểm không tự thay đổi theo người chuyển tiền hoặc trạng thái khớp.
8. Giữ nguồn tiền, bản đảo hoặc điều chỉnh, lịch sử phân bổ, các mốc, kỳ báo cáo và danh sách nơi đã nhận; chuyển tác động bằng chứng phí cùng phiên bản hợp đồng liên quan. Luồng quyền lợi tiếp tục kiểm tra sự kiện, hồ sơ bổ sung hoặc trùng và hạn mức dùng chung theo sản phẩm.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Phạm vi ngân hàng, tài khoản, loại tiền và kỳ đối soát được xác định rõ.
- [ ] Có tiêu chí đánh giá nguồn dữ liệu đầy đủ, hợp lệ và đủ điều kiện xác nhận tiền.
- [ ] Sự kiện nhập dữ liệu được tách khỏi giao dịch tài chính mà nó mô tả.
- [ ] Khóa định danh giao dịch có phạm vi được ngân hàng xác nhận.
- [ ] Dữ liệu gửi lại không làm tăng khoản thu hoặc phân bổ lần thứ hai.
- [ ] Hai lần chuyển tiền thật không bị loại chỉ vì cùng số tiền và nội dung.
- [ ] Giao dịch, biên nhận, phân bổ và nghĩa vụ phí giữ định danh riêng và truy vết được.
- [ ] Vai trò người chuyển tiền, bên mua, người được bảo hiểm và người thụ hưởng không bị nhập làm một.
- [ ] Quy tắc tự động khớp có điều kiện chặn và cách giải thích quyết định.
- [ ] Nhiều ứng viên hoặc dữ liệu mâu thuẫn được giữ ngoại lệ, không ép khớp.
- [ ] Quan hệ một-nhiều và nhiều-một có căn cứ và bảo toàn tiền.
- [ ] Phần thiếu, phần dư, tiền chưa rõ đích và tiền chờ hoàn được quản lý riêng.
- [ ] Phí dịch vụ, tiền gộp và số quyết toán ròng được giải thích theo bằng chứng phù hợp.
- [ ] Các mốc khởi tạo, ghi sổ, ngày giá trị, nhận dữ liệu và ghi nhận nghĩa vụ không bị tráo đổi.
- [ ] Số dư kỳ trước không bị cộng thành dòng tiền mới trong kỳ.
- [ ] Có kiểm soát đồng thời ở cả nguồn tiền và nghĩa vụ nhận phân bổ.
- [ ] Đảo tiền và sửa phân bổ giữ lịch sử, thẩm quyền và liên kết đúng lớp.
- [ ] Điều chỉnh sau chốt truy được tới báo cáo và các bộ phận đã nhận kết quả.
- [ ] Bàn giao bằng chứng phí không tự phát hành, khôi phục hợp đồng hoặc thay đổi quyền lợi.
- [ ] Các bài kiểm thử có cả mơ hồ, trùng dữ liệu, đảo, đến muộn, nộp hộ và tác động phiên bản hoặc hạn mức.

## 17. Tổng kết

Kết quả đối soát tốt không chỉ cho biết bao nhiêu tiền đã về. Nó cho phép lần ngược từ một nghĩa vụ phí tới đúng khoản tiền, giải thích phần chưa xử lý và sửa sai mà không viết lại lịch sử hoặc tự mở rộng quyền bảo hiểm.

## 18. Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu từ kênh chính thức khi soạn bài ngày 17/12/2026. Bảng dữ liệu, mã trạng thái, thang khớp, luồng và tiêu chí nghiệm thu trong bài là phân tích cùng thiết kế minh họa, không phải mẫu bắt buộc do các văn bản quy định. Khi triển khai phải kiểm tra tiếp văn bản sửa đổi, điều kiện sản phẩm, thỏa thuận ngân hàng và quy trình được doanh nghiệp phê duyệt.

1. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): đọc Điều 17–21 để phân biệt hợp đồng, bằng chứng và nghĩa vụ phí; Điều 36–37 khi đúng bối cảnh bảo hiểm nhân thọ. Không suy rộng điều kiện của một nghiệp vụ sang mọi sản phẩm.
2. [Thông tư về cung ứng dịch vụ thanh toán không dùng tiền mặt, bản hợp nhất 75/VBHN-NHNN](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf): gồm Thông tư 15/2024/TT-NHNN và các sửa đổi được hợp nhất; chú ý Điều 4–6 về chứng từ, bằng chứng điện tử, sửa sai và tra soát. Phân biệt trách nhiệm tổ chức thanh toán với quy trình nội bộ của doanh nghiệp bảo hiểm.
3. [Nghị định 52/2024/NĐ-CP về thanh toán không dùng tiền mặt](https://vanban.chinhphu.vn/?docid=210262&pageid=27160): nguồn tra cứu khung thanh toán liên quan, không phải cơ sở tự kết luận tiền đã hoàn tất nghĩa vụ bảo hiểm chỉ từ một thông báo chuyển khoản.
4. [Thông tin chính thức về Nghị định 436/2026/NĐ-CP sửa đổi Nghị định 52/2024/NĐ-CP](https://xaydungchinhsach.chinhphu.vn/nghi-dinh-so-436-2026-nd-cp-sua-doi-bo-sung-quy-dinh-ve-thanh-toan-khong-dung-tien-mat-119261208171156647.htm): đã được ban hành nhưng có hiệu lực từ 01/03/2027. Tại mốc soạn bài 17/12/2026, không coi văn bản này đã có hiệu lực chỉ vì đã xuất hiện trong kết quả tìm kiếm.

