# Ghi nhận kiện móp, ướt hoặc hở niêm phong khi nhận chuyến

> **Trọng tâm bài học:** Ghi nhận đúng tình trạng kiện tại từng lần nhận, nối quan sát với bằng chứng, vị trí lưu giữ và người quyết định bước tiếp theo. **Nguyên tắc cốt lõi:** Nhận lưu giữ không đồng nghĩa nhận nguyên trạng hoặc được phép xử lý tiếp; ghi nhận bất thường cũng không tự xác định lỗi, bồi thường hay kết quả giao hàng.

## Mục tiêu học tập

- Phân biệt số kiện thực nhận, số kiện bất thường, số kiện đang giữ và số hồ sơ còn mở trong một lần nhận.
- Thiết kế dữ liệu quan sát móp, ướt, hở niêm phong có liên kết kiện, chuyến, bằng chứng và người lưu giữ.
- Xây dựng quy tắc chặn, duyệt đi tiếp và đóng hồ sơ theo đúng thẩm quyền, không suy diễn tình trạng bên trong.
- Kiểm chứng nhật ký quét khi gửi lại, quét bổ sung, mất kết nối hoặc cập nhật đến sai thứ tự.
- Viết tiêu chí nghiệm thu bảo vệ lịch sử bàn giao và không làm sai trạng thái lần giao hay số tiền COD.

Khi dỡ tải, một kiện hàng có thể đã đến đúng điểm nhận nhưng chưa đủ điều kiện đưa vào chia chọn hoặc giao tiếp. Nếu nhân viên chỉ quét mã “đã nhận” mà không ghi nhận bất thường, hệ thống tạo ra một lịch sử tưởng như hàng còn nguyên trạng. Nếu từ chối toàn bộ chuyến chỉ vì một kiện móp, kho lại làm đình trệ cả những kiện bình thường.

Bài học này phân tích cách ghi nhận tình trạng kiện tại lần bàn giao từ chuyến vận chuyển vào điểm nhận. Mục tiêu là xác định **kho thực nhận kiện nào, nhận trong tình trạng gì, đang giữ ở đâu, ai được quyết định bước tiếp theo và bằng chứng nào đi cùng quyết định đó**. Đây không phải quy trình kết luận lỗi của bên vận chuyển hay tự động tính bồi thường.

## 1. Phân biệt đối tượng và điều hệ thống đang xác nhận

### 1.1. Đối tượng nào mang tình trạng bất thường?

| Đối tượng | Vai trò trong nhận chuyến | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của khách, có thể gồm nhiều kiện và nhiều chặng vận chuyển | Một kiện ướt không có nghĩa toàn bộ đơn chưa đến kho hoặc toàn bộ hàng bên trong đã hỏng |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để kiểm đếm, quét và bàn giao | Quét một kiện không xác nhận các kiện khác của cùng đơn đã nhận |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng với dịch vụ, tuyến và các bên liên quan | Không mặc định luôn có quan hệ một-một giữa vận đơn, đơn hàng và kiện |
| Chuyến và bảng kê | Chuyến là hành trình bàn giao đang nhận; bảng kê là danh sách dự kiến, cần biết phiên bản đối chiếu | Có tên trong bảng kê chưa chứng minh kiện đã xuống xe |
| Lần giao | Một lần thực hiện giao cho người nhận cuối | Nhận hàng ở kho không phải một lần giao, không tạo bằng chứng giao hàng thành công |
| Hồ sơ bất thường | Hồ sơ ghi tình trạng, bằng chứng và cách xử lý một sự việc | Mở hồ sơ chưa chứng minh ai gây ra hư hỏng hoặc ai phải bồi thường |

Tình trạng móp, ướt hoặc hở niêm phong phải gắn được với **kiện cụ thể và lần nhận cụ thể**. Một kiện có thể qua nhiều điểm nhận; ghi nhận ở điểm sau không được xóa ghi nhận ở điểm trước. Cùng một kiện cũng có thể vừa móp vừa ướt, nên không ép nhân viên chỉ chọn một loại bất thường.

### 1.2. Bốn xác nhận khác nhau

Cần tách rõ các xác nhận sau trong màn hình, nhật ký và báo cáo:

1. **Có mặt vật lý:** kiện đã được quan sát hoặc quét tại điểm nhận.
2. **Nhận trách nhiệm lưu giữ:** bên nhận đã tiếp nhận quản lý kiện theo bàn giao, kể cả nhận có ghi chú ngoại lệ.
3. **Đủ điều kiện xử lý tiếp:** kiện được phép nhập luồng chia chọn, trung chuyển hoặc giao tiếp theo quy định vận hành.
4. **Đã giải quyết bất thường:** hồ sơ đã có kết luận xử lý, người duyệt và bằng chứng cần thiết.

Một kiện có thể đồng thời là “đã nhận lưu giữ”, “bao bì ướt”, “đang tạm giữ” và “hồ sơ đang chờ quyết định”. Đây là trạng thái hợp lệ, không phải dữ liệu mâu thuẫn. Ngược lại, “chưa nhận” nhưng lại có vị trí lưu giữ trong kho phải được giải thích bằng một trạng thái rõ như “đang chờ xác nhận bàn giao”, thay vì để người dùng tự đoán.

## 2. Ghi nhận điều quan sát được, không kết luận vượt bằng chứng

### 2.1. Nội dung quan sát tối thiểu

| Nhóm bất thường | Cần ghi cụ thể | Chưa thể kết luận chỉ từ bên ngoài |
|---|---|---|
| Móp, bẹp hoặc rách do biến dạng | Mặt, góc hoặc cạnh bị ảnh hưởng; mức biến dạng nhìn thấy; có rách, lộ hàng hoặc ảnh hưởng nhãn hay không | Hàng bên trong hỏng, thời điểm va đập hoặc người gây ra |
| Ướt hoặc có vết ẩm | Vị trí, phạm vi ước lượng trên bao bì; bề mặt còn ướt hay chỉ có vết khô; nhãn và mã còn đọc được hay không | Nguồn chất lỏng, toàn bộ hàng bị ướt hoặc chất lượng bên trong còn bảo đảm |
| Hở hoặc bất thường niêm phong | Loại niêm phong; vị trí; mã niêm phong dự kiến và thực tế nếu có; đứt, thiếu, bong hay có dấu thay thế nhìn thấy | Chắc chắn đã mất hàng, bên nào mở, hoặc việc mở có được phép hay không |

Mô tả “góc trên bên phải của thùng bị bẹp, có nếp gấp, chưa thấy rách” hữu ích hơn “hàng hỏng nặng”. Với vết ướt, có thể ghi “vết ẩm nhìn thấy khoảng một phần ba mặt đáy” nếu đó là quan sát thực tế; không biến tỷ lệ ước lượng thành số đo chính xác.

Không tự mở kiện để chứng minh hàng bên trong còn đủ hoặc đã hỏng. Kiểm tra nội dung chỉ được thực hiện theo quy trình và thẩm quyền của đơn vị, có người tham gia và bằng chứng phù hợp. Nếu chưa kiểm tra, ghi rõ **“chưa kiểm tra hàng bên trong”**, không dùng giá trị trống có thể bị hiểu là “không có vấn đề”.

### 2.2. Niêm phong có nhiều cấp

Niêm phong xe, niêm phong bao gom và niêm phong kiện là ba phạm vi khác nhau:

- Niêm phong xe bất thường tạo một ngoại lệ ở cấp chuyến và yêu cầu xác định các kiện liên quan. Nó không tự chứng minh từng kiện đều đã bị mở.
- Niêm phong bao gom bất thường gắn với bao và danh sách kiện thực tế trong bao. Cần làm rõ thành phần bao ở lần bàn giao đó.
- Niêm phong kiện bất thường phải gắn với chính mã kiện. Băng dính bao bì thông thường không mặc nhiên là niêm phong có mã kiểm soát.

Nếu không có mã niêm phong gốc trong dữ liệu bàn giao, ghi “chưa có mã đối chiếu”, không ghi “sai mã”. Nếu có lịch sử mở kiểm tra hợp lệ, phải liên kết biên bản hoặc sự kiện mở và niêm phong lại; không chỉ nhìn niêm phong thay thế rồi kết luận có vi phạm.

### 2.3. Đánh giá ảnh hưởng để điều hướng, không để phán quyết lỗi

Phân loại vận hành có thể dùng ba nhánh: cần bổ sung quan sát, nhận có ngoại lệ và được duyệt xử lý tiếp, hoặc tạm giữ để xác minh. Tên mức độ và điều kiện áp dụng phải do đơn vị chốt theo loại bao bì, nhóm hàng thông thường, cam kết dịch vụ và thẩm quyền tại điểm nhận.

Không đặt một ngưỡng chung như “móp dưới một tỷ lệ cố định thì luôn được giao”. Một vết móp nhỏ nhưng làm mất khả năng đọc nhãn có thể cản trở xử lý; một vết móp nhìn lớn hơn chưa chắc ảnh hưởng nội dung. Quy tắc cần tách **tình trạng quan sát** khỏi **quyết định cho đi tiếp**.

## 3. Luồng nghiệp vụ từ sàn dỡ đến hồ sơ xử lý

```mermaid
flowchart TD
    A["Chọn chuyến, lần nhận và phiên bản bảng kê"] --> B["Nhận diện kiện và ghi phạm vi quan sát"]
    B --> C{"Có bất thường quan sát được?"}
    C -->|Không| D["Ghi nhận lưu giữ và kiểm tra điều kiện đi tiếp"]
    C -->|Có| E["Tạo hoặc bổ sung hồ sơ, lưu bằng chứng"]
    E --> F["Ghi bên đang giữ, vị trí và chặn theo quy tắc"]
    F --> G["Người có thẩm quyền xét hồ sơ"]
    G --> H{"Đủ căn cứ cho đi tiếp?"}
    H -->|Chưa| I["Giữ tiếp, giao việc bổ sung và bàn giao ca"]
    I --> G
    H -->|Có| J["Lưu quyết định và gỡ đúng phạm vi chặn"]
    D --> K["Đối soát số thực nhận và việc còn mở"]
    J --> K
    I --> K
    K --> L["Kết thúc dỡ theo điều kiện đã duyệt, không tự đóng hồ sơ"]
```

Nhánh không thấy bất thường vẫn phải thỏa điều kiện tiếp nhận của đơn vị; sơ đồ không cấp quyền bỏ qua các cờ chặn khác. Hồ sơ có thể tiếp tục xác minh sau khi dỡ xong nếu đã có người nhận việc tồn.

### Bước 1: Chọn đúng lần nhận và bảng kê

Nhân viên xác định chuyến đến, điểm nhận, bên bàn giao, thời điểm thực tế và bảng kê đang đối chiếu. Nếu chuyến được dỡ nhiều đợt hoặc nhiều cửa, mỗi phiên nhận phải truy ngược được về chuyến chung để không cộng trùng số kiện.

Khi quét mã không thuộc bảng kê, hệ thống đưa vào đối soát kiện ngoài danh sách. Không tự sửa bảng kê cũ hoặc gán kiện vào một đơn gần giống để làm hết cảnh báo.

### Bước 2: Nhận diện kiện và quan sát ngay tại bàn giao

Quét mã kiện, đối chiếu nhãn và quan sát các mặt có thể tiếp cận trong lúc dỡ. Nếu chỉ nhìn được một mặt, bằng chứng không được mô tả là đã kiểm tra toàn bộ bao bì. Quét mã bao hoặc pallet chỉ xác nhận đối tượng gom; không tự tạo kết quả “đã kiểm tra nguyên trạng” cho từng kiện bên trong.

Nếu mã không đọc được, sử dụng quy trình nhận diện ngoại lệ: mã tạm có kiểm soát, ảnh nhãn còn lại, liên kết bảng kê và người xác minh. Không đoán mã rồi quét một mã của kiện khác. Khi khôi phục được mã chính thức, phải hợp nhất liên kết và tránh đếm mã tạm thành một kiện bổ sung.

### Bước 3: Mở hoặc bổ sung hồ sơ bất thường

Nhân viên chọn loại bất thường, ghi quan sát và đính kèm bằng chứng. Trước khi mở mới, hệ thống hiển thị hồ sơ đang có cho cùng kiện trong cùng lần nhận để người dùng chọn bổ sung, thay vì tạo hai vụ việc từ hai lần quét.

Nếu phát hiện thêm vết ướt sau khi đã ghi kiện móp, bổ sung đặc điểm và thời điểm phát hiện vào hồ sơ liên quan. Không đổi hồi tố mô tả ban đầu thành “đã thấy ướt ngay từ đầu” khi điều đó chưa được chứng minh. Nếu là một sự việc mới ở lần bàn giao sau, tạo hồ sơ riêng và liên kết lịch sử.

### Bước 4: Tách luồng vật lý và xác nhận bàn giao

Kiện cần tạm giữ phải được chuyển tới vị trí phù hợp, tránh làm ảnh hưởng kiện khác và tránh lẫn vào luồng xử lý bình thường. Ghi hoặc quét vị trí, người di chuyển, thời điểm và người nhận quản lý. Một cờ “tạm giữ” trên màn hình không thay thế việc tìm được kiện ngoài sàn.

Bàn giao cần chỉ rõ bên nhận đang:

- Nhận đủ hay nhận một phần số kiện dự kiến.
- Nhận có ghi nhận bất thường đối với những kiện nào.
- Chưa nhận lưu giữ kiện nào và ai đang giữ kiện đó.

Nếu bên bàn giao không đồng ý hoặc không xác nhận, lưu trạng thái tranh chấp/chưa xác nhận và bằng chứng hiện có theo quy trình. Không bấm thay xác nhận của họ. Việc ghi lại quan sát của kho không được làm thành “hai bên đã thống nhất” khi chỉ có một bên.

### Bước 5: Người có thẩm quyền quyết định

Từ hồ sơ và thực tế, người được phân quyền có thể yêu cầu kiểm tra bổ sung, cho xử lý tiếp có điều kiện, giữ tiếp, hoặc chuyển quy trình hoàn/xử lý khác đã được phép. Mỗi quyết định cần lý do, phạm vi áp dụng và người chịu trách nhiệm bước sau.

Cho phép dán gia cố hoặc thay bao bì không đồng nghĩa đã giải quyết mọi vấn đề. Khi có thao tác được duyệt, phải lưu ảnh trước và sau, liên kết mã cũ với mã mới nếu đổi nhãn, và ghi mã niêm phong mới nếu có. Lịch sử bất thường và bằng chứng gốc vẫn được giữ.

