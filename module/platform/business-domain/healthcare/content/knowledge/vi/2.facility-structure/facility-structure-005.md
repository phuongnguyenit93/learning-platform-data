# Quản lý thiết bị dùng chung giữa các phòng thực hiện

> **Trọng tâm bài học:** Phân tích cam kết thiết bị dùng chung theo đúng tài sản, khoảng chiếm dụng, vị trí và người chịu trách nhiệm bàn giao, không chỉ dựa vào phòng trống. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi mọi tài nguyên bắt buộc cùng khả dụng; giữ riêng trạng thái phân bổ, lượt thực hiện, kết quả và khoản thu để thay đổi ở một nhánh không làm mất lịch sử ở nhánh khác.

## Mục tiêu học tập

- Phân biệt thiết bị cụ thể, nhóm công suất, bộ thiết bị và các đối tượng hồ sơ, lịch hẹn, lượt khám, chỉ định, lượt thực hiện, kết quả.
- Tính khoảng chiếm dụng có khoảng đệm và kiểm chứng xung đột thiết bị độc lập với xung đột phòng.
- Đặc tả vòng đời giữ tạm, xác nhận, bàn giao, chờ giải phóng và các nhánh hết hạn, hủy hoặc chậm trả.
- Thiết kế kiểm soát xác nhận đồng thời, gửi lại yêu cầu và thay đổi phân bổ mà không tạo cam kết hay khoản thu lặp.
- Kiểm chứng gộp hồ sơ trùng, hủy dịch vụ đã thu và điều chỉnh kết quả với quyền truy cập, dấu vết và phần tiền từng bên chịu được bảo toàn.

## Bối cảnh và phạm vi bài học

Một cơ sở có nhiều phòng thực hiện nhưng không nhất thiết mỗi phòng có một bộ thiết bị riêng. Một thiết bị di động, một trạm ghi nhận hoặc một bộ phụ trợ có thể được điều chuyển giữa các phòng theo lịch. Nếu hệ thống chỉ kiểm tra phòng trống, hai lượt khám có thể cùng được xác nhận dù đều cần đúng một thiết bị. Nếu chỉ kiểm tra giờ bắt đầu dịch vụ, lịch vẫn có thể xung đột vì chưa tính thời gian chuẩn bị, vận chuyển và hoàn tất bàn giao.

Bài này tập trung vào cách phân tích nghiệp vụ quản lý thiết bị dùng chung: mô hình hóa tài nguyên, phân bổ theo thời gian, kiểm soát bàn giao, xử lý gián đoạn và liên kết với lượt thực hiện dịch vụ. Đây là một phần của vận hành cơ sở y tế từ đặt lịch, tiếp nhận, lượt khám, chỉ định đến trả kết quả, viện phí và đối chiếu quyền lợi bảo hiểm. Không trình bày lại kỹ thuật BA cơ bản; không hướng dẫn vận hành kỹ thuật thiết bị, chẩn đoán hoặc điều trị.

Các mã, khoảng thời gian, khoản tiền và quy tắc trong ví dụ là giả lập để kiểm chứng hệ thống. Chúng không phải định mức chuyên môn, quy trình an toàn thiết bị hay quy định thanh toán áp dụng cho cơ sở thực tế. Khi triển khai, người có thẩm quyền của cơ sở phải xác nhận các điều kiện sử dụng, thời gian chuẩn bị, năng lực phòng và quy tắc ưu tiên.

Sau bài học, người phân tích cần mô tả được không chỉ “thiết bị đang ở đâu”, mà cả “thiết bị đang được cam kết cho ai, trong khoảng nào, ai được thay đổi cam kết và khi nào có thể tái sử dụng”.

## 1. Định danh tài nguyên và các đối tượng không được gộp chung

### 1.1. Đơn vị quản lý là gì?

Trước khi thiết kế màn hình đặt thiết bị, cần thống nhất đơn vị tài nguyên:

- **Loại thiết bị** diễn tả nhóm năng lực mà dịch vụ cần, không xác định một máy vật lý.
- **Thiết bị cụ thể** là tài sản có mã duy nhất, trạng thái và lịch sử riêng. Hai thiết bị cùng loại không mặc nhiên thay thế được nhau trong mọi dịch vụ hoặc mọi phòng.
- **Bộ thiết bị** là tập hợp thành phần phải có đủ để thực hiện một công việc. Nếu một thành phần bị dùng riêng, bộ có thể không còn sẵn sàng.
- **Nhóm thiết bị tương đương** là tập được cơ sở phê duyệt cho một nhu cầu cụ thể, tại một địa điểm và thời kỳ hiệu lực nhất định.

Một nhóm có ba máy không có nghĩa là mọi thời điểm đều có công suất ba. Một máy có thể bảo trì, một máy đang bàn giao và máy còn lại đã được giữ cho dịch vụ khác. Không dùng số lượng tài sản trong danh mục làm số lượng còn đặt được.

Có hai cách phân bổ cần phân biệt rõ:

| Cách phân bổ | Hệ thống cam kết điều gì? | Điều phải kiểm soát |
|---|---|---|
| Gán ngay mã thiết bị | Một tài sản cụ thể đã được giữ cho khoảng sử dụng | Lịch riêng, vị trí và điều kiện phù hợp của tài sản đó |
| Giữ công suất theo nhóm, gán mã sau | Một đơn vị năng lực trong nhóm đã được cam kết | Số máy khả dụng theo từng khoảng; hạn chót gán mã; khả năng phân bổ thật sự theo phòng, vị trí và yêu cầu dịch vụ |

Bài thực hành dưới đây chọn cách gán ngay mã thiết bị để dễ kiểm chứng. Nếu cơ sở dùng giữ công suất theo nhóm, cần thêm bước bảo đảm phân công được tài sản cụ thể, thay vì chỉ so tổng số lượt với tổng số máy.

### 1.2. Phân biệt các đối tượng của chuỗi khám chữa bệnh

| Đối tượng | Ý nghĩa trong bài này | Liên hệ với thiết bị |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và tập thông tin được quản lý lâu dài | Không phải một dòng lịch thiết bị; có thể được chuẩn hóa khi phát hiện hồ sơ trùng |
| Lịch hẹn | Cam kết thời gian dự kiến tiếp nhận hoặc thực hiện | Có thể phát sinh nhu cầu giữ thiết bị nhưng chưa chứng minh dịch vụ đã thực hiện |
| Lượt khám | Một lần tiếp nhận và xử lý nghiệp vụ tại cơ sở | Là ngữ cảnh của chỉ định và các dịch vụ trong lượt; không đồng nhất với lịch hẹn |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cho người bệnh trong ngữ cảnh phù hợp | Xác định nhu cầu nguồn lực; một chỉ định có thể cần nhiều loại tài nguyên |
| Lượt thực hiện dịch vụ | Một lần tổ chức thực hiện theo chỉ định | Ghi nhận phòng, người thực hiện, thiết bị và thời gian thực tế |
| Phân bổ thiết bị | Cam kết sử dụng một tài sản hoặc công suất trong khoảng xác định | Có trạng thái, chủ sở hữu cam kết, phiên bản và lịch sử thay đổi riêng |
| Kết quả | Thông tin đầu ra của lượt thực hiện được kiểm soát và phát hành theo quyền | Liên kết lượt thực hiện và phiên bản; không phải trạng thái “đã trả thiết bị” |
| Dòng viện phí | Khoản phải thu, đã thu hoặc điều chỉnh gắn với dịch vụ | Không được tạo thêm chỉ vì thiết bị chuyển phòng hoặc phân bổ đổi mã |

Một lịch hẹn có thể đổi giờ nhiều lần nhưng chỉ định vẫn còn hiệu lực. Một phân bổ bị hủy để đổi thiết bị không đồng nghĩa chỉ định bị hủy. Người bệnh không đến có thể khiến lịch hẹn và cam kết nguồn lực được giải phóng, nhưng không được suy diễn thành “đã thực hiện” hoặc “đã có kết quả”.

### 1.3. Sở hữu, quản lý và sử dụng là ba quan hệ khác nhau

Thiết bị có thể thuộc đơn vị quản lý tài sản, do một tổ điều phối giữ lịch, nhưng được nhiều phòng sử dụng. Cần xác định riêng:

- Đơn vị chịu trách nhiệm quản lý tài sản và lịch bảo trì.
- Đầu mối có quyền xác nhận khả dụng và điều chuyển.
- Phòng đang giữ thiết bị thực tế.
- Phòng được phân bổ tiếp theo.
- Người giao, người nhận và thời điểm xác nhận từng chặng.

Không tự động thay “đơn vị quản lý” khi máy được chuyển sang phòng khác. Không coi vị trí dự kiến trong lịch là bằng chứng máy đã đến nơi.

## 2. Chuyển nhu cầu dịch vụ thành điều kiện phân bổ

### 2.1. Điều kiện phù hợp phải có hiệu lực theo thời gian

Đối với mỗi dịch vụ, cơ sở cần duy trì quy tắc tương thích: loại hoặc nhóm thiết bị được phép dùng; phòng được phép tiếp nhận; các thành phần bắt buộc; điều kiện sẵn sàng phải được xác nhận; thời lượng và khoảng đệm được người có thẩm quyền phê duyệt. Bài toán ở đây là biểu diễn và kiểm tra các điều kiện, không tự đặt tiêu chí kỹ thuật.

Ví dụ, cùng loại thiết bị nhưng E-01 chỉ được phân bổ cho phòng R-A và R-B trong cơ sở C-01. Một yêu cầu ở R-C không được chấp nhận chỉ vì E-01 đang trống. Cần kiểm tra cả hiệu lực của quan hệ thiết bị–phòng–dịch vụ tại thời điểm dự kiến thực hiện.

Khi quy tắc thay đổi, các phân bổ đã xác nhận phải được rà soát tác động. Không sửa danh mục rồi ngầm làm các lịch cũ trở thành hợp lệ hoặc không hợp lệ mà không có người xử lý.

### 2.2. Khoảng chiếm dụng khác với giờ thực hiện dịch vụ

Tối thiểu phải phân biệt:

1. Khoảng dự kiến thực hiện dịch vụ tại phòng.
2. Khoảng thiết bị bị chiếm dụng, gồm các phần chuẩn bị, vận chuyển và hoàn tất bàn giao cần thiết theo quy trình của cơ sở.
3. Khoảng thực tế và thời điểm sẵn sàng được xác nhận.

Có thể biểu diễn các mốc theo cách sau:

```text
Bắt đầu chiếm dụng
    → chuẩn bị/đưa tới phòng
    → bắt đầu dịch vụ
    → kết thúc dịch vụ
    → hoàn tất các bước sau sử dụng và bàn giao
    → xác nhận sẵn sàng cho phân bổ kế tiếp
```

Các phần thời gian này không bắt buộc có độ dài giống nhau giữa mọi dịch vụ hay mọi cặp phòng. Nếu thiết bị đã nằm ở phòng đích, yêu cầu vận chuyển có thể khác so với khi phải chuyển khu. Hệ thống phải biết căn cứ tính khoảng đệm; không gán một số phút cố định không có chủ sở hữu nghiệp vụ.

Bài thực hành dùng khoảng nửa mở `[bắt đầu, kết thúc)`: phân bổ kết thúc 09:00 không xung đột về thời gian với phân bổ bắt đầu 09:00. Tuy nhiên, vẫn phải đủ điều kiện chuyển tiếp về vị trí và sẵn sàng thực tế. Không dùng quy ước này để bỏ qua một bàn giao chưa hoàn thành.

### 2.3. Các bất biến nghiệp vụ

Các quy tắc sau là cơ sở cho kiểm thử:

- Một thiết bị đơn năng lực không có hai phân bổ đang chiếm công suất bị chồng khoảng thời gian.
- Phân bổ phải nằm trong thời gian thiết bị được phép sử dụng, không trùng khoảng khóa bảo trì hoặc ngừng sử dụng đã xác nhận.
- Cần đồng thời đáp ứng phòng, thiết bị và các nguồn lực bắt buộc khác của lượt thực hiện. Chấp nhận riêng một nguồn lực không đủ để xác nhận toàn bộ lịch.
- Một thành phần không được đồng thời bị cam kết như tài sản lẻ và như một phần của bộ thiết bị.
- Không bắt đầu lượt thực hiện nếu thiết bị chưa được xác nhận sẵn sàng, đúng vị trí và phù hợp với nhu cầu đã duyệt.
- Thời gian kết thúc dịch vụ không tự động là thời điểm giải phóng thiết bị. Bước xác nhận sẵn sàng có thể xảy ra sau đó.
- Chuyển thiết bị, chuyển phòng, đổi giờ hoặc hủy phân bổ đều phải có người thực hiện, lý do và dấu thời gian.
- Hủy phân bổ không tự xóa lịch sử sử dụng, kết quả hoặc chứng từ thu tiền.

Các ngoại lệ khẩn phải do quy trình và người có thẩm quyền của cơ sở quyết định. Phần mềm không tự suy ra ưu tiên y khoa từ thông tin lịch hẹn hay số tiền thanh toán.

### 2.4. Chống đặt trùng khi nhiều người thao tác cùng lúc

Kiểm tra một lần lúc mở màn hình không ngăn được đặt trùng. Hai nhân viên có thể cùng nhìn thấy E-01 đang trống, sau đó cùng bấm xác nhận.

Yêu cầu nghiệp vụ nên diễn đạt bằng kết quả quan sát được:

> Tại thời điểm xác nhận, hệ thống phải kiểm tra lại toàn bộ tài nguyên bắt buộc và chỉ tạo một cam kết hợp lệ cho cùng một công suất. Nếu có người xác nhận trước, yêu cầu còn lại không được nhận thông báo thành công; phải hiển thị nguồn lực đã hết khả dụng và cho chọn lại.

Cần thỏa thuận thêm:

- Có cho giữ chỗ tạm trong lúc hoàn tất tiếp nhận hoặc thanh toán hay không?
- Giữ tạm hết hạn lúc nào và đồng hồ nào là căn cứ?
- Giữ tạm có chiếm công suất như đã xác nhận hay không?
- Khi xác nhận lịch tổng thể thất bại, những tài nguyên giữ tạm được giải phóng theo quy tắc nào?
- Yêu cầu gửi lại sau mất mạng có trả về cùng mã phân bổ hay tạo bản ghi mới?

Mỗi yêu cầu tạo cam kết nên có mã yêu cầu duy nhất. Việc gửi lại cùng yêu cầu không được tạo thêm phân bổ hoặc thêm khoản phải thu. Đây là yêu cầu chống lặp ở mức nghiệp vụ, không phụ thuộc công nghệ triển khai.

## 3. Vòng đời thiết bị, phân bổ và bàn giao

### 3.1. Không dồn mọi trạng thái vào một cột

Nên tách ít nhất ba chiều thông tin:

| Chiều thông tin | Ví dụ trạng thái hoặc dữ kiện | Câu hỏi trả lời |
|---|---|---|
| Tình trạng sử dụng của tài sản | Được phép sử dụng, ngừng sử dụng, khóa bảo trì | Tài sản có đủ điều kiện để tiếp tục được phân bổ không? |
| Trạng thái phân bổ | Giữ tạm, đã xác nhận, đang thực hiện, chờ giải phóng, hoàn tất, hủy, hết hạn | Công suất đang được cam kết hoặc sử dụng cho yêu cầu nào? |
| Vị trí và bàn giao | Đang ở kho, tại phòng, đang vận chuyển, người giữ hiện tại | Ai đang giữ và tài sản thực tế ở đâu? |

Một thiết bị có thể đang được phép sử dụng, ở kho và có lịch đã xác nhận cho chiều nay. Từ “rảnh” đơn lẻ không diễn đạt được tình huống này. Tương tự, một phân bổ đã hoàn tất không có nghĩa tài sản không thể bị ngừng sử dụng ngay sau đó.

### 3.2. Luồng chuẩn đề xuất để cơ sở thẩm định

1. **Phát sinh nhu cầu:** từ lịch hẹn hoặc chỉ định, xác định dịch vụ và phòng dự kiến. Nêu rõ trường hợp được đặt trước khi có chỉ định chính thức.
2. **Tìm phương án:** kiểm tra thiết bị phù hợp, khoảng chiếm dụng, vị trí trước–sau và các nguồn lực liên quan.
3. **Giữ tạm hoặc xác nhận:** ghi mã nguồn yêu cầu, mã thiết bị, khoảng dự kiến và phiên bản phân bổ. Gửi lại cùng yêu cầu không làm nhân bản lịch.
4. **Chuẩn bị và bàn giao:** ghi nhận thiết bị xuất phát từ đâu, người giao và người nhận. Việc này không phải một dịch vụ mới của người bệnh.
5. **Bắt đầu thực hiện:** đối chiếu người bệnh, lượt thực hiện, chỉ định, phòng và thiết bị. Chỉ những vai trò được phép mới xác nhận bắt đầu.
6. **Kết thúc thực hiện:** lưu giờ thực tế và liên kết đầu ra. Nếu chưa hoàn thành các bước bàn giao sau sử dụng, phân bổ chuyển sang chờ giải phóng, chưa được coi là sẵn sàng.
7. **Xác nhận sẵn sàng:** người có trách nhiệm ghi nhận điều kiện theo quy trình cơ sở; giải phóng công suất và cập nhật vị trí thực tế.
8. **Đối soát:** so kế hoạch với thực tế, kiểm tra các khoản điều chỉnh và các lịch kế tiếp bị tác động.