### Bước 6: Kết thúc dỡ tải và bàn giao việc còn mở

Đối soát số kiện dự kiến, số thực nhận duy nhất, số thiếu, thừa, bất thường và chưa xác nhận. Đơn vị có thể cho kết thúc công việc dỡ trong khi hồ sơ bất thường vẫn mở, nhưng phải có người tiếp nhận việc tồn và điều kiện cho phép kết thúc rõ ràng.

Không dùng một nút “hoàn tất” để đồng thời khẳng định dỡ xong, đủ kiện, nguyên trạng và hết tranh chấp. Nếu cần giữ xe hoặc chưa cho kết thúc bàn giao, quy tắc đó phải thể hiện theo thẩm quyền và tình trạng vụ việc, không phụ thuộc nhân viên có nhớ gọi điện hay không.

## 4. Dữ liệu và bằng chứng cần truy vết được

### 4.1. Hồ sơ nhận bất thường

| Nhóm dữ liệu | Trường điển hình | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh | Mã hồ sơ, mã kiện, mã lần nhận, mã chuyến, điểm nhận, liên kết vận đơn/đơn | Không gắn nhầm ảnh hoặc kết luận vào kiện cùng đơn |
| Đối chiếu | Bảng kê và phiên bản, mã bao gom, niêm phong dự kiến/thực tế nếu áp dụng | Biết dữ liệu nào đã được dùng tại thời điểm nhận |
| Quan sát | Một hoặc nhiều loại bất thường, vị trí, mô tả, phạm vi quan sát, thời điểm phát hiện | Tách sự thật được ghi nhận khỏi quyết định xử lý |
| Bằng chứng | Mã ảnh/tệp, thời điểm chụp, người ghi nhận, đối tượng và sự kiện liên quan, trạng thái tải lên | Phân biệt đã có ảnh trên thiết bị với đã lưu thành công vào hồ sơ |
| Lưu giữ | Bên đang giữ, vị trí, thời điểm nhận/chuyển, người giao/nhận | Không để kiện có hồ sơ nhưng không rõ ai đang quản lý |
| Xử lý | Cờ chặn luồng, người phụ trách, hạn xử lý nội bộ, quyết định và thẩm quyền | Không để một ghi chú bị bỏ quên giữa các ca |
| Đồng bộ | Mã sự kiện, thiết bị/nguồn, thời điểm xảy ra và thời điểm hệ thống nhận, kết quả đồng bộ | Xử lý quét trùng, mất kết nối và sự kiện đến muộn |

Danh sách trường bắt buộc nên phụ thuộc tình huống. Ví dụ, không bắt nhập “mã niêm phong gốc” nếu loại kiện không dùng niêm phong có mã; phải cho ghi lý do không áp dụng hoặc chưa có dữ liệu đối chiếu. Ngược lại, không cho hoàn tất ghi nhận ướt chỉ bằng một mã lỗi mà không có mô tả quan sát tối thiểu.

### 4.2. Bộ bằng chứng nên trả lời được câu hỏi nào?

Một bộ bằng chứng hữu ích cần nối được ba việc: **đây là kiện nào, bất thường ở đâu, được thấy trong bối cảnh bàn giao nào**. Có thể gồm ảnh toàn kiện, ảnh vùng bất thường, ảnh nhãn đọc được và ảnh niêm phong khi liên quan. Số lượng ảnh bắt buộc và trường hợp thay thế phải được chốt trong quy trình, không lấy số ảnh làm mục tiêu thay cho khả năng kiểm chứng.

- Ảnh chỉ có cận cảnh vết móp nhưng không liên kết được kiện có giá trị truy vết thấp.
- Ảnh nhãn rõ nhưng vết ướt ngoài khung hình chưa chứng minh tình trạng đã khai.
- Ảnh chụp muộn sau khi kiện đã chuyển khu phải mang đúng thời điểm và bối cảnh; không được thể hiện như ảnh ngay lúc mở cửa xe.
- Ảnh hoặc biên bản chưa tải lên phải hiện “đang chờ đồng bộ”, không hiển thị như hồ sơ đã đủ bằng chứng.

Chỉ thu thập dữ liệu cần thiết. Nhãn có thể chứa tên, số điện thoại và địa chỉ; phân quyền xem, tải và chia sẻ theo vai trò. Bản gửi cho bên xử lý chỉ nên lộ thông tin cần dùng. Bằng chứng gốc cần được bảo toàn; nếu bổ sung hoặc sửa ghi chú, lưu phiên bản, người sửa và lý do thay vì ghi đè không dấu vết.

Bằng chứng bàn giao tại kho không phải bằng chứng giao hàng cho người nhận cuối. Không đưa ảnh kiện ướt ở cửa kho vào trường ảnh giao hàng thành công để thỏa điều kiện đóng vận đơn.

## 5. Quy tắc chuyển trạng thái và xử lý dữ liệu khó

### 5.1. Không gom mọi thứ vào một trạng thái

Có thể mô hình hóa bốn trục độc lập nhưng có ràng buộc:

| Trục | Ví dụ giá trị | Quy tắc quan trọng |
|---|---|---|
| Tiếp nhận | Chờ nhận, đang đối soát, đã nhận lưu giữ, chưa nhận lưu giữ | Chỉ tăng số thực nhận khi có xác nhận nhận kiện duy nhất hợp lệ |
| Tình trạng bao bì | Chưa kiểm tra, không thấy bất thường trong phạm vi kiểm tra, móp, ướt, hở niêm phong | Tình trạng là quan sát tại một thời điểm; có thể có nhiều loại cùng lúc |
| Khả năng đi tiếp | Chưa quyết định, tạm giữ, được phép xử lý tiếp | Không được đưa kiện đang bị chặn vào chia chọn/giao tiếp chỉ vì đã quét nhận |
| Hồ sơ bất thường | Mới ghi nhận, chờ bằng chứng, chờ xác minh, chờ duyệt, đã có kết quả, đã đóng | Đóng hồ sơ không tự xóa tình trạng từng được ghi nhận |

Tên trạng thái cụ thể tùy hệ thống, nhưng ý nghĩa phải nhất quán. “Không thấy bất thường” cũng phải gắn với phạm vi kiểm tra; nó không phải chứng nhận toàn bộ nội dung hàng còn nguyên vẹn.

### 5.2. Bảng quyết định vận hành

| Sự kiện/điều kiện | Kết quả cần ghi | Điều không tự động thực hiện |
|---|---|---|
| Mã hợp lệ, đúng lần nhận, chưa có lần nhận hợp lệ trước đó | Ghi nhận kiện và quan sát; tăng một kiện thực nhận khi đã xác nhận tiếp nhận | Không xác nhận mọi kiện cùng vận đơn |
| Phát hiện móp, ướt hoặc hở niêm phong | Tạo/bổ sung hồ sơ, áp dụng chặn nếu quy tắc yêu cầu, yêu cầu vị trí lưu giữ | Không kết luận mất hàng, quy lỗi hoặc bồi thường |
| Nhận có ngoại lệ đã được các bên xác nhận | Ghi nhận lưu giữ và ngoại lệ trong cùng bàn giao | Không đổi thành “nguyên trạng” |
| Chưa đủ bằng chứng để quyết định | Giữ trạng thái chờ, nêu thiếu gì và ai bổ sung | Không tự cho đi tiếp do hết ca hoặc hết thời gian chờ |
| Người có thẩm quyền duyệt đi tiếp | Ghi quyết định, điều kiện và gỡ đúng cờ chặn thuộc phạm vi được duyệt | Không gỡ một cờ chặn khác còn hiệu lực |
| Bổ sung ghi nhận cho thấy quan sát cũ sai | Thêm bản đính chính có lý do và người xác nhận; tính lại phần hiển thị hiện hành | Không xóa dấu vết sự kiện gốc |