Sơ đồ dưới đây bổ sung các điểm quyết định vào luồng trạng thái phân bổ. Nhánh chậm hoặc thiếu điều kiện quay về điều phối, không tự chuyển thành đã thực hiện:

```mermaid
flowchart TD
    A["Nhu cầu từ lịch hẹn hoặc chỉ định"] --> B["Kiểm tra tương thích và mọi nguồn lực bắt buộc"]
    B --> C{"Đủ điều kiện và không chồng khoảng?"}
    C -->|Không| D["Từ chối phương án và chuyển điều phối"]
    D --> B
    C -->|Có| E["Giữ tạm có hạn và mã yêu cầu chống lặp"]
    E --> F{"Xác nhận trước hạn và kiểm tra lại đạt?"}
    F -->|Có| G["Đã xác nhận phân bổ"]
    F -->|Hết hạn hoặc không đạt| H["Hết hạn hoặc hủy giữ tạm theo quy tắc; giữ lịch sử"]
    G --> I{"Đúng vị trí và đã xác nhận sẵn sàng?"}
    I -->|Chưa| J["Chặn bắt đầu; xử lý chậm hoặc đổi phương án có lưu vết"]
    J -->|Giữ phương án và chờ bàn giao| I
    J -->|Đổi phương án| B
    I -->|Có| K["Đang thực hiện; ghi giờ và thiết bị thực dùng"]
    K --> L["Kết thúc dịch vụ; chờ giải phóng"]
    L --> M["Xác nhận bàn giao và sẵn sàng thực tế"]
    M --> N["Hoàn tất phân bổ; đối soát lịch kế tiếp"]
    G -->|Hủy trước thực hiện| O["Hủy phân bổ; xử lý chỉ định và viện phí riêng"]
```

Sau khi đã bắt đầu, không dùng “hủy phân bổ” như thể chưa có sử dụng. Cần ghi nhận lượt thực hiện bị dừng hoặc không hoàn thành, thời gian đã dùng và cách xử lý chi phí theo quy tắc được duyệt. Lịch sử thực tế phải còn.

### 3.3. Thay đổi có kiểm soát

**Đổi phòng hoặc thiết bị trước khi thực hiện:** kiểm tra lại tương thích, khoảng vận chuyển, các lịch trước–sau và nguồn lực mới. Chỉ giải phóng phương án cũ khi phương án thay thế đã được xác nhận theo một giao dịch nhất quán, hoặc đặt toàn bộ yêu cầu vào trạng thái chờ điều phối rõ ràng. Không để giao diện báo “đã đổi” trong khi mất cả lịch cũ lẫn lịch mới.

**Chậm trả thiết bị:** cập nhật giờ sẵn sàng dự kiến, tìm toàn bộ phân bổ bị ảnh hưởng theo thứ tự thời gian và chuyển tới điều phối. Không tự sửa hàng loạt giờ hẹn của người bệnh. Mỗi phương án điều chỉnh phải được xác nhận và có trạng thái thông báo riêng.

**Ngừng sử dụng đột xuất:** chặn các xác nhận mới trong phạm vi hiệu lực, giữ nguyên lịch sử đã thực hiện, đánh dấu các cam kết tương lai cần giải quyết. Không tự chuyển sang thiết bị cùng loại chưa được phê duyệt thay thế. Nếu đang thực hiện, phần mềm hỗ trợ ghi nhận và chuyển việc tới người có thẩm quyền; không đưa ra quyết định chuyên môn.

**Khóa bảo trì định kỳ:** khoảng khóa là một nguồn làm giảm khả dụng, không phải lịch hẹn của người bệnh. Nếu khóa mới trùng với phân bổ đã xác nhận, hệ thống phải chỉ rõ xung đột để người có quyền xử lý, không âm thầm ghi đè.

**Người bệnh không đến:** chỉ giải phóng khi đạt điều kiện không đến được cơ sở duyệt. Thiết bị đã được chuẩn bị hoặc đã vận chuyển vẫn cần được xác nhận bàn giao và sẵn sàng. Không giải phóng chỉ vì lịch hẹn qua giờ bắt đầu.

## 4. Dữ liệu, quyền truy cập và dấu vết cần giữ

### 4.1. Dữ liệu tối thiểu cho một phân bổ

| Nhóm dữ liệu | Trường cần phân tích |
|---|---|
| Định danh | Mã phân bổ, mã yêu cầu chống lặp, cơ sở, thiết bị hoặc nhóm công suất, phiên bản |
| Nguồn nhu cầu | Mã lịch hẹn nếu có, mã chỉ định, mã lượt thực hiện; không thay tất cả bằng một mã hồ sơ |
| Kế hoạch | Phòng đích, giờ dịch vụ dự kiến, khoảng chiếm dụng thiết bị, nguồn quy tắc khoảng đệm |
| Thực tế | Giờ bắt đầu/kết thúc thực hiện, giờ sẵn sàng, thiết bị thực dùng, vị trí và người nhận |
| Kiểm soát | Trạng thái, người tạo/xác nhận/thay đổi, lý do đổi hoặc hủy, phiên bản trước đó |
| Liên quan | Các mã bàn giao, sự cố vận hành, kết quả và dòng viện phí được phép liên kết |

Mỗi sự kiện bàn giao cần có tài sản cụ thể, điểm giao, điểm nhận, người giao, người nhận, thời điểm và tình trạng xác nhận. Trạng thái “đã gửi yêu cầu chuyển” khác “đã nhận tại phòng”. Nếu dùng quét mã, việc quét sai tài sản phải bị phát hiện; quét mã không tự thay thế quyền xác nhận.

Giờ kế hoạch và giờ thực tế lưu riêng. Người được sửa sai dữ liệu thực tế phải nêu lý do và lưu trước–sau; không ghi đè để làm báo cáo đúng lịch hơn. Việc sửa dữ liệu quá khứ không được tái tạo thêm một lượt thực hiện.

### 4.2. Phân quyền theo công việc, không theo việc có tài khoản

| Vai trò minh họa | Được làm | Không mặc nhiên được làm |
|---|---|---|
| Tiếp nhận/đặt lịch | Xem khả dụng, tạo nhu cầu, đổi lịch trong phạm vi được giao | Xem toàn bộ kết quả, tự xác nhận sẵn sàng kỹ thuật hoặc thay tiêu chí phù hợp |
| Điều phối tài nguyên | Phân bổ, điều chuyển, xử lý xung đột theo phạm vi cơ sở | Sửa nội dung kết quả hoặc tự điều chỉnh quyền lợi bảo hiểm |
| Nhân viên phòng thực hiện | Xác nhận nhận máy, bắt đầu/kết thúc công việc được giao | Xóa lịch sử sử dụng hoặc tự hoàn tiền |
| Bộ phận quản lý thiết bị | Cập nhật tình trạng và khóa sử dụng theo quyền | Đọc thông tin lâm sàng không cần cho việc quản lý tài sản |
| Người có quyền phát hành kết quả | Phát hành hoặc điều chỉnh kết quả trong phạm vi được phân công | Sửa lịch phân bổ và chứng từ thanh toán không thuộc nhiệm vụ |
| Thu ngân/đối soát | Xử lý khoản thu, hoàn/khấu trừ và phân chia bên chịu phí theo quyền | Sửa chỉ định hoặc kết quả để hợp thức hóa khoản thu |
| Kiểm soát/kiểm toán nội bộ | Tra cứu dấu vết theo phạm vi được cấp | Thay đổi lịch sử đã ghi nhận |

Lịch điều phối chỉ nên hiển thị dữ liệu người bệnh cần thiết để tránh nhầm lượt, không phải toàn bộ hồ sơ hoặc kết quả. Nhân viên vận chuyển có thể cần mã bàn giao và điểm đến, không cần xem nội dung y khoa. Quyền phải xét cơ sở, đơn vị, loại thao tác và phạm vi người bệnh được phân công, không chỉ nhãn vai trò.

Cần ghi cả thao tác bị từ chối có ý nghĩa kiểm soát, ví dụ người điều phối thử phát hành bản sửa kết quả. Nhật ký phải hỗ trợ truy vết mà không trở thành nơi sao chép tràn lan dữ liệu nhạy cảm.

### 4.3. Gộp hồ sơ trùng không phải gộp lịch sử tài nguyên

Khi hai hồ sơ được xác minh là cùng một người, nghiệp vụ gộp cần duy trì mã tham chiếu hoặc bảng ánh xạ để các lịch hẹn, lượt khám, chỉ định, lượt thực hiện và chứng từ cũ vẫn truy xuất được. Chỉ người có quyền mới được thực hiện sau quy trình xác minh của cơ sở.

Không gộp hai chỉ định chỉ vì chúng cùng mã dịch vụ và sau đó cùng trỏ về một người bệnh. Có thể đó là hai nhu cầu khác nhau. Nếu sau khi gộp phát hiện hai lịch hẹn thực sự là bản trùng của cùng một nhu cầu, người có quyền phải xác định bản giữ lại và xử lý hủy riêng. Phân bổ và khoản thu không được tự biến mất.

### 4.4. Điều chỉnh kết quả không viết lại việc thiết bị đã được dùng

Kết quả cần liên kết tới lượt thực hiện và phiên bản phát hành. Khi có điều chỉnh được phê duyệt, tạo phiên bản mới với lý do, người thực hiện, thời điểm và liên kết phiên bản bị thay thế. Bản cũ còn truy vết theo quyền; màn hình sử dụng thông thường phải phân biệt bản hiện hành với bản đã bị thay thế.

Nếu điều chỉnh là sửa thông tin về thiết bị thực dùng, cần sửa bản ghi thực hiện theo quyền và lưu vết riêng, đồng thời xác định kết quả nào bị ảnh hưởng. Không chỉ sửa danh mục tài sản rồi cho rằng mọi kết quả cũ đã được sửa. Không mặc nhiên thu thêm tiền hay tạo lượt sử dụng thiết bị mới khi phát hành bản điều chỉnh.

## 5. Ranh giới với viện phí và quyền lợi bảo hiểm

### 5.1. Sử dụng tài nguyên không đồng nghĩa phát sinh khoản thu mới

Cần tách ba lớp:

- **Theo dõi sử dụng thiết bị:** phục vụ điều phối, truy vết và đo công suất.
- **Phân bổ chi phí nội bộ:** phục vụ quản trị giữa các đơn vị nếu cơ sở có áp dụng.
- **Viện phí của người bệnh và các bên chi trả:** được xác định theo dịch vụ, bảng giá, điều kiện quyền lợi và thỏa thuận áp dụng.

Máy đổi từ R-A sang R-B không tự tạo thêm dịch vụ thu tiền. Thay máy theo điều phối cũng không tự khiến người bệnh trả hai lần. Nếu có phụ phí hoặc cơ chế tính phí riêng, phải thể hiện thành quy tắc được phê duyệt, có căn cứ giá và điều kiện áp dụng, không suy từ số lần di chuyển tài sản.

Một dịch vụ có thể được thực hiện nhưng phần bảo hiểm đang chờ xác nhận. Ngược lại, một dịch vụ đã thu tiền có thể chưa có thiết bị để thực hiện. Vì vậy trạng thái “đã thu” không được dùng làm trạng thái “đã làm”, và trạng thái “đã giữ thiết bị” không phải bằng chứng một bên bảo hiểm chấp nhận chi trả.

### 5.2. Xác định phần từng bên chịu

Đối với mỗi dòng viện phí, phải lưu ít nhất: tổng giá trị, bên chịu phí, phần đã xác nhận hay mới dự kiến, tiền đã thu theo từng bên, điều chỉnh và số còn phải thu/hoàn. Tách người bệnh, bên bảo hiểm và bên tài trợ/chi trả khác nếu có. Không hiển thị một con số “còn thiếu” chung khiến thu ngân không biết phải thu ai.

Ví dụ hoàn toàn giả lập: một dịch vụ 600.000 đồng được xác nhận phân chia 350.000 đồng cho bên bảo hiểm, 50.000 đồng cho bên tài trợ và 200.000 đồng cho người bệnh. Tổng phần chịu là 600.000 đồng. Ví dụ này không thể hiện tỷ lệ quyền lợi mặc định hoặc điều kiện được hưởng của bất kỳ chương trình nào.

Nếu một phần đang chờ duyệt, phải ghi trạng thái dự kiến và người xử lý tiếp. Không biến khoản dự kiến thành cam kết bảo hiểm; cũng không tự chuyển toàn bộ khoản đó sang người bệnh khi chưa có quy tắc xử lý được phê duyệt.

### 5.3. Hủy dịch vụ đã thu tiền

Khi chỉ định/dịch vụ bị hủy trước khi thực hiện, cần phối hợp hai nhánh độc lập nhưng có liên kết:

1. **Nguồn lực:** hủy phân bổ, giải phóng công suất đúng điều kiện, giữ lịch sử và xác nhận tình trạng thiết bị nếu đã điều chuyển.
2. **Tài chính:** xác định dòng phí, phần từng bên chịu, khoản thực thu, khoản phải đảo/điều chỉnh và khoản thực sự phải hoàn. Thực hiện theo quyền và giữ chứng từ liên quan.

Không xóa dòng phí hoặc sửa số tiền thu ban đầu về 0 để làm mất dấu vết. Không ghi “đã hoàn” trước khi có xác nhận giao dịch hoàn tương ứng. Nếu đã lập yêu cầu đối chiếu với bên bảo hiểm hoặc bên tài trợ, phải xử lý trạng thái yêu cầu đó, không chỉ hoàn tiền mặt cho người bệnh.

Việc nguồn lực đã được giải phóng không bắt buộc phải chờ ngân hàng xử lý xong hoàn tiền. Tuy nhiên, hồ sơ nghiệp vụ hủy phải cho thấy rõ nhánh hoàn tiền còn tồn và ai chịu trách nhiệm theo dõi.

## 6. Sản phẩm mẫu: đặc tả một lượt dùng thiết bị từ cam kết đến đối soát

### 6.1. Bối cảnh và đầu vào

Kịch bản này độc lập với các bài thực hành bên dưới. Tại cơ sở giả lập C-02, E-20 là thiết bị duy nhất đáp ứng DV-20 và được duyệt sử dụng tại R-X, R-Y. Dịch vụ kéo dài 35 phút, cần 10 phút trước và 15 phút sau dịch vụ; dùng khoảng nửa mở, không có tài nguyên bắt buộc nào khác bị thiếu. Đây là dữ kiện do cơ sở giả lập phê duyệt, không phải định mức thiết bị thực tế. Các mốc đều thuộc ngày giả lập D2, cùng múi giờ cơ sở.

- HS-20, LH-20, LK-20, CD-20 lần lượt là hồ sơ, lịch hẹn, lượt khám và chỉ định; lượt thực hiện dự kiến là TH-20. Các mã không thay thế lẫn nhau.
- Y-20 yêu cầu PH-20 cho E-20 tại R-X, dịch vụ 13:10–13:45; khoảng chiếm dụng dự kiến 13:00–14:00. Lúc kiểm tra xác nhận, phòng và thiết bị đều đáp ứng toàn bộ điều kiện trong khoảng này.
- PH-21 là cam kết kế tiếp cho một chỉ định khác, tại R-Y, dịch vụ 14:10–14:45; khoảng chiếm dụng dự kiến 14:00–15:00.
- VP-20 có giá 600.000 đồng, phần chịu đã xác nhận gồm bảo hiểm 350.000 đồng, tài trợ 50.000 đồng và người bệnh 200.000 đồng. Chỉ người bệnh đã thanh toán 200.000 đồng; hai bên còn lại chưa thanh toán. Việc thanh toán này không thay thế xác nhận tài nguyên.
- E-20 được xác nhận ở R-X và sẵn sàng lúc 13:00; TH-20 thực hiện 13:10–13:45. Bàn giao sau sử dụng bị chậm, tới 14:05 mới xác nhận sẵn sàng tại điểm nhận cho PH-21.
- Khi điều phối kiểm tra lại, R-Y trống 14:20–14:55, E-20 không có khóa hay cam kết khác tới 15:10. Phương án PH-21 đổi sang dịch vụ 14:20–14:55, chiếm dụng 14:10–15:10, được người có quyền xác nhận lúc 14:06 và ghi nhận đã thông báo lúc 14:07. Chuẩn bị chỉ bắt đầu theo phương án mới từ 14:10, không ghi lùi mốc bắt đầu. Không tự dịch chuyển lịch nếu các điều kiện này chưa được xác nhận.

### 6.2. Bộ đầu ra hoàn chỉnh cho kịch bản

**Bảng diễn tiến và bằng chứng cần lưu**