### 5.3. Quét trùng

Cần phân biệt hai kiểu trùng:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại vì chưa nhận được phản hồi. Dùng mã sự kiện để nhận diện; xử lý lại không được tạo thêm lần nhận, hồ sơ hay tác vụ.
- **Quét lại cùng kiện bằng sự kiện mới:** nhân viên khác quét hoặc quét để bổ sung ảnh. Kiểm tra kiện đã được nhận trong lần bàn giao đó chưa; chỉ mở lại thông tin hiện có hoặc ghi thêm quan sát phù hợp.

Một sự kiện mới không đồng nghĩa một kiện vật lý mới. Đồng thời, không cấm vĩnh viễn mọi lần quét cùng mã kiện, vì kiện đó còn được nhận ở các chặng sau. Khóa nghiệp vụ phải xét đúng lần nhận và mục đích sự kiện.

### 5.4. Cập nhật sai thứ tự

Giả sử ghi nhận “ướt, tạm giữ” xảy ra tại cửa nhận nhưng đến máy chủ sau một sự kiện chuyển khu. Không dùng nguyên tắc “bản đến sau luôn thắng” để tự giải phóng kiện hoặc làm mất quyết định mới hơn.

Cần giữ cả thời điểm xảy ra lẫn thời điểm hệ thống nhận, kiểm tra thứ tự nghiệp vụ và quan hệ giữa các sự kiện. Đồng hồ thiết bị có thể lệch, nên thời gian trên thiết bị không đủ làm bằng chứng duy nhất. Nếu thiếu sự kiện tiền đề hoặc có xung đột, đưa vào đối soát.

Nếu kiện đã chuyển vào luồng thường trước khi hệ thống biết có bất thường, tạo nhiệm vụ xác định vị trí và chặn bước tiếp theo theo quy trình. Không chỉ sửa lịch sử cho đẹp rồi mặc định kiện đã nằm ở khu tạm giữ.

### 5.5. Mất kết nối

Trong chế độ ngoại tuyến, màn hình phải thể hiện rõ dữ liệu nào mới lưu cục bộ. Có thể lưu mã kiện, quan sát, ảnh và mã sự kiện tại thiết bị để gửi lại, nhưng vận hành tại sàn vẫn phải tách kiện bất thường theo quy trình dự phòng.

Không để việc mất mạng trở thành cách vượt chặn. Nếu thiết bị chưa biết có được duyệt đi tiếp hay không, nó không được tự xác nhận quyền xử lý tiếp. Khi khôi phục kết nối, đối soát số kiện, hồ sơ, ảnh và vị trí; những mục chưa đồng bộ thành công phải có người xử lý. Không coi gửi được bản ghi văn bản là đã tải xong toàn bộ ảnh.

### 5.6. Quan hệ với COD và giao một phần

Bất thường tại kho không phải giao hàng thành công, giao thất bại cho người nhận cuối hay phát sinh thu hộ. Không ghi tăng tiền đã thu, không coi COD bằng không là bằng chứng đã đối soát, và không tự giảm khoản phải thu chỉ vì một kiện bị giữ.

Nếu một đơn có nhiều kiện và chỉ một kiện bị tạm giữ, các kiện còn lại chỉ được đi tiếp theo quy tắc cho phép tách xử lý của dịch vụ. Việc cho giao một phần và số COD được phép thu ở lần giao đó phải có quy tắc riêng; không chia tiền thu hộ theo số kiện một cách tùy ý. Khi đến bước giao, dùng lần giao, bằng chứng giao hàng và bảng kê COD để xác nhận kết quả, không dùng ghi nhận nhận chuyến thay thế.

## 6. Sản phẩm mẫu: nhận đủ nhưng không phải tất cả đều được đi tiếp

Các mã và thời điểm dưới đây là dữ liệu giả định phục vụ bài học, không phải tiêu chuẩn thời gian xử lý.

Chuyến `CX-18` đến kho `KHO-B`, bảng kê phiên bản `BK-18-v1` có 10 kiện `K01` đến `K10`. Nhân viên dỡ thực tế đủ 10 kiện và kho nhận lưu giữ cả 10, có ghi ngoại lệ. Kết quả quan sát:

| Kiện | Ghi nhận lúc nhận | Xử lý tại thời điểm kết thúc dỡ |
|---|---|---|
| K01, K02, K04, K05, K06, K08, K09 | Không thấy bất thường qua phạm vi kiểm tra được ghi nhận | Được đưa vào luồng thông thường |
| K03 | Góc thùng móp, chưa thấy rách, chưa kiểm tra bên trong | Tạm giữ chờ người có thẩm quyền quyết định |
| K07 | Đáy thùng ướt, nhãn vẫn đọc được, chưa kiểm tra bên trong | Tạm giữ, ghi vị trí khu riêng |
| K10 | Niêm phong kiện bị đứt, mã còn lại khớp dữ liệu bàn giao | Tạm giữ chờ xác minh; chưa kết luận mất hàng |

Với K07, nhân viên ghi nhận lúc `09:12` khi thiết bị mất mạng, chuyển kiện vào vị trí tạm giữ theo quy trình dự phòng. Lúc `09:18`, thiết bị gửi dữ liệu lên và gửi lại cùng sự kiện vì không nhận được phản hồi. Các kiện khác mỗi kiện có một sự kiện quét nhận hợp lệ.

Kết quả đúng của đợt nhận này:

- Số bản ghi quét thô tại máy chủ: 11, gồm một bản gửi lại của K07.
- Số sự kiện quét nhận duy nhất sau loại gửi lại: 10.
- Số kiện thực nhận lưu giữ: 10; thiếu: 0; thừa: 0.
- Số kiện có bất thường: 3; số kiện đủ điều kiện vào luồng thường ở thời điểm đó: 7.
- Số hồ sơ bất thường: 3, giả sử dùng một hồ sơ cho mỗi kiện trong lần nhận này; không tạo hồ sơ thứ hai cho K07.
- Số tiền COD phát sinh từ hoạt động nhận chuyến: không phát sinh. Không thay đổi số dư COD của vận đơn từ các sự kiện trên.

Nếu K03 sau đó được duyệt đi tiếp có điều kiện, số kiện được phép xử lý tiếp tăng từ 7 lên 8, số kiện còn giữ giảm từ 3 xuống 2. Số kiện đã nhận vẫn là 10 và số kiện từng ghi nhận bất thường vẫn là 3. Hồ sơ K03 chỉ đóng khi đáp ứng điều kiện đóng hồ sơ, không chỉ vì đã gỡ chặn.

Nếu nhân viên thấy K07 đã ở băng chuyền khi sự kiện ngoại tuyến đồng bộ lên, đây là chênh lệch giữa luồng vật lý và quyết định tạm giữ cần xử lý ngay. Không được ghi vị trí “khu riêng” như thể kiện chắc chắn còn ở đó; cần xác minh, di chuyển và ghi nhận lại vị trí thực tế.