| Bước | Sự kiện nghiệp vụ | Đầu ra cần quan sát |
|---|---|---|
| 1 | Nhận Y-20, kiểm tra lại lúc xác nhận | Một PH-20 phiên bản 1 gắn CD-20, TH-20, E-20 và R-X; khoảng dự kiến 13:00–14:00; lưu người xác nhận và căn cứ khoảng đệm |
| 2 | Người gửi mất phản hồi rồi gửi lại cùng Y-20 | Trả lại PH-20 hiện có cùng trạng thái; không tạo phân bổ hoặc dòng phí thứ hai |
| 3 | Nhận máy và bắt đầu đúng quyền | Bản ghi bàn giao có bên giao/nhận, E-20, R-X, mốc 13:00; TH-20 bắt đầu 13:10 sau kiểm tra sẵn sàng |
| 4 | Kết thúc TH-20 lúc 13:45 | Lưu giờ kết thúc; PH-20 chuyển chờ giải phóng, chưa coi E-20 là rảnh |
| 5 | Nhận biết sẽ trễ mốc sẵn sàng 14:00 | PH-21 được gắn việc điều phối và người xử lý; chặn bắt đầu chuẩn bị khi tài nguyên chưa sẵn sàng; không sửa lịch sử PH-20 để che chậm |
| 6 | Xác nhận sẵn sàng thực tế 14:05 | PH-20 hoàn tất; giờ sẵn sàng thực tế là 14:05, kế hoạch 14:00 vẫn được giữ để đối soát |
| 7 | Xác nhận phương án thay thế cho PH-21 lúc 14:06 | PH-21 phiên bản 2 giữ nguyên mã cam kết, dịch vụ 14:20–14:55, chiếm dụng 14:10–15:10; lưu phiên bản 1, lý do chậm bàn giao, người duyệt và mốc đã thông báo 14:07 |
| 8 | Người được phân công phát hành kết quả TH-20 | KQ-20 phiên bản 1 liên kết TH-20 và E-20 thực dùng; điều phối chỉ thấy trạng thái cần thiết, không mặc nhiên đọc nội dung |
| 9 | Đối soát tài nguyên và VP-20 | Ghi chênh lệch sẵn sàng +5 phút; VP-20 vẫn có một dịch vụ, không thu thêm vì đổi giờ PH-21 hay chậm bàn giao |

**Ảnh chụp trạng thái nghiệp vụ cuối kịch bản**

| Bản ghi | Trạng thái và dữ liệu phải bảo toàn |
|---|---|
| PH-20 / TH-20 | Phân bổ hoàn tất, một lượt thực hiện; kế hoạch chiếm dụng 13:00–14:00; bắt đầu thực hiện 13:10, kết thúc 13:45, sẵn sàng 14:05 |
| PH-21 | Đã xác nhận phiên bản 2 cho 14:10–15:10; chưa được ghi là hoàn tất chỉ vì đã đổi giờ; phiên bản 1 còn truy vết |
| KQ-20 | Phiên bản 1 đã phát hành theo quyền, tham chiếu TH-20; không phải bằng chứng thay cho bàn giao thiết bị |
| VP-20 | Tổng nghĩa vụ 600.000 đồng; người bệnh chịu 200.000, đã thu 200.000, còn thu 0; bảo hiểm chịu 350.000, đã thu 0, còn thu 350.000; tài trợ chịu 50.000, đã thu 0, còn thu 50.000; không có hoàn tiền trong kịch bản này |
| Nhật ký | Đủ mã Y-20, PH-20/PH-21, phiên bản trước–sau, người thao tác, thời điểm, lý do và liên kết bàn giao; truy cập theo phạm vi công việc |

**Tiêu chí nghiệm thu Given–When–Then cho sản phẩm**

| Mã | Given — tiền điều kiện | When — sự kiện | Then — kết quả |
|---|---|---|---|
| AC-01 | E-20 và R-X đều hợp lệ cho khoảng 13:00–14:00 | Người có quyền xác nhận Y-20 | Có đúng một PH-20; cam kết PH-21 kế tiếp không bị xóa |
| AC-02 | PH-20 đã được tạo từ Y-20 | Gửi lại đúng Y-20 và cùng nội dung | Trả PH-20 hiện có, không tạo thêm bản ghi hoặc phí |
| AC-03 | TH-20 đã kết thúc, chưa có xác nhận bàn giao | Đến mốc bắt đầu chiếm dụng 14:00 của PH-21 | Không báo E-20 sẵn sàng chỉ theo giờ kế hoạch; tạo việc điều phối có người xử lý |
| AC-04 | Sẵn sàng thực tế 14:05, phòng và lịch sau đã được kiểm tra đạt | Xác nhận đổi PH-21 | Cùng mã PH-21 có phiên bản mới và thông báo riêng; phương án cũ còn lịch sử; không báo đổi thành công nếu một kiểm tra thất bại |
| AC-05 | Chỉ thay đổi giờ sử dụng tài nguyên, không có dịch vụ mới | Đối soát VP-20 | Không nhân bản 600.000 đồng; giữ phần chịu, thực thu và công nợ của từng bên |

### 6.3. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Tách kế hoạch với thực tế:** 14:00 là mốc cam kết, 14:05 là bằng chứng bàn giao. Giữ cả hai mới nhận diện được chậm 5 phút và tìm đúng PH-21 bị ảnh hưởng; sửa kế hoạch thành 14:05 mà không lưu phiên bản sẽ làm mất căn cứ đối soát.
2. **Một mã yêu cầu, một cam kết:** Y-20 xử lý trường hợp gửi lại sau mất mạng. Khóa chống lặp theo yêu cầu không được biến thành quy tắc cấm mọi chỉ định khác của cùng người bệnh, vì các nhu cầu khác nhau vẫn có thể hợp lệ.
3. **Đổi phương án theo phiên bản:** PH-21 phiên bản 2 phải vượt kiểm tra tổng thể trước khi được cam kết. Nếu R-Y không trống hoặc có khóa 15:00–15:30, phương án 14:10–15:10 không hợp lệ; giữ lịch sử và trạng thái cần điều phối, không tự báo thành công hay chuyển sang thiết bị chưa được phê duyệt. Khoảng 14:05–14:10 là chờ sau sẵn sàng, không phải thời gian sử dụng thêm hay khoản thu mới.
4. **Tách tài nguyên, kết quả và tiền:** Chậm bàn giao không tự tạo dịch vụ, sửa kết quả hay thay bên chịu phí. Người điều phối được xử lý PH-21 nhưng không có quyền tự phát hành KQ-20 hoặc giảm nghĩa vụ VP-20.

Nhánh chậm là ngoại lệ của lượt chuẩn, không phải chỉ là cảnh báo trên lịch: nó phải có chủ sở hữu, phương án được xác nhận, người được thông báo và bằng chứng bàn giao. Nếu chưa tìm được phương án, đầu ra đúng là “chờ điều phối”, không phải một giờ hẹn mới chưa được bảo đảm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Phòng trống nên cho xác nhận dù thiết bị đang dùng ở phòng khác | Chỉ kiểm tra lịch phòng; tạo hai cam kết cho một tài sản | Kiểm tra đồng thời phòng, E-01 và khoảng chiếm dụng gồm khoảng đệm. Sai: chỉ so 08:40–09:15. Đúng: kiểm tra E-01 cho 08:30–09:30 |
| Hai nhân viên đều nhận “thành công” vì cùng nhìn thấy ô trống | Kết quả tìm kiếm bị coi là cam kết; không kiểm tra lại khi xác nhận | Chỉ một yêu cầu được cam kết cho cùng công suất; yêu cầu còn lại nhận lỗi xung đột rõ ràng. Gửi lại cùng mã yêu cầu phải trả cam kết cũ |
| Lấy giờ kết thúc dịch vụ làm giờ rảnh, hoặc sửa giờ thực tế cho khớp kế hoạch | Dồn thực hiện và bàn giao thành một trạng thái; lịch kế tiếp nhận thiết bị chưa sẵn sàng, báo cáo che mất chậm | Giữ trạng thái chờ giải phóng, ghi mốc sẵn sàng thực tế riêng và tạo việc điều phối. Sửa dữ liệu thực tế phải có lý do, người có quyền và giá trị trước–sau |
| Gộp HS-09 vào HS-01 rồi xóa luôn CD-09 hoặc nhân bản PH-01 sang hồ sơ mới | Nhầm hợp nhất định danh với hợp nhất nhu cầu; mất lịch sử hoặc tăng giả số lượt | Duy trì mã/ánh xạ và nguồn gốc; chỉ hủy nhu cầu sau khi xác minh trùng theo quyền; số phân bổ không tự đổi khi gộp hồ sơ |
| Hủy dịch vụ giá 600.000 đồng rồi hoàn đủ 600.000 đồng cho người bệnh | Nhầm tổng nghĩa vụ với dòng tiền đã thu; hoàn vượt 400.000 đồng trong ca D | Điều chỉnh nghĩa vụ của từng bên về 0, nhưng chỉ hoàn khoản thực thu 200.000 đồng cho người bệnh; hai bên chưa trả không có dòng tiền hoàn |
| Ghi đè kết quả cũ hoặc tạo lượt dùng thiết bị mới để phát hành bản điều chỉnh | Không quản lý phiên bản và mối liên kết lượt thực hiện; mất căn cứ kiểm toán, có thể phát sinh phí lặp | Tạo phiên bản kết quả mới liên kết bản bị thay thế, giữ lý do/người duyệt; không thêm lượt hay phí khi không thực hiện lại |
| Cho người vận chuyển đọc toàn bộ hồ sơ, hoặc chỉ ẩn nút sửa trên màn hình | Dùng vai trò rộng và kiểm soát chỉ ở giao diện; dữ liệu nhạy cảm vẫn bị truy cập hoặc thay đổi trái quyền | Cấp dữ liệu tối thiểu theo việc được giao; kiểm tra quyền khi đọc/ghi; kiểm thử thao tác bị từ chối, ví dụ điều phối không thể phát hành kết quả |

## Bài thực hành

### Dữ kiện và quy ước

Cơ sở giả lập C-01 có hai phòng R-A, R-B. Cả hai được phê duyệt cho dịch vụ DV-01 và thiết bị di động E-01; không có thiết bị thay thế. E-01 chỉ phục vụ một lượt tại một thời điểm. Tất cả thời gian cùng một ngày giả lập D, cùng múi giờ của cơ sở.

Quy tắc dùng riêng cho bài tập:

- Dịch vụ DV-01 dự kiến kéo dài 35 phút.
- Mỗi phân bổ có 10 phút trước dịch vụ và 15 phút sau dịch vụ. Những khoảng này đã bao gồm các bước cần thiết cho tuyến di chuyển trong ví dụ và do cơ sở giả lập phê duyệt.
- Dùng khoảng nửa mở. Việc bắt đầu kế tiếp vẫn phải có xác nhận sẵn sàng và vị trí phù hợp.
- Phân bổ giữ tạm và đã xác nhận đều chiếm công suất. Giữ tạm hết hạn sau 5 phút nếu chưa được xác nhận.
- Phòng chỉ xét khoảng thực hiện dịch vụ trong bài tập này; không có nguồn lực nào khác gây xung đột.
- Hủy trước khi thực hiện thì phí dịch vụ bằng 0, không có phí hủy; đây chỉ là quy tắc giả lập của tình huống.

Dữ liệu nền:

| Mã | Dữ kiện |
|---|---|
| HS-01 | Hồ sơ của người bệnh giả lập “An”, mã chính được giữ lại khi gộp |
| HS-09 | Hồ sơ được xác minh là bản trùng của cùng người; việc xác minh đã hoàn tất đúng quyền |
| LK-01 / CD-01 / TH-01 | Lượt khám, chỉ định và lượt thực hiện DV-01 của HS-01 |
| PH-01 | E-01 tại R-A, dịch vụ 08:10–08:45; khoảng chiếm dụng 08:00–09:00; đã xác nhận |
| PH-02 | E-01 tại R-B, dịch vụ 09:10–09:45; khoảng chiếm dụng 09:00–10:00; đã xác nhận |
| LH-09 / CD-09 | Lịch hẹn và chỉ định riêng đang tham chiếu HS-09; chưa có phân bổ; chưa kết luận có trùng nhu cầu với CD-01 hay không |

Các ca dưới đây độc lập, đều bắt đầu lại từ dữ liệu nền trừ khi được nêu khác. Không cộng dồn tiền, lịch hoặc sự cố giữa các ca.

### Đề bài

Năm ca tăng dần từ tính lịch, xử lý cạnh tranh và định danh đến đối soát tiền và thiết kế truy vết. Mỗi ca độc lập, dùng lại dữ liệu nền; ghi rõ đầu ra theo mã bản ghi để có thể nghiệm thu.

**Ca A: đặt trùng và chuyển tiếp sát giờ**

Một nhân viên đề nghị PH-03 cho E-01 tại R-B, dịch vụ 08:40–09:15. Nhân viên khác hỏi PH-02 có được thực hiện theo lịch nếu PH-01 kết thúc dịch vụ lúc 08:45 nhưng E-01 chưa được xác nhận sẵn sàng cho tới 09:05. Hãy xác định khoảng chiếm dụng PH-03, kết quả kiểm tra và việc phải xử lý với PH-02.

**Ca B: xác nhận đồng thời và gửi lại yêu cầu**

Tại 10:50, hai người cùng tạo giữ tạm cho E-01 trong khoảng 11:00–12:00, lần lượt với mã yêu cầu Y-11 và Y-12. Cả hai đều thấy trống khi mở màn hình. Y-11 được hệ thống chấp nhận trước. Sau đó kết nối của người gửi Y-11 bị ngắt và họ gửi lại đúng mã yêu cầu. Đề xuất kết quả phải hiển thị và trạng thái nếu giữ tạm vẫn chưa được xác nhận lúc 10:55.

**Ca C: gộp hồ sơ trùng**

HS-09 được gộp vào HS-01. Hãy nêu số phân bổ của E-01 trước và sau việc gộp; cách xử lý LH-09, CD-09; và điều không được tự động làm đối với PH-01, PH-02 hoặc các khoản thu.

**Ca D: hủy dịch vụ đã thu tiền**

Trong ca này PH-02 gắn với một dịch vụ có dòng phí VP-02, giá 600.000 đồng. Phần chịu đã xác nhận: bảo hiểm 350.000 đồng, tài trợ 50.000 đồng, người bệnh 200.000 đồng. Người bệnh đã trả đủ 200.000 đồng. Hai bên còn lại chưa trả và chưa gửi hồ sơ yêu cầu thanh toán. Trước khi dịch vụ bắt đầu, người có quyền duyệt hủy; không phát sinh phí hủy. Hãy nêu trạng thái phân bổ và số tiền phải điều chỉnh hoặc hoàn cho từng bên.

**Ca E: điều chỉnh kết quả có lưu vết**

Trong ca này PH-01 đã hoàn tất, E-01 đã được xác nhận sẵn sàng đúng quy trình. TH-01 có kết quả KQ-01 phiên bản 1 đã phát hành. Người có quyền phát hiện lỗi thông tin hành chính trong kết quả và phê duyệt điều chỉnh. Không thực hiện lại dịch vụ. Hãy lập bảng đầu ra cho KQ-01, TH-01, PH-01 và khoản thu, chỉ rõ trường nào đổi hoặc không đổi, ai được thao tác và dấu vết cần giữ. Viết thêm một tiêu chí Given–When–Then cho trường hợp người điều phối thiết bị thử phát hành bản sửa.

### Đáp án gợi ý

<details>
<summary>Mở đáp án năm bài thực hành, ca A–E</summary>

**Ca A**

- PH-03 chiếm dụng E-01 từ 08:30 đến 09:30. Nó chồng với PH-01 trong khoảng 08:30–09:00 và PH-02 trong khoảng 09:00–09:30. Phòng có trống cũng không được xác nhận PH-03.
- Theo kế hoạch, PH-01 và PH-02 chạm biên 09:00 nên không chồng khoảng. Nhưng khi sẵn sàng thực tế là 09:05, PH-02 không thể coi là đã nhận tài nguyên từ 09:00. Cần báo chậm, đánh giá khả năng chuẩn bị và điều chỉnh lịch PH-02 theo quy trình điều phối.
- Nếu vẫn cần đủ 10 phút trước dịch vụ từ lúc sẵn sàng, mốc dịch vụ sớm nhất về mặt tài nguyên là 09:15; đây chưa phải lịch mới đã được xác nhận. Cần kiểm tra lại phòng, các lịch sau và điều kiện vị trí trước khi cam kết.
- Không sửa PH-01 thành sẵn sàng 09:00 để che xung đột, không tự đánh dấu PH-02 đã bắt đầu lúc 09:10.

**Ca B**

- Y-11 có một phân bổ giữ tạm chiếm 11:00–12:00; Y-12 bị từ chối xung đột và được đề nghị chọn lại.
- Gửi lại Y-11 trả về cùng mã và trạng thái phân bổ đã tạo, không thêm bản ghi giữ chỗ hay dòng phí.
- Theo quy ước bài tập, lúc 10:55 giữ tạm hết hạn nếu chưa xác nhận. Công suất được giải phóng, bản ghi chuyển hết hạn và vẫn có lịch sử. Nếu người dùng xác nhận sau mốc này, hệ thống phải kiểm tra lại và tạo/xác nhận theo quy tắc mới, không khôi phục mù quáng cam kết đã hết hiệu lực.
- Ranh giới đúng thời điểm hết hạn phải có một kết quả nhất quán từ hệ thống, không phụ thuộc hai màn hình đang hiển thị khác nhau.