### Sản phẩm đầu ra: biên nhận ngoại lệ và bảng bàn giao việc tồn

Để hoàn tất nhánh chính của ví dụ, giả định kho đã xác minh K07 thực sự ở vị trí tạm giữ, ảnh đã tải thành công và các bên đã xác nhận biên nhận có ngoại lệ. Các mã hồ sơ, vị trí dưới đây chỉ là dữ liệu thiết kế minh họa. Người có thẩm quyền sau đó duyệt K03 xử lý tiếp có điều kiện; K07 và K10 tiếp tục giữ để xác minh. Kết thúc công việc dỡ được duyệt riêng, kèm bàn giao rõ ba hồ sơ chưa đóng cho ca sau.

**Đầu biên nhận:** chuyến `CX-18`; điểm nhận `KHO-B`; bảng kê đối chiếu `BK-18-v1`; phạm vi một lần nhận của chuyến này; dự kiến 10, thực nhận lưu giữ 10, thiếu 0, thừa 0. Danh sách ngoại lệ là K03, K07, K10; trạng thái xác nhận của các bên và tham chiếu bằng chứng phải được lưu trong bản ghi, không chỉ in số tổng.

| Phạm vi kiện | Hồ sơ / bằng chứng liên kết | Kết quả bàn giao tại mốc sau khi duyệt K03 | Việc còn mở và người nhận việc |
|---|---|---|---|
| K01, K02, K04, K05, K06, K08, K09 | Nhật ký nhận theo mã kiện và cùng lần nhận | Đã nhận lưu giữ; được vào luồng thường theo kiểm tra áp dụng | Tổ chia chọn nhận quản lý theo bước bàn giao tiếp |
| K03 | `BT-K03`; quan sát móp, ảnh nhãn và vùng móp; quyết định của người có quyền | Đã nhận lưu giữ; cho đi tiếp có điều kiện; lịch sử móp còn nguyên | Tổ điều phối phải xác nhận bàn giao đi tiếp; hồ sơ chưa đóng khi việc này chưa xong |
| K07 | `BT-K07`; sự kiện `EV-K07` xảy ra 09:12, máy chủ nhận 09:18; ảnh và vị trí `TG-07` đã đối soát | Đã nhận lưu giữ; đang giữ tại `TG-07`; chưa kiểm tra bên trong | Tổ xử lý bất thường nhận việc xác minh và quyết định tiếp theo |
| K10 | `BT-K10`; ảnh niêm phong đứt, mã còn lại khớp bảng kê, vị trí `TG-10` | Đã nhận lưu giữ; đang giữ tại `TG-10`; chưa kết luận thiếu nội dung | Tổ xử lý bất thường xác minh theo thẩm quyền, không tự mở kiện để kết luận |

**Báo cáo tại mốc này:** 11 dòng quét thô → 10 sự kiện quét nhận duy nhất → 10 kiện đã nhận; 3 kiện từng có bất thường; 8 kiện được phép xử lý tiếp; 2 kiện đang giữ; 3 hồ sơ chưa đóng. Bản gửi lại `EV-K07` trả về kết quả đã ghi nhận, không thêm kiện hoặc hồ sơ. Mốc trước khi duyệt K03 vẫn phải tra được với kết quả 7 kiện được đi tiếp, 3 kiện đang giữ. Hai mốc báo cáo không được trộn thành một trạng thái mơ hồ.

**Bộ quy tắc đầu ra để bàn giao cho thiết kế hệ thống:**

1. Khóa nhận duy nhất theo mã kiện chính thức và đúng lần nhận; mã sự kiện dùng chống gửi lại. Các liên kết đơn hàng, vận đơn chỉ phục vụ truy vết, không thay khóa kiện.
2. Khi ghi nhận bất thường, lưu nhiều loại quan sát nếu cần; lưu phạm vi kiểm tra và giá trị “chưa kiểm tra bên trong”. Không cho bản ghi quan sát tự tạo kết luận lỗi hoặc tiền bồi thường.
3. Tăng số thực nhận khi nhận lưu giữ hợp lệ; cờ giữ không trừ ngược số đã nhận. Chỉ quyết định đúng quyền mới gỡ cờ chặn thuộc phạm vi quyết định đó.
4. Chỉ hiển thị đủ bằng chứng khi tệp liên quan đã tải và liên kết thành công. Việc hoàn tất dỡ yêu cầu đối soát và người nhận việc tồn, không bắt buộc tự đóng mọi hồ sơ.
5. Không ghi nhận POD thành công hoặc COD đã thu từ biên nhận tại kho. Các kiện được đi tiếp vẫn phải qua điều kiện giao và đối soát riêng.

**Vì sao chọn thiết kế này?**

1. Tách “đã nhận” và “được đi tiếp” giữ đúng trách nhiệm lưu giữ: tổ xử lý vẫn tìm được K07 dù kiện không vào chia chọn; báo cáo không biến kiện đang giữ thành hàng chưa đến.
2. Tách số dòng quét, sự kiện và kiện giúp giải thích được 11 → 10 → 10, đồng thời cho phép thêm ảnh hoặc quan sát mà không tăng sản lượng nhận giả.
3. Giữ mốc quyết định và hồ sơ mở riêng giúp ca sau biết K03 đã được đi tiếp nhưng còn việc xác nhận bàn giao. Một thao tác gỡ chặn không xóa nghĩa vụ hoàn tất hồ sơ.
4. Gắn bằng chứng với vị trí đã xác minh ngăn việc nhầm ảnh đồng bộ thành công với kiện đã ở đúng chỗ. Nếu xuất hiện nhánh K07 ở băng chuyền như trên, bảng phải đổi thành vị trí chưa xác minh, tạo nhiệm vụ tìm kiện và chỉ cập nhật vị trí sau xác nhận thực tế.

Như vậy, luồng đầu-cuối kết thúc ở biên nhận có ngoại lệ và bàn giao việc tồn có người chịu trách nhiệm. Đây không phải kết luận bồi thường, cũng không tuyên bố các hồ sơ bất thường đã giải quyết xong.

## 7. Quy tắc nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây minh họa điều hệ thống và vận hành phải chứng minh. Trước triển khai, cần thay tên quyền, trạng thái và bằng chứng bằng cấu hình đã được đơn vị xác nhận.

### 7.1. Ghi nhận và tạm giữ

```gherkin
Given kiện K07 thuộc bảng kê BK-18-v1 và chưa được nhận trong lần nhận hiện tại
When nhân viên xác nhận nhận lưu giữ, ghi đáy thùng ướt và chọn tạm giữ
Then số kiện thực nhận tăng đúng 1
And hồ sơ liên kết đúng kiện, lần nhận, chuyến và người ghi nhận
And tình trạng bên trong là chưa kiểm tra
And kiện bị chặn khỏi bước xử lý tiếp thuộc phạm vi tạm giữ
And vị trí lưu giữ phải được ghi hoặc hiện là việc chưa hoàn tất có người phụ trách
```

### 7.2. Quét trùng và bổ sung quan sát