**Ca C**

- Trước và sau gộp vẫn có hai phân bổ nền PH-01, PH-02. Không phát sinh hoặc xóa phân bổ chỉ vì thay định danh hồ sơ chính.
- LH-09 và CD-09 được giữ mã, cập nhật liên hệ hoặc tra cứu qua ánh xạ về HS-01, giữ nguồn gốc HS-09 theo cơ chế của hệ thống.
- Cần người có quyền kiểm tra LH-09/CD-09 có thật sự là nhu cầu trùng không. Chưa có kết luận thì không hủy hay hợp nhất chỉ định. Cũng không nhân bản PH-01 để “chuyển hồ sơ”.
- Không gộp tiền thu thành một khoản mới làm mất chứng từ, không coi hai lần thực hiện khác nhau là một chỉ vì cùng người bệnh.

**Ca D**

- PH-02 chuyển hủy trước thực hiện, giải phóng công suất theo điều kiện bàn giao, giữ người duyệt, lý do và dấu thời gian. Chỉ định/dịch vụ có trạng thái hủy tương ứng; không sinh lượt thực hiện đã hoàn tất.
- VP-02 giữ dòng gốc 600.000 đồng và có điều chỉnh giảm tổng nghĩa vụ 600.000 đồng: bảo hiểm giảm 350.000 đồng, tài trợ giảm 50.000 đồng, người bệnh giảm 200.000 đồng. Nghĩa vụ ròng của cả ba bên bằng 0.
- Hoàn cho người bệnh 200.000 đồng vì đó là khoản đã thực thu. Bảo hiểm và bên tài trợ chưa trả nên không có dòng tiền hoàn cho họ; phần công nợ của họ được điều chỉnh về 0.
- Trước khi giao dịch hoàn được xác nhận, trạng thái là còn phải hoàn 200.000 đồng, không phải đã hoàn. Sau xác nhận, số còn phải hoàn bằng 0 và có tham chiếu chứng từ hoàn. Không lấy tổng phí 600.000 đồng làm số tiền hoàn cho người bệnh.

**Ca E**

- Tạo KQ-01 phiên bản 2, liên kết phiên bản 1 bị thay thế; lưu lý do sửa, nội dung trước–sau theo quyền, người phê duyệt và các mốc điều chỉnh/phát hành. Bản hiện hành hiển thị phiên bản 2; bản 1 không bị xóa khỏi dấu vết.
- TH-01, thiết bị thực dùng E-01 và lịch sử PH-01 vẫn là một lần thực hiện đã hoàn tất. Không mở lại công suất quá khứ, không tạo phân bổ mới.
- Không phát sinh khoản thu mới vì chỉ sửa thông tin hành chính, không thực hiện lại dịch vụ theo dữ kiện của ca. Các thay đổi tài chính khác, nếu có ở thực tế, cần căn cứ riêng chứ không suy từ số phiên bản kết quả.
- Người điều phối không có quyền phát hành kết quả nên thao tác bị từ chối và được ghi nhận theo cơ chế kiểm soát. Có thể chuyển yêu cầu cho vai trò phù hợp, không cấp quyền ngầm để hoàn tất công việc.

| Bản ghi | Đổi hoặc giữ | Vai trò và dấu vết |
|---|---|---|
| KQ-01 | Bản 2 là hiện hành; bản 1 bị thay thế nhưng không bị xóa | Người được phân công phát hành/điều chỉnh; lưu người duyệt, lý do, mốc thời gian và tham chiếu bản 1 |
| TH-01 | Giữ một lần thực hiện và E-01 thực dùng | Vai trò được phép tra cứu; không tạo lần thực hiện mới vì đây chỉ là sửa hành chính |
| PH-01 | Giữ hoàn tất và giờ sẵn sàng đã xác nhận | Điều phối tra cứu theo quyền; không mở lại hay nhân bản phân bổ quá khứ |
| Khoản thu liên quan | Không tạo phí hoặc hoàn tiền mới từ sự kiện sửa này | Thu ngân chỉ điều chỉnh khi có căn cứ riêng được duyệt; liên kết tới dịch vụ gốc còn nguyên |

Tiêu chí: **Given** tài khoản chỉ có quyền điều phối và KQ-01 phiên bản 1 đã phát hành; **When** tài khoản yêu cầu phát hành bản 2; **Then** hệ thống từ chối, bản hiện hành không đổi, ghi sự kiện kiểm soát theo chính sách và hướng dẫn chuyển tới người có quyền. Kiểm soát phải áp dụng khi xử lý yêu cầu, không chỉ ẩn nút trên màn hình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao danh mục có ba thiết bị không chứng minh có ba đơn vị công suất đặt được?
2. Hai khoảng nửa mở chạm biên có đủ để khẳng định lượt kế tiếp được bắt đầu đúng giờ không? Vì sao?
3. “Đã xác nhận phân bổ”, “đã kết thúc dịch vụ” và “đã xác nhận sẵn sàng” khác nhau ở cam kết nào?
4. Vì sao việc gửi lại một mã yêu cầu cũ khác với tạo một chỉ định mới cùng dịch vụ cho cùng người bệnh?
5. Khi thay thiết bị thất bại do thiết bị mới có lịch kín, vì sao không nên giải phóng phương án cũ mà vẫn báo đổi thành công?
6. Một bên bảo hiểm mới dự kiến chịu phí có được coi là đã cam kết trả, và có được chuyển tự động phần đó sang người bệnh khi lịch thiết bị đổi không?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. Danh mục phản ánh tài sản tồn tại, không phản ánh khả dụng theo thời điểm. Công suất đặt được còn bị giảm bởi khóa sử dụng, các phân bổ đã giữ/xác nhận, bàn giao và điều kiện phù hợp của phòng, dịch vụ.
2. Không. Chạm biên chỉ loại trừ giao nhau trên lịch kế hoạch; thiết bị còn phải đúng vị trí, có xác nhận sẵn sàng thực tế và đủ khoảng chuẩn bị. Chậm bàn giao có thể làm phương án kế tiếp không còn thực hiện đúng giờ.
3. Đã xác nhận là cam kết tương lai; kết thúc dịch vụ là một mốc thực tế nhưng có thể vẫn chờ bàn giao; xác nhận sẵn sàng là căn cứ giải phóng sau các điều kiện được cơ sở duyệt. Dồn ba ý thành “xong” sẽ che công suất còn bị chiếm dụng.
4. Gửi lại cùng mã và cùng nội dung là lặp giao tiếp, phải trả cùng cam kết để tránh nhân bản. Một chỉ định mới có thể là nhu cầu hợp lệ khác, nên cần mã nguồn và kiểm tra riêng, không loại bỏ chỉ vì cùng người bệnh và dịch vụ.
5. Người dùng sẽ mất cả cam kết cũ và phương án mới trong khi tin rằng đã đổi xong. Chỉ chốt đổi khi phương án mới đạt kiểm tra và thay thế nhất quán, hoặc thể hiện rõ toàn bộ yêu cầu đang chờ điều phối; giữ lịch sử ở cả hai trường hợp.
6. Không cho cả hai. Phần dự kiến cần trạng thái chờ xác nhận và người tiếp tục xử lý; thay lịch tài nguyên không quyết định quyền lợi hay bên chịu tiền. Chỉ thay nghĩa vụ theo quy tắc, căn cứ và thẩm quyền đã được duyệt.

</details>

## 7. Đặc tả nghiệm thu và theo dõi vận hành

### 7.1. Những tình huống phải kiểm chứng trước khi đưa vào sử dụng

| Nhóm kiểm chứng | Điều kiện kiểm tra | Kết quả nghiệp vụ cần quan sát |
|---|---|---|
| Xung đột thiết bị | Phòng trống nhưng thiết bị đã được phân bổ | Không xác nhận lịch tổng thể; chỉ rõ tài nguyên xung đột |
| Chuyển tiếp | Hai khoảng chạm biên nhưng bàn giao thực tế trễ | Không coi thiết bị sẵn sàng theo kế hoạch; tạo việc điều phối |
| Bộ thiết bị | Một thành phần đã được giữ riêng | Không cho cam kết bộ như thể còn đầy đủ |
| Đồng thời | Hai người xác nhận cùng công suất | Chỉ một yêu cầu thành công; yêu cầu còn lại nhận kết quả rõ ràng |
| Mất mạng | Gửi lại cùng mã yêu cầu | Trả cùng phân bổ; không nhân bản phí |
| Khóa sử dụng | Khóa bảo trì trùng phân bổ tương lai | Hiển thị danh sách bị ảnh hưởng, có người xử lý; không xóa lịch cũ |
| Đổi thiết bị | Thiết bị mới phù hợp nhưng lịch đã kín | Không báo đổi thành công; bảo toàn hoặc thể hiện rõ trạng thái phương án cũ |
| Gộp hồ sơ | Hai hồ sơ về một định danh chính | Tham chiếu và lịch sử vẫn truy xuất được; không tự gộp dịch vụ |
| Hủy đã thu | Đã nhận tiền người bệnh, chưa nhận tiền bảo hiểm | Tách giảm nghĩa vụ với hoàn dòng tiền thực thu |
| Sửa kết quả | Kết quả đã phát hành, có bản điều chỉnh | Có phiên bản hiện hành, bản thay thế và quyền truy vết; không sinh lượt mới |
| Trái quyền | Người vận chuyển mở kết quả hoặc thu ngân sửa giờ thực dùng | Từ chối và ghi nhận theo kiểm soát, không chỉ ẩn nút trên giao diện |

Các kết quả nghiệm thu phải đi kèm dữ liệu và mã bản ghi để kiểm tra. Một ảnh lịch không có ô trùng chưa chứng minh đã chống được thao tác đồng thời hoặc chống lặp khi gửi lại.

### 7.2. Chỉ số giúp nhận ra vấn đề thực sự

- **Số yêu cầu bị từ chối vì xung đột thiết bị:** phân biệt với xung đột phòng và thiếu điều kiện tương thích. Chỉ tính trên yêu cầu hợp lệ, tránh đếm thao tác bấm lại nhiều lần thành nhiều nhu cầu.
- **Tỷ lệ sẵn sàng đúng giờ:** số bàn giao được xác nhận sẵn sàng không muộn hơn mốc cam kết chia cho tổng bàn giao có mốc cam kết đến hạn trong kỳ. Nêu rõ có bao gồm lịch bị hủy hay không.
- **Độ lệch thời gian:** so sánh mốc bắt đầu/kết thúc/sẵn sàng dự kiến với thực tế, không chỉ so giờ thực hiện dịch vụ.
- **Thời gian chờ do thiết bị:** cần mã nguyên nhân được ghi nhận, không suy mọi chậm trễ là do thiết bị.
- **Tỷ lệ sử dụng:** xác định rõ tử số là thời gian thực hiện dịch vụ hay thời gian chiếm dụng, mẫu số là thời gian được phép hoạt động hay toàn bộ giờ trong ngày. Không trộn các định nghĩa để so sánh giữa phòng.
- **Các hồ sơ hủy còn phải hoàn/đối chiếu:** theo dõi riêng với lịch thiết bị đã giải phóng; nêu số tiền và bên chịu trách nhiệm, không chỉ số lượng hồ sơ.

Không dùng tỷ lệ sử dụng cao làm mục tiêu duy nhất. Lịch kín nhưng thường xuyên thiếu thời gian bàn giao có thể tạo nhiều chậm trễ và sai lệch dữ liệu. Cần nhìn đồng thời khả dụng, độ đúng giờ, việc tuân thủ xác nhận và các tồn đọng tài chính.

### 7.3. Các quyết định còn phải chốt với cơ sở

Trước khi kết thúc đặc tả, người phân tích cần có câu trả lời có chủ sở hữu cho các câu hỏi sau:

1. Khi nào được giữ thiết bị: từ lịch hẹn, sau tiếp nhận, sau chỉ định hay sau một điều kiện khác? Trạng thái nào thật sự chiếm công suất?
2. Ai phê duyệt quan hệ thiết bị–dịch vụ–phòng và thời gian chuyển tiếp? Quy tắc thay đổi có ảnh hưởng tới lịch đã xác nhận thế nào?
3. Ai được xác nhận sẵn sàng, ai được thay phương án và ai có quyền xử lý ngoại lệ? Ngoại lệ được lưu vết ra sao?
4. Thiết bị thiếu hoặc trả trễ thì ai nhận việc điều phối, ai liên hệ người bệnh và trạng thái “đã thông báo” được ghi nhận thế nào?
5. Khi hủy, nguồn lực, chỉ định, kết quả và viện phí kết thúc theo những trạng thái nào? Bên nào chịu từng phần phí; khoản nào chỉ dự kiến, khoản nào đã xác nhận và khoản nào đã thực thu?
6. Người điều phối, người vận chuyển, phòng thực hiện và thu ngân cần xem đúng những dữ liệu nào? Việc gộp hồ sơ và điều chỉnh kết quả do ai chịu trách nhiệm?

Một thiết kế đạt yêu cầu giữ được sự nhất quán giữa cam kết nguồn lực, vị trí thực tế, lượt thực hiện và tài chính mà không gộp chúng thành một trạng thái chung. Khi có sự cố, hệ thống phải giúp tìm đúng các lượt bị ảnh hưởng, biết ai cần hành động và giữ được bằng chứng điều gì đã xảy ra.

## Checklist nghiệm thu

- [ ] Phân biệt được mã tài sản, bộ/nhóm thiết bị, phòng và từng hồ sơ, lịch hẹn, lượt khám, chỉ định, lượt thực hiện, kết quả, dòng phí trong dữ liệu thử.
- [ ] Quy tắc thiết bị–dịch vụ–phòng và khoảng đệm có chủ sở hữu, hiệu lực; thử yêu cầu không tương thích phải bị từ chối dù lịch trống.
- [ ] Kiểm tra khoảng chiếm dụng của thiết bị ngoài giờ dịch vụ; có ca chồng khoảng và ca chạm biên nhưng bàn giao thực tế chậm.
- [ ] Hai yêu cầu đồng thời cho một công suất chỉ có một cam kết thành công; gửi lại cùng mã yêu cầu không tạo thêm phân bổ hay dòng phí.
- [ ] Giữ tạm có hạn và căn cứ đồng hồ nhất quán; hết hạn giải phóng công suất nhưng còn bản ghi và phải kiểm tra lại khi xác nhận muộn.
- [ ] Thử khóa sử dụng và đổi thiết bị bị xung đột; hệ thống giữ lịch sử, chỉ rõ lượt bị ảnh hưởng và người điều phối, không báo đổi thành công giả.
- [ ] Mốc kết thúc dịch vụ và sẵn sàng thực tế lưu riêng; sửa dữ liệu quá khứ có người có quyền, lý do và giá trị trước–sau.
- [ ] Gộp HS-09 vào HS-01 vẫn truy xuất được LH-09/CD-09 và chứng từ; số phân bổ không đổi nếu chưa có quyết định xử lý nhu cầu trùng.
- [ ] Hủy ca D giảm nghĩa vụ đủ 600.000 đồng theo ba bên, chỉ hoàn 200.000 đồng đã thu cho người bệnh; chưa xác nhận giao dịch thì vẫn còn phải hoàn.
- [ ] Điều chỉnh ca E có bản kết quả hiện hành và bản bị thay thế; không tạo lượt dùng thiết bị, phí hay quyền truy cập ngầm; thao tác trái quyền bị từ chối có dấu vết.
- [ ] Mỗi chỉ số vận hành nêu rõ tử số, mẫu số, phạm vi thời gian và cách xử lý lịch hủy; có thể truy ngược về các mã phân bổ thay vì chỉ xem ảnh lịch tổng hợp.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình và phạm vi quản lý. Vòng đời phân bổ, khoảng đệm, hạn giữ tạm và số tiền trong bài là thiết kế/dữ liệu giả lập cần cơ sở phê duyệt, không phải quy tắc bắt buộc suy ra từ chuẩn. Các trang FHIR dưới đây cố định ở R4 (v4.0.1) để tham chiếu nhất quán, không khẳng định đây là phiên bản mới nhất.

1. [HL7 FHIR R4 — Device](https://hl7.org/fhir/R4/device.html). Tra cứu cách phân biệt tài sản thiết bị cụ thể với định nghĩa loại thiết bị và thông tin vị trí; không dùng trạng thái danh mục thay cho lịch cam kết.
2. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html). Tra cứu lịch khả dụng và việc cần kiểm tra nhiều nguồn lực khi đặt lịch; phần khả dụng có thể tách khỏi chi tiết cuộc hẹn để hạn chế lộ dữ liệu.
3. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html). Tra cứu lịch hẹn có người, phòng hoặc thiết bị tham gia và lưu ý ô thời gian trống chưa bảo đảm yêu cầu đặt lịch sẽ được chấp nhận.
4. [WHO — Medical equipment maintenance programme overview, 2011](https://www.who.int/publications-detail-redirect/9789241501538). Tra cứu bối cảnh chương trình quản lý bảo trì và kiểm tra thiết bị để nhận diện các khoảng không khả dụng trong điều phối; bài này không hướng dẫn thao tác bảo trì hoặc quy trình kỹ thuật.