```gherkin
Given sự kiện EV-K07 đã được ghi nhận thành công
When thiết bị gửi lại EV-K07
Then không tăng số kiện thực nhận và không tạo hồ sơ bất thường mới
And thiết bị nhận được kết quả liên kết đến bản ghi đã có

Given K03 đã có hồ sơ ghi nhận móp trong lần nhận hiện tại
When nhân viên khác quét lại K03 và bổ sung ảnh
Then ảnh được liên kết với hồ sơ đúng phạm vi
And không tạo thêm một kiện thực nhận
And quan sát gốc vẫn truy vết được
```

### 7.3. Ngoại tuyến và cập nhật đến muộn

```gherkin
Given quan sát ướt và ảnh của K07 mới được lưu cục bộ
When thiết bị chưa tải ảnh lên thành công
Then hồ sơ không được hiển thị là đã đủ bằng chứng tại máy chủ
And kiện không được tự giải phóng chỉ vì thiết bị đang mất kết nối

Given có sự kiện tạm giữ đến muộn trong khi K07 đã có ghi nhận chuyển khu
When hệ thống đối soát các sự kiện
Then không ghi đè mù theo thứ tự nhận dữ liệu
And giữ thời điểm xảy ra, thời điểm nhận và dấu vết các sự kiện
And tạo yêu cầu xác minh vị trí hoặc xử lý xung đột khi chưa đủ căn cứ
```

### 7.4. Thẩm quyền, bàn giao và kết quả cấp chuyến

- Người không có quyền gỡ chặn không thể đưa K10 vào luồng thường bằng cách sửa loại bất thường thành “khác”. Thao tác bị từ chối có thông tin để truy vết.
- Khi bên bàn giao chưa xác nhận ngoại lệ, biên bản không được thể hiện “hai bên đã đồng ý”; trạng thái chưa xác nhận và bên đang giữ kiện phải rõ.
- Nếu chỉ 9 trên 10 kiện được nhận lưu giữ, màn hình không được báo nhận đủ chỉ vì đã có 10 mã dự kiến trong bảng kê. Kiện thứ mười phải có kết quả xử lý riêng.
- Kết thúc dỡ tải với 3 hồ sơ còn mở không tự đóng các hồ sơ, không bỏ chủ sở hữu và không xóa hạn xử lý nội bộ.
- Kiện đã được duyệt đi tiếp vẫn giữ lịch sử bất thường. Việc gia cố bao bì không tự chứng minh hàng bên trong nguyên vẹn.
- Không sự kiện nào trong nhóm nhận chuyến được tạo lần giao thành công hoặc ghi nhận tiền COD đã thu.

## 8. Những điểm BA cần chốt với vận hành

Trước khi nghiệm thu quy trình nhận kiện bất thường, cần có câu trả lời rõ cho các vấn đề trực tiếp ảnh hưởng sàn dỡ:

- Kiện, bao gom và niêm phong được nhận diện bằng gì? Dữ liệu niêm phong dự kiến lấy từ lần bàn giao nào?
- Ai được ghi nhận, xác nhận nhận có ngoại lệ, kiểm tra nội dung, duyệt đi tiếp và đóng hồ sơ? Những quyền này có được tách biệt không?
- Bất thường nào buộc tạm giữ, trong điều kiện nào được nhận có ngoại lệ và bước tiếp theo bị chặn ở đâu?
- Bộ bằng chứng tối thiểu cho từng loại là gì? Khi thiết bị hỏng hoặc mất mạng, ai chịu trách nhiệm bổ sung và đối soát?
- Nếu chỉ một bên xác nhận, chuyến có được rời điểm nhận không, do ai quyết định, và bên nào tiếp tục giữ kiện?
- Thời gian chờ được tính từ lúc phát hiện, lúc tiếp nhận hay lúc đồng bộ? Ai nhận việc khi đổi ca và ai xử lý quá hạn?
- Khi xử lý tiếp một phần, quy tắc nào bảo vệ những kiện còn giữ và không làm sai trạng thái đơn, vận đơn, lần giao hoặc COD?
- Báo cáo có tách số kiện thực nhận, số kiện từng có bất thường, số kiện đang bị giữ và số hồ sơ còn mở không?

Điểm cốt lõi là giữ được chuỗi **kiện thực tế → quan sát tại bàn giao → bằng chứng → người lưu giữ → quyết định xử lý**. Một bản ghi tốt không chỉ cho biết “kiện bị móp”, mà còn giúp ca sau tìm đúng kiện, biết việc gì chưa xong và không vô tình đẩy hàng đi tiếp hay làm sai đối soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “đã nhận nguyên trạng” ngay sau khi quét thấy kiện | Gộp có mặt, nhận lưu giữ và chất lượng vào một trạng thái; mất ngoại lệ trên biên nhận | Sai: K07 đã nhận nên nguyên trạng → Đúng: đã nhận lưu giữ, đáy ướt, đang giữ, chưa kiểm tra bên trong |
| Gắn ảnh vết móp cho cả vận đơn nhiều kiện | Dùng đối tượng quá rộng; khó xác định kiện liên quan và giữ nhầm kiện không có vấn đề | Liên kết ảnh với đúng mã kiện, lần nhận và hồ sơ; kiểm tra nhãn trước khi lưu; chỉ tổng hợp lên vận đơn để tra cứu |
| Gửi lại sự kiện hoặc quét bổ sung lại tăng sản lượng | Đếm dòng thay vì kiểm soát sự kiện và phạm vi nhận; số thực nhận lớn hơn thực tế | Cùng mã sự kiện trả kết quả đã có; sự kiện mới cùng kiện/lần nhận chỉ bổ sung quan sát khi phù hợp; kiểm thử cả hai loại trùng |
| Niêm phong đứt thì chọn ngay “mất hàng do lái xe” | Nhảy từ quan sát sang kết luận nội dung và trách nhiệm; hồ sơ có cáo buộc không đủ căn cứ | Ghi niêm phong đứt, mã dự kiến/thực tế, trạng thái chưa kiểm tra; chuyển xác minh theo quyền, không tự mở kiện hoặc tự quy lỗi |
| Tải ảnh xong là đóng hồ sơ hoặc dùng bản đồng bộ đến sau để gỡ giữ | Nhầm đủ tệp với đủ điều kiện xử lý; thứ tự mạng làm mất chặn đang cần | Kiểm tra điều kiện đóng, quyết định có quyền và việc tồn; đối soát quan hệ sự kiện, giữ dấu vết hai mốc thời gian, không dùng “đến sau thắng” |
| Màn hình ghi khu giữ nhưng không có người xác nhận kiện ở đó | Chỉ quản lý cờ điện tử, bỏ luồng vật lý; ca sau không tìm được kiện hoặc hàng đi nhầm | Xác minh vị trí, ghi người giao/nhận quản lý; nếu chưa tìm được thì hiện vị trí chưa xác minh và giao nhiệm vụ tìm, không điền vị trí mong muốn |
| Một kiện bị giữ thì tự giảm COD theo tỷ lệ kiện | Nhầm tiếp nhận kho với lần giao và thỏa thuận thu hộ; có thể gây lệch bảng kê COD | Không đổi tiền đã thu khi nhận chuyến; chỉ cho giao một phần và thu COD theo quy tắc được duyệt, đối chiếu bằng lần giao, POD và bảng kê COD |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập với dữ liệu giả định; không cộng số kiện hoặc kết quả giữa các bài. Chỉ xét hàng thông thường và bằng chứng được phép thu thập, không cần mở kiện để làm bài.

1. **Bài 1 — Phân loại kết quả nhận.** Bảng kê `BK-A` có A01–A06. Kho đã nhận lưu giữ A01–A05; A06 vẫn do bên bàn giao giữ trên xe và lần nhận chưa kết thúc. A03 có vết ướt, đang giữ; bốn kiện còn lại đã đủ điều kiện đi tiếp. Hãy lập một dòng báo cáo gồm dự kiến, đã nhận, chưa nhận, bất thường, đang giữ, được đi tiếp; viết câu mô tả trách nhiệm đối với A06 và giải thích có thể gọi là “thiếu chưa rõ ở đâu” hay không.
2. **Bài 2 — Nhật ký trùng và bổ sung.** Trong một lần nhận, máy chủ có năm dòng theo thứ tự: `E201/B01/nhận lưu giữ`; `E202/B02/nhận lưu giữ, ướt`; gửi lại nguyên `E202`; `E203/B02/bổ sung quan sát móp`; `E204/B03/nhận lưu giữ`. B02 có một hồ sơ cho cùng sự việc, không có sự việc mới. Tính số dòng thô, sự kiện duy nhất mọi loại, kiện đã nhận và hồ sơ bất thường; nêu cách lưu quan sát B02. Nếu B02 đến kho tiếp theo trong lần nhận khác, quy tắc chống trùng có được từ chối mọi lần nhận B02 không?
3. **Bài 3 — Ngoại tuyến và thứ tự đến.** Với C01, sự kiện “ướt, yêu cầu tạm giữ” có thời điểm thiết bị ghi 14:02 nhưng máy chủ nhận 14:10; sự kiện chuyển vào luồng thường có thời điểm thiết bị ghi 14:05, máy chủ nhận 14:06. Ảnh còn chờ tải và chưa xác minh vị trí hiện tại. Hãy ghi trạng thái vận hành an toàn, ba việc cần đối soát và ba tiêu chí nghiệm thu Given–When–Then. Không giả định đồng hồ thiết bị đã chính xác.
4. **Bài 4 — Thiết kế bàn giao ngoại lệ.** Bảng kê `BK-D-v1` có D01–D04, kho thực nhận lưu giữ cả bốn theo thẩm quyền của bên nhận. D01, D02 không thấy bất thường và đủ điều kiện xử lý tại kho; D03 có niêm phong đứt, mã còn lại khớp mã dự kiến; D04 có vết ẩm trên đáy. Quy tắc nội bộ yêu cầu giữ D03, D04 và chỉ trưởng ca được quyết định đi tiếp. Bên bàn giao từ chối xác nhận ngoại lệ. D01 và D03 cùng đơn `O-D`, COD của đơn là 600.000 đồng; chưa có quy tắc cho giao/thu một phần. Hãy lập bảng kết quả theo kiện gồm tình trạng, quyền đi tiếp, chủ thể đang giữ và việc tồn; tổng hợp số kiện; quy định trạng thái xác nhận biên nhận và tác động COD; viết bốn tiêu chí Given–When–Then cho thẩm quyền, xác nhận một phía, giao một phần và kết thúc dỡ. Không tự đặt kết quả bồi thường hoặc cho xe rời điểm nhận khi chưa có quy tắc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1.** Dự kiến 6; đã nhận 5; chưa nhận 1; bất thường 1; đang giữ 1; được đi tiếp 4. A06 vẫn thuộc quản lý của bên bàn giao và phải được đối soát trước khi kết thúc lần nhận. Không gọi A06 là thiếu chưa rõ vị trí vì đã biết còn trên xe; đồng thời không được báo kho nhận đủ. A03 vẫn tính vào 5 kiện đã nhận vì chặn xử lý tiếp không hủy trách nhiệm lưu giữ.
2. **Bài 2.** Có 5 dòng thô, 4 sự kiện duy nhất mọi loại, 3 kiện đã nhận và 1 hồ sơ bất thường. `E203` là sự kiện quan sát, không phải kiện thứ tư; B02 có hai loại quan sát ướt và móp trong cùng hồ sơ, mỗi bổ sung giữ người và thời điểm ghi nhận. Bản gửi lại `E202` không tạo tác dụng nghiệp vụ lần hai. Không cấm B02 nhận ở kho tiếp theo: khóa nhận phải gồm đúng lần nhận, còn mã sự kiện bảo vệ việc gửi lại trong phạm vi sự kiện đó.
3. **Bài 3.** C01 cần chặn bước xử lý tiếp theo theo quy tắc tạm giữ, vị trí hiện tại là chưa xác minh, bằng chứng chưa đủ tại máy chủ; không khai kiện đã ở khu giữ. Ba việc đối soát: xác minh chuỗi sự kiện và độ tin cậy thời gian; xác minh vị trí/người đang giữ rồi ghi bàn giao thực tế; đối soát ảnh và giao người xử lý phần chưa tải. Lý do là mạng và đồng hồ thiết bị không chứng minh luồng vật lý hiện tại. Tiêu chí mẫu:
   - Given sự kiện giữ đến sau sự kiện chuyển khu, When đối soát phát hiện xung đột, Then không ghi đè mù mà giữ lịch sử và tạo việc xác minh vị trí có người phụ trách.
   - Given ảnh còn chờ tải, When xem hồ sơ trên máy chủ, Then hiện thiếu bằng chứng và không cho đóng chỉ dựa vào bản ghi văn bản.
   - Given thiết bị chưa có quyết định hợp lệ cho đi tiếp, When nhân viên thử xác nhận đi tiếp trong lúc mất mạng, Then không tự cấp quyền vượt chặn và hướng về quy trình dự phòng được duyệt.
4. **Bài 4.** Bảng kết quả tối thiểu như dưới đây; ảnh, quan sát và người ghi phải liên kết đúng D03, D04. Có 4 kiện nhận lưu giữ, 2 kiện bất thường, 2 kiện đang giữ và 2 kiện đủ điều kiện xử lý tại kho; không có kết quả giao hàng cuối từ các con số này.

   | Kiện | Quan sát và đi tiếp | Bên đang giữ / việc tồn |
   |---|---|---|
   | D01 | Không thấy bất thường trong phạm vi kiểm tra; được xử lý tại kho, chưa đồng nghĩa được giao một phần | Kho; xác minh chính sách giao/thu hộ của O-D trước khi đưa sang lần giao |
   | D02 | Không thấy bất thường trong phạm vi kiểm tra; được xử lý tại kho | Kho; bàn giao bước tiếp theo theo luồng thường |
   | D03 | Niêm phong đứt, mã còn lại khớp; giữ, chưa kết luận mất nội dung | Kho; trưởng ca tiếp nhận quyết định, người phụ trách xác minh và bằng chứng |
   | D04 | Vết ẩm ở đáy; giữ, chưa kiểm tra bên trong | Kho; ghi vị trí giữ, bằng chứng và người nhận việc xác minh |

   Biên nhận phải thể hiện kho đã ghi nhận một phía, bên bàn giao chưa xác nhận/từ chối xác nhận theo thực tế; không giả chữ ký và không suy ngược thành cả bốn kiện chưa nhận lưu giữ. COD 600.000 đồng không bị đổi, không phát sinh tiền đã thu, không tự phân bổ 300.000 đồng cho D01. Điều kiện kết thúc dỡ hoặc cho chuyến rời điểm nhận chưa có phải được chốt với đúng thẩm quyền, không tự suy ra từ việc đủ bốn kiện. Bốn tiêu chí mẫu:
   - Given người thao tác không phải trưởng ca, When thử gỡ giữ D03, Then từ chối và lưu vết; sửa tên loại bất thường không được vượt quyền.
   - Given bên bàn giao chưa xác nhận, When xuất biên nhận, Then hiện đúng tình trạng xác nhận một phía và bên đang lưu giữ, không ghi “hai bên thống nhất”.
   - Given chưa có quy tắc giao/thu một phần cho O-D, When đề xuất giao riêng D01 và chia COD theo kiện, Then không tự tạo lần giao thành công hoặc tiền đã thu; chuyển xác minh chỉ dẫn trước khi thực hiện.
   - Given còn hồ sơ D03, D04 và điều kiện kết thúc dỡ chưa được chốt, When yêu cầu hoàn tất, Then yêu cầu quyết định đúng quyền, đối soát và người nhận việc tồn; không tự đóng hồ sơ hoặc cho xe rời điểm nhận.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống `CX-18` ở mục 6 tại mốc kết thúc dỡ ban đầu, trước khi K03 được duyệt đi tiếp, và trả lời trước khi xem phần đối chiếu:

1. Vì sao kho có thể báo nhận đủ 10 kiện nhưng chỉ có 7 kiện được vào luồng thông thường?
2. Nhân viên đề xuất đóng hồ sơ K07 sau khi tải ảnh lên thành công. Điều kiện nào còn thiếu để chấp nhận đề xuất này?
3. K10 có niêm phong đứt nhưng mã còn lại khớp bảng kê. Có thể ghi “đã xác nhận mất hàng” không? Cần lưu điều gì thay thế?
4. Nếu K03 và K04 thuộc cùng đơn, K03 được giữ còn K04 đi tiếp, hệ thống cần kiểm tra gì trước khi cho giao một phần và thu COD?
5. Báo cáo lấy số dòng nhật ký quét làm số kiện thực nhận sẽ sai thế nào? Nếu đổi sang đếm mã kiện trên toàn bộ mạng lưới mà không xét lần nhận, có giải quyết đúng không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. “Nhận đủ” phản ánh số kiện đã tiếp nhận lưu giữ. “Được đi tiếp” phản ánh quyết định vận hành. Ba kiện bất thường đang bị giữ không làm mất sự kiện kho đã nhận chúng.
2. Tải xong ảnh chỉ giải quyết tình trạng thiếu bằng chứng. Cần có kết quả xác minh/đánh giá theo quy trình, quyết định đúng thẩm quyền, các việc còn mở đã được xử lý và điều kiện đóng hồ sơ đã đáp ứng. Chưa có những điều đó thì hồ sơ vẫn mở.
3. Không. Cần ghi đúng niêm phong đứt, mã thực tế khớp mã dự kiến, tình trạng quan sát, bằng chứng, người bàn giao và trạng thái chưa kiểm tra hoặc kết quả kiểm tra được phép nếu đã có. Kết luận mất hàng cần căn cứ riêng.
4. Kiểm tra dịch vụ và chỉ dẫn đã được phê duyệt có cho tách giao không, kiện nào được phép giao, cách xác nhận kết quả từng lần giao và quy tắc thu COD tương ứng. Không lấy phần trăm kiện đi tiếp để tính tiền phải thu.
5. Đếm dòng sẽ báo 11 thay vì 10 trong ví dụ. Đếm mã kiện toàn mạng lưới lại bỏ mất những lần nhận hợp lệ ở các chặng khác. Cần phân biệt sự kiện duy nhất và kiện duy nhất trong đúng phạm vi lần nhận.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ truy vết được đúng mã kiện, lần nhận, chuyến, điểm nhận và phiên bản bảng kê dùng để đối chiếu.
- [ ] Tình trạng bao bì cho phép nhiều loại cùng lúc, ghi được phạm vi quan sát và “chưa kiểm tra bên trong”, không ép suy luận hàng hỏng hoặc mất.
- [ ] Biên nhận tách rõ có mặt vật lý, nhận lưu giữ, quyền đi tiếp và trạng thái hồ sơ; không gộp thành một nút xác nhận nguyên trạng.
- [ ] Số dự kiến, thực nhận duy nhất, chưa nhận, thừa và bất thường đối soát được; quét gửi lại hoặc bổ sung ảnh không làm tăng số kiện.
- [ ] Ảnh liên kết đúng kiện và lần nhận, có thời điểm/người ghi; ảnh chờ tải không được đánh dấu là đã đủ bằng chứng trên máy chủ.
- [ ] Kiện giữ có vị trí thực tế và bên đang quản lý; nếu chưa xác minh thì hiện rõ và có người nhận nhiệm vụ xác minh, không điền vị trí dự định.
- [ ] Người không có quyền không thể gỡ giữ bằng thay loại bất thường; quyết định hợp lệ chỉ gỡ đúng phạm vi chặn, vẫn giữ lịch sử và cờ chặn khác.
- [ ] Ca kiểm thử sự kiện đến muộn lưu cả thời điểm xảy ra và thời điểm máy chủ nhận, không chọn kết quả chỉ theo lần đến cuối.
- [ ] Ca kiểm thử mất mạng giữ rõ trạng thái cục bộ, đồng bộ lại có chống trùng và đối soát riêng tệp ảnh; không tự cấp quyền đi tiếp khi chưa có quyết định.
- [ ] Biên nhận một phía không bị trình bày là hai bên đã thống nhất; kết thúc dỡ hoặc rời điểm nhận tuân theo quy tắc và thẩm quyền đã chốt.
- [ ] Hồ sơ chưa đóng có việc tồn, người phụ trách và điều kiện đóng; hoàn tất dỡ hoặc gỡ giữ không tự đóng hồ sơ, xóa ảnh hay quan sát gốc.
- [ ] Nhận chuyến không tạo POD thành công, không ghi tiền COD đã thu hoặc chia COD theo số kiện; truy cập và chia sẻ ảnh nhãn giới hạn theo vai trò và mục đích.

## Tài liệu tham khảo

1. [GS1 — Logistic Label Guideline](https://www.gs1.org/): Tra hướng dẫn nhãn logistics và định danh đơn vị logistics bằng SSCC để thiết kế liên kết nhãn, kiện và bảng kê; SSCC không phải bằng chứng về tình trạng bên trong. Có thể tìm tài liệu theo đúng tên tại cổng tiêu chuẩn GS1.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất theo đối tượng, thời điểm, địa điểm và bước nghiệp vụ; dùng đối chiếu cấu trúc nhật ký nhận, chuyển vị trí và xử lý sự kiện đến muộn, không thay quyết định vận hành của đơn vị.
3. [UNECE — Convention on the Contract for the International Carriage of Goods by Road (CMR)](https://unece.org/): Tra Điều 8, 9 và 30 về kiểm tra tình trạng bên ngoài, ghi nhận bảo lưu và giá trị của chứng từ bàn giao trong phạm vi công ước. Phải xác định phạm vi áp dụng của hợp đồng/chặng vận chuyển; không coi CMR là quy trình bắt buộc cho mọi lần nhận nội bộ hoặc căn cứ tự động quy lỗi, bồi thường.
