# Bàn giao xe, đổi tài xế và thay phương tiện giữa hành trình

> **Trọng tâm bài học:** Phân tách bàn giao xe, đổi tài xế và chuyển hàng để xác định đúng tập hàng, người quản lý và chặng vận tải sau mỗi lần thay đổi. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm trong phạm vi được xác nhận bằng chứng hợp lệ; không ghi đè lịch sử, không coi quét mã là đã giao cho khách hoặc đã thu COD.

## Mục tiêu học tập

- Phân biệt đổi tài xế, bàn giao xe và chuyển hàng sang phương tiện khác.
- Mô hình hóa quan hệ giữa chuyến, chặng, phương tiện, tài xế, bảng kê và từng kiện hàng.
- Xác định điều kiện bàn giao, thời điểm chuyển trách nhiệm và bằng chứng cần lưu.
- Xử lý bàn giao một phần, thiếu hàng, quét trùng, cập nhật sai thứ tự và mất kết nối mà không làm sai lịch sử hành trình.
- Viết tiêu chí nghiệm thu cho các thay đổi giữa hành trình, kể cả khi có thông tin COD hoặc tiền thực thu đi kèm.

## Bối cảnh và phạm vi

Trong vận tải trung chuyển, một lô hàng có thể tiếp tục hành trình dù tài xế hoặc phương tiện ban đầu không còn tiếp tục thực hiện chặng vận chuyển. Điểm khó không chỉ là điều một người hay một xe mới tới: hệ thống và hồ sơ vận hành phải trả lời được **ai đang quản lý xe, ai đang giữ hàng, hàng nào đã chuyển và trách nhiệm thay đổi từ thời điểm nào**.

Bài học tập trung vào hàng hóa thông thường trong mạng lưới kho, điểm trung chuyển và tuyến vận tải. Các quy tắc được trình bày là mô hình nghiệp vụ để xây dựng yêu cầu và thỏa thuận vận hành; những ngưỡng thời gian, yêu cầu kiểm đếm và quyền phê duyệt cụ thể phải được doanh nghiệp xác nhận. Đây không phải hướng dẫn về điều kiện cấp phép hay thời gian lái xe theo pháp luật.

## 1. Ba nghiệp vụ thường bị gộp nhầm

### Đổi tài xế nhưng giữ nguyên phương tiện

Xe vẫn mang cùng số nhận dạng phương tiện, hàng không rời thùng xe, tuyến có thể không thay đổi. Người nhận cần được bàn giao quyền vận hành xe và phạm vi trách nhiệm với hàng đang chuyên chở theo quy định của doanh nghiệp.

Ví dụ: tài xế A kết thúc phần việc tại điểm trung chuyển, tài xế B nhận xe để tiếp tục chặng còn lại. Nếu doanh nghiệp cho phép bàn giao theo niêm phong nguyên vẹn, không cần giả lập thao tác dỡ rồi xếp lại từng kiện. Biên bản phải ghi rõ hàng được tiếp nhận **theo bảng kê và tình trạng niêm phong**, không tuyên bố đã kiểm đếm từng kiện nếu thực tế chưa làm.

### Bàn giao xe nhưng chưa chuyển trách nhiệm hàng

Người được giao chìa khóa để kiểm tra, đưa xe vào vị trí hoặc sửa chữa không mặc nhiên trở thành người nhận hàng. Bàn giao tài sản và bàn giao hàng hóa có thể là hai hồ sơ liên kết nhưng khác người nhận, nội dung và thời điểm hiệu lực.

Một xe đã dỡ hết hàng có thể được bàn giao cho đơn vị bảo dưỡng. Ngược lại, một xe đang chờ xử lý có thể vẫn thuộc trách nhiệm quản lý hàng của đội vận tải ban đầu. Vì vậy, không dùng riêng thao tác “đã nhận xe” để thay người đang chịu trách nhiệm với toàn bộ hàng trong thùng.

### Thay phương tiện và chuyển hàng

Hàng chuyển từ xe A sang xe B, trực tiếp hoặc qua khu vực lưu tạm được kiểm soát. Đây là thay đổi vị trí và chuỗi bàn giao vật lý. Cần đối chiếu hàng dỡ khỏi A, hàng thực nhận tại điểm chuyển nếu có và hàng xếp lên B.

Xe B có thể do tài xế cũ hoặc tài xế mới điều khiển. Hai thay đổi phải được ghi riêng, dù cùng nằm trong một hồ sơ điều hành.

| Tình huống | Xe có đổi không? | Hàng có di chuyển khỏi xe không? | Bằng chứng trọng tâm |
|---|---|---|---|
| Đổi tài xế tại điểm bàn giao | Không | Không | Người giao, người nhận, thời điểm nhận trách nhiệm, bảng kê, tình trạng niêm phong và xe |
| Bàn giao xe rỗng | Có thể đổi người quản lý | Không còn hàng trên xe | Xác nhận xe rỗng và tình trạng tài sản; không tạo sự kiện chuyển hàng |
| Thay xe do xe cũ không tiếp tục được | Có | Có | Bảng kê chuyển, quét hàng, tình trạng bao/kiện, niêm phong, xác nhận các bên |
| Tách hàng sang hai xe | Có thêm xe | Có, theo từng tập hàng | Từng danh sách nhận, chặng tiếp theo và phần hàng còn lại |
| Đưa xe vào sửa chữa khi vẫn còn hàng | Chưa chắc | Chưa chắc | Người quản lý hàng, kiểm soát tiếp cận, tình trạng giữ hàng; không suy diễn từ người nhận chìa khóa |

Thay xe không nhất thiết đổi tuyến; đổi tuyến không nhất thiết thay xe. Mỗi thay đổi cần có lý do và phạm vi riêng để tránh sửa một trường dữ liệu rồi vô tình xóa mất bối cảnh vận hành.

## 2. Các đối tượng phải theo dõi độc lập

### Đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** thể hiện nhu cầu giao nhận của khách hàng. Một đơn có thể được chia thành nhiều kiện, có thể có những phần đi các hành trình khác nhau.
- **Kiện hàng** là đơn vị vật lý có mã nhận dạng để kiểm soát vị trí và bàn giao. Đây thường là đơn vị cần xác định khi có thiếu, thừa hoặc chuyển một phần.
- **Vận đơn** là đối tượng quản lý dịch vụ vận chuyển và thông tin liên quan. Quan hệ giữa vận đơn và kiện phải theo mô hình thực tế của doanh nghiệp, không mặc định mọi vận đơn đều có đúng một kiện.
- **Lần giao** là một lần thực hiện giao hàng cho người nhận ở nghiệp vụ giao cuối. Đổi tài xế hoặc xe trung chuyển không tự tạo thêm lần giao, không đánh dấu giao thành công và không tạo bằng chứng giao hàng cho người nhận cuối.

Nếu một đơn có ba kiện và chỉ hai kiện đã chuyển lên xe mới, không được cập nhật cả đơn thành “đã chuyển xe” mà bỏ qua kiện còn lại. Trạng thái tổng hợp phải thể hiện đang chuyển một phần hoặc có ngoại lệ, đồng thời truy được trạng thái từng kiện.

### Đối tượng vận tải và bàn giao

| Đối tượng | Thông tin cần giữ | Ý nghĩa vận hành |
|---|---|---|
| Chuyến vận tải | Mã chuyến, điểm đi/đến, kế hoạch, các chặng thực tế | Giữ liên tục hành trình dù có thay đổi giữa đường |
| Chặng thực hiện | Điểm bắt đầu/kết thúc, xe, thời gian, tập hàng | Cho biết hàng đi bằng phương tiện nào trên từng phần hành trình |
| Phân công tài xế | Người, vai trò, thời gian hiệu lực, chặng liên quan | Phân biệt người lái chính, người đi cùng và người nhận trách nhiệm hàng |
| Phương tiện | Mã xe, khả năng khai thác, trạng thái sẵn sàng | Kiểm tra xe thay thế có phù hợp hàng và tuyến hay không |
| Bao/túi/lồng chứa | Mã đơn vị chứa, danh sách kiện, phiên bản đóng gói, niêm phong | Cho phép nhận theo đơn vị chứa khi có đủ căn cứ |
| Bảng kê | Mã, phiên bản, tập hàng, nơi đi/đến, nguồn lập | Chốt phạm vi dự kiến và thực nhận của một lần chuyển |
| Hồ sơ bàn giao | Loại bàn giao, các bên, địa điểm, thời điểm, hàng nhận, chênh lệch | Chứng minh việc chuyển quản lý xe hoặc hàng |
| Nhật ký sự kiện | Đối tượng, hành động, người ghi nhận, thời điểm, nguồn, kết quả | Dựng lại diễn biến thay vì chỉ xem trạng thái cuối |
| Hồ sơ ngoại lệ | Hàng liên quan, loại sai lệch, bằng chứng, người xử lý | Theo dõi phần chưa được giải quyết mà không làm mất nó khỏi hệ thống |

Không sửa trực tiếp xe của cả chuyến từ A thành B rồi coi như hàng chưa từng đi trên A. Có thể giữ nguyên mã chuyến kinh doanh, nhưng cần lưu các chặng thực hiện hoặc lịch sử phân công có thời điểm hiệu lực. Khi tách hàng sang hai xe, cần biểu diễn hai nhánh thực hiện và tập hàng của từng nhánh, không đặt một trường “xe hiện tại” duy nhất cho toàn bộ chuyến.

## 3. Một lần bàn giao cần xác định những gì?

### Phạm vi bàn giao

Hồ sơ phải trả lời rõ đang bàn giao:

1. Xe và vật dụng vận hành đi kèm.
2. Quyền điều khiển hoặc quản lý phương tiện.
3. Trách nhiệm với hàng theo một bảng kê cụ thể.
4. Hàng thực chuyển sang phương tiện hoặc vị trí mới.
5. Chứng từ, dụng cụ, tài sản hoặc tiền thực thu, nếu thuộc phạm vi được phép bàn giao.

Các phạm vi này không nhất thiết cùng người nhận. Ví dụ, nhân viên tại điểm trung chuyển nhận hàng vào khu lưu tạm, trong khi kỹ thuật viên nhận xe để xử lý. Tài xế xe thay thế chỉ nhận hàng sau đó, theo biên bản tiếp theo.

### Trạng thái xe và niêm phong

Với bàn giao xe, có thể cần ghi nhận tình trạng bên ngoài, hư hỏng có sẵn, chỉ số đồng hồ, mức nhiên liệu hoặc năng lượng, chìa khóa và giấy tờ vận hành theo danh mục nội bộ. Những dữ liệu này phục vụ trách nhiệm tài sản và kế hoạch khai thác, không thay cho đối chiếu hàng.

Với hàng, cần phân biệt niêm phong cửa thùng xe và niêm phong từng bao/túi. Ghi mã niêm phong, tình trạng quan sát, thời điểm, người chứng kiến và ảnh gắn với hồ sơ. Nếu phải mở để chuyển hàng, giữ lại sự kiện mở niêm phong cũ và đóng niêm phong mới; không thay mã cũ rồi làm mất lịch sử.

Niêm phong nguyên vẹn là bằng chứng về tình trạng bảo vệ tại thời điểm quan sát, không phải bằng chứng tuyệt đối rằng mọi kiện bên trong đều đúng. Việc chấp nhận theo bao niêm phong phải dựa trên danh sách thành phần đã được chốt, không có sự kiện mở hoặc thay đổi thành phần chưa đối soát.

### Thời điểm chuyển trách nhiệm

Cần tách ít nhất ba thời điểm:

- **Thời điểm thực hiện:** thao tác giao nhận xảy ra tại hiện trường.
- **Thời điểm xác nhận:** bên nhận chấp nhận phạm vi hàng hoặc tài sản đã nêu.
- **Thời điểm hệ thống tiếp nhận:** dữ liệu tới hệ thống, có thể muộn vì mất kết nối.

Doanh nghiệp phải quy định mốc hiệu lực trách nhiệm cho từng loại bàn giao. Ví dụ trong mô hình của bài: trách nhiệm chuyển cho bên nhận đối với đúng danh sách đã nhận khi có xác nhận hợp lệ của các bên; dữ liệu đồng bộ muộn không tự làm thời điểm thực tế thành thời điểm tải lên.

Trường hợp còn tranh chấp hoặc thiếu xác nhận không được làm hệ thống tự gán người nhận cho toàn bộ hàng. Nếu hiện trường đã di chuyển hàng theo phương án khẩn được phê duyệt, phải lưu người đang trực tiếp quản lý hàng, tình trạng xác nhận còn thiếu và người chịu trách nhiệm hoàn tất hồ sơ. Không để “chưa đủ chữ ký” biến thành “không biết hàng đang ở đâu”.

## 4. Luồng vận hành khi đổi tài xế, giữ nguyên xe

### Bước 1: Chốt tình trạng trước bàn giao

Điều hành xác định chuyến, chặng, xe và người sẽ tiếp nhận. Hệ thống lấy một phiên bản bảng kê tại thời điểm bàn giao, kèm các ngoại lệ đang mở. Nếu có thay đổi danh sách sau khi chốt, phải đối chiếu lại trước khi xác nhận, không dùng danh sách đang tự biến đổi làm căn cứ ký nhận.

Phân công mới cần có phạm vi rõ: nhận lái xe, nhận quản lý hàng hay cả hai. Nếu có nhiều tài xế cùng đi, việc đổi người lái chính không đồng nghĩa mọi người đều trở thành bên nhận hàng mới.

### Bước 2: Kiểm tra xe và hàng theo mức bằng chứng được chấp nhận

Hai bên đối chiếu thông tin xe, tình trạng vận hành, niêm phong và hồ sơ hàng. Nếu không mở thùng, biên bản ghi đúng cơ sở nhận theo niêm phong và bảng kê. Nếu niêm phong bất thường, chuyển sang xử lý ngoại lệ và kiểm đếm phù hợp thay vì chọn “nguyên vẹn” cho đủ thủ tục.

### Bước 3: Xác nhận bàn giao và phân công có hiệu lực

Hệ thống lưu người giao, người nhận, phạm vi, thời điểm, bằng chứng và các điều kiện bảo lưu. Phân công của người cũ kết thúc và phân công của người mới bắt đầu theo mốc đã xác nhận; lịch sử cũ không bị ghi đè.

Quy tắc tránh xung đột phải xét vai trò thực tế. Không cho hai người cùng giữ vai trò độc quyền “người lái chính đang thực hiện” của cùng chặng nếu mô hình chỉ cho phép một người, nhưng không cấm tài xế phụ hoặc người đi cùng có vai trò khác.

### Bước 4: Cho phép tiếp tục hành trình

Chỉ phát hành lệnh tiếp tục theo điều kiện vận hành đã thống nhất: xe còn phù hợp, người nhận đủ điều kiện theo hồ sơ doanh nghiệp, bàn giao có căn cứ, ngoại lệ đã được xử lý hoặc có phương án được duyệt. Việc tiếp tục không có nghĩa các khiếu nại hay chênh lệch đã được đóng.

## 5. Luồng vận hành khi thay phương tiện

```mermaid
flowchart TD
    A[Phát sinh nhu cầu thay xe] --> B[Giữ hàng và ghi nhận hiện trạng]
    B --> C[Điều hành duyệt phương án và xe nhận]
    C --> D[Chốt bảng kê nguồn và điểm chuyển]
    D --> E[Dỡ và đối chiếu hàng theo đơn vị được phép]
    E --> F{Có chênh lệch?}
    F -->|Có| G[Tách ngoại lệ và xác định tập hàng được nhận]
    F -->|Không| H[Xếp hàng theo bảng kê nhận]
    G --> H
    H --> I[Xác nhận bên giao và bên nhận]
    I --> J[Chốt niêm phong, chặng mới và trách nhiệm]
    J --> K[Cho xe nhận tiếp tục theo phê duyệt]
```

### Giữ quyền kiểm soát hàng trước khi thay xe

Khi xe không thể tiếp tục, ghi nhận thời điểm, địa điểm, nguyên nhân và người đang quản lý hàng. Tạm dừng các thao tác có thể tạo hai lịch sử mâu thuẫn, chẳng hạn cùng xác nhận một kiện đã chuyển sang xe khác trong khi kho đích vẫn nhận kiện đó theo xe cũ.

Điểm chuyển phải phù hợp cho giao nhận và kiểm soát hàng theo phương án doanh nghiệp. Nếu cần lưu tạm, tạo vị trí lưu tạm cụ thể cùng người hoặc đơn vị tiếp nhận. Không dùng một trạng thái chung “đang trung chuyển” để che cả ba tình huống: còn trên xe cũ, nằm ở điểm chuyển và đã lên xe mới.

### Chọn phương tiện nhận theo hàng thực tế

Không chỉ so biển số xe. Cần kiểm tra khả năng chở số lượng, khối lượng, thể tích còn lại, tính phù hợp của khoang hàng, phương án xếp dỡ và khả năng đi tiếp tới điểm dự kiến. Nếu xe nhận đã có hàng khác, xét khả năng còn trống chứ không lấy toàn bộ năng lực danh nghĩa.

Nếu xe nhận không chở hết, điều hành phải chọn tập hàng đi trước và phương án cho phần còn lại. Không xác nhận toàn bộ bảng kê đã lên xe mới rồi để nhân viên tự nhớ những kiện chưa chuyển.

### Đối chiếu dỡ hàng và nhận hàng

Có thể dùng quét kiện hoặc quét đơn vị chứa đã chốt thành phần. Cả hai cách phải cho phép truy từ bảng kê nhận tới từng kiện liên quan. Phần mềm cần thể hiện mức bằng chứng: “đã quét kiện trực tiếp” khác “đã nhận theo bao niêm phong”.

Một lượt quét dỡ khỏi xe A chưa đủ chứng minh xe B đã nhận. Nếu qua khu lưu tạm, sẽ có hai lần chuyển quản lý: từ xe A vào khu lưu tạm và từ khu lưu tạm lên xe B. Nếu chuyển trực tiếp, vẫn cần phân biệt sự kiện dỡ, xếp và xác nhận nhận hàng trong cùng hồ sơ để biết thao tác còn thiếu ở đâu.

Đối với tập hàng dự kiến ban đầu, có thể đối soát theo:

> Tập dự kiến = tập đã nhận hợp lệ + tập còn ở nguồn hoặc khu lưu tạm đã xác định + tập chưa xác định vị trí đang mở ngoại lệ.

Ba tập ở vế phải phải tách biệt nhau. Hàng thừa không thuộc bảng kê nguồn được ghi thành nhóm phát sinh riêng để xác minh; không dùng hàng thừa bù số lượng cho hàng thiếu chỉ vì tổng đếm vừa đủ.

### Chốt phương án đi tiếp

Bảng kê xe nhận chỉ chứa tập hàng thực sự được chấp nhận. Bảng kê gốc vẫn giữ nguyên hoặc được quản lý bằng phiên bản có lịch sử, kèm liên kết tới bảng kê chuyển và hồ sơ chênh lệch. Cập nhật chặng tiếp theo, người quản lý hàng, xe và niêm phong mới đối với đúng tập hàng đó.

Thông tin dự kiến tới điểm tiếp theo được tính lại từ phương án thực hiện. Nếu có nguy cơ chậm cam kết, điều hành cần nhìn thấy tác động tới chuyến nối và các nhóm hàng, không chỉ thấy thông báo “thay xe thành công”. Việc thông báo cho khách hàng hoặc đối tác phải theo quy trình liên lạc đã được doanh nghiệp phê duyệt.

## 6. Mô hình trạng thái không làm mất hàng khi bàn giao một phần

Một trường trạng thái duy nhất không đủ mô tả toàn bộ quá trình. Nên tách ba lớp:

| Lớp | Ví dụ trạng thái | Điều không được suy diễn |
|---|---|---|
| Hồ sơ bàn giao | Nháp, đang đối chiếu, chờ xác nhận, xác nhận một phần, hoàn tất, hủy | Hồ sơ hoàn tất không có nghĩa mọi chênh lệch đã được giải quyết |
| Chặng vận tải | Đang chạy, đang dừng xử lý, kết thúc tại điểm chuyển, đang thực hiện bằng xe mới | Kết thúc chặng cũ không phải kết thúc giao hàng cho khách |
| Kiện hoặc đơn vị chứa | Trên xe A, tại khu lưu tạm, đã nhận lên xe B, chưa xác định vị trí | Xe B đã xuất phát không có nghĩa mọi kiện của xe A đều nằm trên B |

Một bộ trạng thái minh họa cho hồ sơ chuyển xe:

```text
NHAP
  -> DANG_DOI_CHIEU
  -> CHO_XAC_NHAN
  -> HOAN_TAT

DANG_DOI_CHIEU hoặc CHO_XAC_NHAN
  -> XAC_NHAN_MOT_PHAN
  -> HOAN_TAT, khi đã chốt rõ phần nhận và hồ sơ cho phần không nhận
```

“Hoàn tất” ở đây nghĩa là hồ sơ đã chốt được kết quả, không có nghĩa mọi kiện đều đã tìm thấy. Doanh nghiệp có thể chọn không cho đóng hồ sơ khi còn thiếu hàng, hoặc cho đóng bước bàn giao nhưng bắt buộc ngoại lệ vẫn mở. BA phải ghi rõ cách chọn, tránh để hai bộ phận hiểu cùng một nút theo hai nghĩa.

Hủy hồ sơ nháp khác với sửa một bàn giao đã có hiệu lực. Với bàn giao đã xác nhận, phải tạo thao tác điều chỉnh hoặc hoàn trả có liên kết, không xóa lịch sử. Nếu hàng đã tới kho kế tiếp, việc sửa quá khứ cần được kiểm tra với những sự kiện nhận hàng phát sinh sau đó.

### Những quy tắc bất biến cần giữ

- Một kiện không được đồng thời nằm trong hai tập nhận hàng còn hiệu lực của hai xe khác nhau tại cùng thời điểm nghiệp vụ.
- Một kiện có thể có nhiều lượt quét, nhưng chỉ một lần nhận hợp lệ cho cùng thao tác bàn giao và cùng phạm vi.
- Một bao không được vừa được nhận nguyên bao vừa được cộng thêm toàn bộ kiện thành phần vào tổng nhận như hai lượng hàng độc lập.
- Không xác nhận hàng ngoài bảng kê chỉ vì mã quét hợp lệ trong toàn mạng lưới.
- Người nhận chỉ tiếp nhận đúng tập hàng đã chấp nhận; thiếu hàng chưa rõ vị trí không tự động trở thành hàng trên xe nhận.
- Không ghi giao thành công, thu COD hoặc phát sinh lần giao cuối từ một sự kiện đổi tài xế hay chuyển xe.
- Mọi điều chỉnh đã có hiệu lực đều phải truy được người làm, lý do, phiên bản trước và phạm vi bị ảnh hưởng.

## 7. Nhật ký quét mã, dữ liệu ngoại tuyến và sự kiện sai thứ tự

### Dữ liệu tối thiểu của một sự kiện

Một sự kiện có ích cho đối soát thường cần mã sự kiện, loại thao tác, mã kiện hoặc đơn vị chứa, mã hồ sơ bàn giao, bảng kê và phiên bản, xe nguồn/đích hoặc vị trí, người thực hiện, thiết bị, thời điểm thực hiện, thời điểm hệ thống nhận và bằng chứng liên quan. Mã sự kiện giúp nhận biết gửi lại cùng một thao tác; mã kiện giúp phát hiện việc tạo nhiều thao tác khác nhau cho cùng kiện.

Không được dựa duy nhất vào thời điểm nhận dữ liệu tại máy chủ để dựng thứ tự hiện trường. Cũng không được tin vô điều kiện đồng hồ thiết bị. Khi hai nguồn mâu thuẫn, dùng quan hệ nghiệp vụ giữa các sự kiện, mức tin cậy của thời gian, xác nhận các bên và bằng chứng để xử lý ngoại lệ.

### Quét trùng và gửi lại

Ví dụ thiết bị gửi lại sự kiện nhận kiện P025 do không thấy phản hồi. Nếu cùng mã sự kiện và cùng nội dung, hệ thống trả kết quả đã xử lý, không tăng số nhận từ một lên hai.

Nếu tài xế quét P025 lần nữa, tạo mã sự kiện mới, hệ thống vẫn phải kiểm tra kiện đã được nhận vào cùng hồ sơ hay chưa. Trùng về nghiệp vụ không chỉ là trùng mã sự kiện. Nếu hai xe khác nhau cùng nhận P025 trong các khoảng thời gian xung đột, phải chặn hoặc đưa vào hàng chờ xử lý xung đột, không cho cả hai cùng thành công.

### Cập nhật sai thứ tự

Sự kiện nhận lên xe B có thể tới hệ thống trước sự kiện dỡ khỏi xe A. Không lập tức kết luận nhân viên làm sai, nhưng cũng không tự đóng bàn giao chỉ vì thấy nhận hàng.

Có thể giữ sự kiện ở trạng thái chờ đối chiếu điều kiện trước, hiển thị “đã ghi nhận nhận hàng, đang chờ dữ liệu dỡ/xác nhận nguồn”. Khi dữ liệu còn lại tới và hợp lệ, hệ thống áp dụng theo quan hệ nghiệp vụ. Nếu quá thời hạn vận hành đã thống nhất mà vẫn thiếu, chuyển cho điều hành kiểm tra. Thời hạn này là tham số nội bộ, không phải một con số mặc định áp dụng mọi tuyến.

### Mất kết nối giữa quá trình chuyển hàng

Thiết bị cần hiển thị rõ thao tác đã lưu tại máy hay đã được hệ thống chấp nhận. Nhân viên phải có căn cứ đối chiếu tại chỗ theo phương án ngoại tuyến được phép; màn hình “đã quét” không được làm người dùng tưởng bàn giao đã hoàn tất trên toàn mạng lưới.

Khi kết nối lại:

1. Gửi lại các sự kiện với mã nhận dạng ban đầu, không phát sinh lượt nhận mới chỉ vì đồng bộ lại.
2. Đối chiếu phiên bản bảng kê và phân công có hiệu lực tại thời điểm thao tác.
3. Phát hiện thay đổi xung đột, chẳng hạn kiện đã được nhận ở một hồ sơ khác.
4. Giữ các mục chưa xử lý được ở trạng thái cần đối soát và thông báo đúng người phụ trách.
5. Chỉ chốt trạng thái chính thức theo điều kiện xác nhận, không lấy thời điểm đồng bộ làm thời điểm thực tế một cách máy móc.

Nếu xe đã đi theo phương án ngoại tuyến được phê duyệt, hệ thống cần phân biệt “đã khởi hành thực tế, hồ sơ chờ đồng bộ” với “được hệ thống xác nhận đủ điều kiện”. Điều hành phải thấy phần thiếu để xử lý, thay vì buộc nhân viên nhập lùi những xác nhận không có thật.

## 8. Sản phẩm mẫu: thay xe kèm đổi tài xế

Các mã và dữ kiện dưới đây là tình huống giả định, độc lập với dữ liệu khai thác thực tế.

### Dữ kiện ban đầu

Chuyến CH-041 đi từ Kho Bắc tới Kho Nam bằng xe XE-A, tài xế TX-01. Bảng kê BK-041 phiên bản 1 có 120 kiện, P001 đến P120, đóng thành sáu túi:

| Túi | Thành phần đã chốt | Số kiện theo bảng kê |
|---|---|---:|
| T01 | P001–P020 | 20 |
| T02 | P021–P040 | 20 |
| T03 | P041–P060 | 20 |
| T04 | P061–P080 | 20 |
| T05 | P081–P100 | 20 |
| T06 | P101–P120 | 20 |
| Tổng | Sáu tập không trùng nhau | 120 |

Tại điểm trung chuyển G, xe XE-A không thể tiếp tục. Điều hành duyệt chuyển hàng trực tiếp sang XE-B do TX-02 tiếp nhận; khả năng khai thác còn lại của XE-B đã được kiểm tra phù hợp. Không có bước nhận vào khu lưu tạm trong phương án này.

Quy tắc của tình huống cho phép nhận túi niêm phong nguyên vẹn theo danh sách thành phần đã chốt. Túi có bất thường phải kiểm đếm từng kiện. Trong quá trình đối chiếu:

- T01, T02, T03, T05 và T06 có niêm phong nguyên vẹn, được hai bên nhận theo túi và bảng kê thành phần, tương ứng 100 kiện theo hồ sơ.
- T04 được ghi nhận rách trước khi chuyển sang xe mới. Kiểm đếm trực tiếp tìm thấy P061 đến P079, không tìm thấy P080.
- Mười chín kiện tìm thấy được đóng lại vào T04 với phiên bản thành phần mới và niêm phong mới. Phiên bản cũ vẫn được giữ để đối chiếu.
- TX-02 nhận sáu túi, với tập thành phần được chấp nhận là 119 kiện. P080 được mở hồ sơ thiếu hàng riêng.
- Không có tiền mặt thực thu nào được bàn giao trong lần chuyển này.

### Kết quả nghiệp vụ đúng

**Về số lượng:** 120 kiện dự kiến = 119 kiện được nhận hợp lệ + 1 kiện chưa xác định vị trí. Không có kiện nào còn được xác định nằm trên XE-A sau khi đã kiểm tra kết thúc chuyển hàng. P080 phải mang trạng thái chưa xác định vị trí, không được giả định đang nằm trên một xe rỗng.

**Về mức bằng chứng:** năm túi nguyên niêm phong được tiếp nhận theo hồ sơ chứa 100 kiện; 19 kiện của T04 được kiểm đếm trực tiếp. Không mô tả toàn bộ 119 kiện là “đã quét trực tiếp từng kiện”. Sáu túi cũng không được cộng với 119 kiện thành 125 đơn vị nhận cùng cấp.

**Về trách nhiệm:** TX-02 nhận trách nhiệm với tập 119 kiện theo hồ sơ xác nhận và mức bằng chứng đã nêu. Hồ sơ P080 giữ người quản lý cuối cùng được ghi nhận cùng chuỗi sự kiện để điều tra. Việc ghi nhận người quản lý cuối không đủ để kết luận người đó gây mất hàng hay tự động ghi khoản bồi thường.

**Về chứng từ:** BK-041 phiên bản 1 vẫn thể hiện kỳ vọng ban đầu 120 kiện. Bảng kê xe nhận thể hiện 119 kiện, liên kết tới hồ sơ chuyển xe và ngoại lệ P080. Nếu tổng hợp ở cấp vận đơn hoặc đơn hàng, hệ thống phải thể hiện phần còn thiếu của đối tượng liên quan, không chuyển đồng loạt tất cả thành “đang trên XE-B”.

**Về hành trình:** chặng bằng XE-A kết thúc tại G đối với hàng đã chuyển; chặng bằng XE-B bắt đầu theo xác nhận. Lịch sử không bị sửa thành chuyến CH-041 xuất phát từ Kho Bắc bằng XE-B. Dữ liệu định vị của XE-B không được dùng để khẳng định vị trí thực tế của P080.

### Bộ quy tắc và hồ sơ đầu ra hoàn chỉnh

Với ca CH-041, chọn quy tắc nội bộ minh họa: được chốt kết quả bàn giao cho tập thực nhận, còn hồ sơ thiếu hàng vẫn mở. Gọi **tXN** là thời điểm hai bên xác nhận hợp lệ đúng phiên bản danh sách; đây là mốc nghiệp vụ của ca, không phải giờ máy chủ nhận dữ liệu. Hồ sơ BG-041 liên kết các đầu ra sau:

| Thành phần đầu ra | Giá trị phải lưu sau xác nhận | Kiểm chứng |
|---|---|---|
| Căn cứ nguồn | CH-041, BK-041 phiên bản 1, XE-A, TX-01, điểm G, kỳ vọng P001–P120 | Truy được đủ 120 mã ban đầu, không xóa P080 |
| Bảng kê nhận BK-041-B phiên bản 1 | XE-B, TX-02; P001–P079 và P081–P120, tổng 119 kiện | Tập mã không trùng; 79 + 40 = 119 |
| Mức bằng chứng | T01, T02, T03, T05, T06 nhận theo niêm phong và thành phần đã chốt; T04 phiên bản mới có P061–P079 kiểm đếm trực tiếp | 100 kiện theo túi + 19 kiện kiểm đếm, không cộng thêm sáu túi vào tổng kiện |
| Trách nhiệm và chặng | Tại tXN, TX-02 nhận đúng tập 119 kiện trên XE-B; chặng XE-A kết thúc ở G cho tập đó, chặng XE-B bắt đầu tại G | Lịch sử Kho Bắc → G bằng XE-A còn nguyên; không gán P080 theo vị trí XE-B |
| Ngoại lệ NL-080 | P080 chưa xác định vị trí, liên kết BK-041 và BG-041; giữ người quản lý cuối theo nhật ký; bộ phận ngoại lệ tiếp nhận điều tra | Có người phụ trách hồ sơ, không tự kết luận bồi thường từ người quản lý cuối |
| Chốt hồ sơ | BG-041 ghi đã chốt kết quả với chênh lệch, tham chiếu ngoại lệ NL-080 đang mở; xác nhận của TX-01/TX-02 gắn danh sách và bằng chứng cụ thể | Kết quả bàn giao đã chốt không làm NL-080 chuyển thành đã giải quyết |
| Tiền và bằng chứng giao hàng | Tiền thực bàn giao = 0 đồng; không phát sinh bản ghi thu/nộp COD hoặc lần giao cuối | Biên bản trung chuyển không được dùng thay bằng chứng người nhận cuối nhận hàng |

**Ba quyết định thiết kế và lý do:**

1. **Chốt tập mã thay vì chỉ chốt tổng đếm:** nếu có hàng thừa, tổng vẫn có thể là 120 nhưng P080 vẫn thiếu. So tập mã bảo đảm ngoại lệ không bị bù trừ bằng một kiện khác.
2. **Giữ phiên bản thành phần T04:** người nhận biết mình nhận 19 kiện nào, còn điều tra truy được kỳ vọng 20 kiện trước khi mở túi. Sửa trực tiếp thành phần cũ sẽ xóa căn cứ phát hiện thiếu.
3. **Tách chốt bàn giao khỏi đóng ngoại lệ:** 119 kiện có thể đi tiếp theo phê duyệt trong khi P080 vẫn được theo dõi. Cách này tránh cả việc giữ toàn bộ hàng vô lý lẫn việc đóng thiếu hàng chỉ để chuyến được tiếp tục.

Các tiêu chí Given–When–Then riêng cho sản phẩm này:

| Mã | Given — điều kiện | When — hành động | Then — kết quả |
|---|---|---|---|
| BG-01 | BK-041 kỳ vọng 120; T04 kiểm đếm được P061–P079 | TX-02 xác nhận BK-041-B gồm đúng 119 mã tại tXN | Chỉ 119 mã chuyển trách nhiệm; P080 có NL-080 mở; bảng kê nguồn còn 120 |
| BG-02 | BG-041 đã chốt; một lần gửi lại giữ cùng mã sự kiện và nội dung | Hệ thống tiếp nhận lại sự kiện nhận T02 | Trả kết quả cũ, tập nhận vẫn 119; nhật ký ghi nhận việc gửi lại mà không tạo lượt nhận mới |
| BG-03 | Sự kiện nhận T05 tới trước dữ liệu dỡ và chưa đủ xác nhận nguồn | Hệ thống xử lý dữ liệu tới muộn | Giữ phần T05 chờ đối chiếu; chỉ cho hiệu lực khi đủ điều kiện; không chốt 119 như đã xác nhận trong lúc còn thiếu căn cứ |

### Biến thể cần phân biệt

Nếu XE-B chỉ nhận T01 đến T03, kết quả là 60 kiện đã nhận theo ba túi. Các túi còn lại phải có vị trí và người quản lý thực tế riêng; không áp dụng kết quả 119 kiện của tình huống trước. Nếu thêm XE-C nhận phần còn lại, tạo bảng kê và nhánh chặng cho XE-C, không tăng số nhận của XE-B.

Nếu chỉ TX-02 nhận lái XE-A, không chuyển hàng và niêm phong đều đủ điều kiện, đây là đổi tài xế trên cùng xe. Không sinh các lượt dỡ và xếp giả để làm hồ sơ giống tình huống thay xe.

## 9. Chứng từ, bằng chứng giao nhận và COD

### Chứng từ phải gắn với phạm vi nhận

Một bộ hồ sơ có thể gồm lệnh thay đổi được phê duyệt, bảng kê nguồn, bảng kê thực nhận, biên bản xe, ảnh hiện trạng, thông tin niêm phong và hồ sơ chênh lệch. Chữ ký hoặc xác nhận điện tử phải gắn với phiên bản danh sách mà người nhận đã xem. Không cho ký vào danh sách rỗng rồi bổ sung hàng sau mà không yêu cầu đối chiếu lại.

Bằng chứng bàn giao giữa tài xế và kho hoặc giữa hai tài xế không phải bằng chứng giao hàng cho khách. Nếu hệ thống dùng chung nơi lưu ảnh và chữ ký, loại bằng chứng và đối tượng nhận phải được phân loại rõ. Một ảnh thùng xe hay chữ ký của TX-02 không được làm vận đơn tự động chuyển sang “người nhận đã nhận hàng”.

### Ba con số COD khác nhau

1. **COD dự kiến phải thu:** thông tin yêu cầu thu khi giao hàng.
2. **COD đã thu:** tiền được xác nhận đã nhận từ người trả theo nghiệp vụ thu hộ.
3. **Tiền thực bàn giao:** tiền đã được chuyển từ người giữ tiền sang người nhận tiền trong một lần đối soát cụ thể.

Ba con số không tự động bằng nhau. Chuyển kiện có yêu cầu COD chỉ chuyển trách nhiệm vận chuyển kiện và thông tin liên quan; không tự tạo thu tiền.

Ví dụ có 40 kiện thuộc nhóm được chuyển với tổng COD dự kiến 12.000.000 đồng, nhưng chưa giao cho người nhận và không có tiền mặt đi kèm. Bảng kê hàng có thể tiếp tục mang thông tin COD dự kiến, còn số tiền thực bàn giao của lần thay xe là 0 đồng. TX-02 không vì nhận các kiện đó mà được ghi là đã nộp hoặc đã thu 12.000.000 đồng.

Nếu doanh nghiệp có quy trình được phép vận chuyển tiền thực thu, phải có bảng kê tiền riêng, số tiền từng bên xác nhận, đồng tiền, bằng chứng và liên kết với sổ thu hộ. Khi bên giao khai 5.000.000 đồng nhưng bên nhận đếm 4.900.000 đồng, ghi nhận chênh lệch 100.000 đồng và trạng thái đối soát phù hợp. Không sửa COD dự kiến của vận đơn để che thiếu tiền, không tự bù bằng cước vận chuyển, không lấy xác nhận hàng đủ để suy ra tiền đủ.

## 10. Quyền quyết định và các điểm kiểm soát

| Vai trò | Trách nhiệm chính trong mô hình minh họa | Không nên mặc nhiên được làm |
|---|---|---|
| Điều hành vận tải | Chọn phương án tiếp tục, xe nhận, điểm chuyển, xử lý ảnh hưởng chuyến nối | Xác nhận thay các bên rằng đã nhận đủ hàng khi không có căn cứ |
| Bên đang quản lý hàng | Khai báo hiện trạng, đối chiếu hàng giao, cung cấp bằng chứng | Xóa hàng thiếu khỏi bảng kê gốc |
| Bên nhận hàng | Kiểm tra phạm vi, chấp nhận hoặc ghi nhận chênh lệch | Nhận toàn bộ bằng một xác nhận trong khi chỉ tiếp nhận một phần |
| Nhân sự tại điểm chuyển | Hỗ trợ kiểm đếm, làm chứng hoặc nhận lưu tạm nếu được giao | Bị gán giữ hàng chỉ vì có mặt tại hiện trường |
| Bộ phận xử lý ngoại lệ | Điều tra thiếu/thừa/hư hỏng và đề xuất xử lý | Kết luận trách nhiệm bồi thường chỉ dựa vào trạng thái cuối |
| Bộ phận đối soát COD | Kiểm tra tiền thực thu và tiền bàn giao khi có | Đồng nhất tổng COD dự kiến với tiền mặt đã nhận |

Hệ thống phải thể hiện ai được lập đề nghị, ai được duyệt thay xe, ai xác nhận hàng và ai được điều chỉnh hồ sơ. Có thể cùng một người làm nhiều vai trò trong đơn vị nhỏ, nhưng sự kiện phải ghi đúng tư cách thực hiện. Quyền xử lý khẩn không nên là quyền bỏ qua mọi bằng chứng; cần lý do, phạm vi và bước đối soát bổ sung.

Các ngoại lệ như chênh lệch kiện, sai niêm phong, thiếu xác nhận và lệch tiền có thể có người xử lý và hạn xử lý khác nhau. Một hồ sơ chuyển xe cần liên kết các ngoại lệ, không gộp chúng thành ghi chú tự do duy nhất không có người chịu trách nhiệm theo dõi.

## 11. Tiêu chí nghiệm thu tiêu biểu

Các tiêu chí sau dùng để làm rõ kết quả vận hành mong đợi. Tham số và thẩm quyền phải được thay bằng quy định đã thống nhất của doanh nghiệp khi triển khai.

| Tình huống | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Chỉ đổi tài xế | XE-A giữ nguyên hàng và niêm phong; TX-02 xác nhận đúng phạm vi | Lưu lịch sử phân công và bằng chứng; không tạo dỡ/xếp, không tạo lần giao cuối |
| Chuyển xe đủ hàng | Bảng kê nguồn hợp lệ, toàn bộ hàng được nhận, hai bên xác nhận | Đúng tập hàng có xe và chặng mới; lịch sử xe cũ còn nguyên |
| Chuyển một phần | Xe nhận chỉ nhận một tập con được xác định | Chỉ tập con đổi vị trí và bên quản lý; phần còn lại có vị trí hoặc ngoại lệ riêng |
| Thiếu một kiện | Kỳ vọng 120, xác nhận nhận 119, P080 chưa tìm thấy | Bảng kê nhận 119; P080 không ở XE-B; hồ sơ thiếu hàng giữ mở theo quy tắc |
| Nhận theo túi | Một túi có thành phần đã chốt và đủ điều kiện niêm phong | Ghi nhận đúng mức bằng chứng; không cộng trùng túi và kiện; truy được thành phần |
| Túi có bất thường | Niêm phong không đạt điều kiện nhận nguyên túi | Không cho xác nhận túi nguyên vẹn; yêu cầu xử lý ngoại lệ/kiểm đếm theo quy trình |
| Gửi lại sự kiện | Cùng mã sự kiện và cùng nội dung được tải lên hai lần | Tổng nhận không đổi; trả lại kết quả lần xử lý trước |
| Quét lại cùng kiện | Hai mã sự kiện khác nhau cùng nhận một kiện vào một hồ sơ | Chỉ một lần nhận có hiệu lực; lượt còn lại được nhận biết là trùng nghiệp vụ |
| Xung đột giữa hai xe | Hai hồ sơ cùng yêu cầu nhận một kiện ở thời điểm chồng lấn | Không cho hai vị trí cùng có hiệu lực; có thông báo xử lý xung đột |
| Dữ liệu tới sai thứ tự | Nhận lên XE-B tới trước sự kiện dỡ khỏi XE-A | Giữ trạng thái chờ đối chiếu; không tự kết luận bàn giao hoàn tất |
| Mất kết nối | Quét ngoại tuyến rồi đồng bộ lại | Phân biệt lưu tại máy/đã chấp nhận; giữ thời điểm thực hiện; không nhân đôi số kiện |
| Bảng kê đã đổi | Người nhận xác nhận trên phiên bản không còn phù hợp | Chỉ rõ khác biệt cần đối chiếu; không âm thầm áp chữ ký cho danh sách mới |
| Điều chỉnh sau xác nhận | Phát hiện nhập sai xe sau khi hồ sơ có hiệu lực | Có hồ sơ điều chỉnh liên kết và kiểm tra tác động sự kiện sau; không ghi đè lịch sử |
| Có COD dự kiến | Hàng có yêu cầu thu hộ, không bàn giao tiền thực thu | Không phát sinh thu/nộp tiền từ sự kiện chuyển xe; tiền thực bàn giao bằng 0 |
| Lệch tiền thực bàn giao | Hai bên xác nhận số tiền khác nhau | Giữ hai số, chênh lệch và hồ sơ xử lý; không dùng trạng thái hàng để tự cân bằng tiền |

Ngoài việc kiểm tra trạng thái cuối, cần kiểm tra màn hình điều hành và hồ sơ tra cứu có trả lời được: xe nào giữ tập hàng nào, ai đang quản lý, dựa vào bằng chứng gì, phần nào chưa được xác nhận và ngoại lệ đang do ai xử lý.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Đổi trường xe của CH-041 từ XE-A sang XE-B cho toàn chuyến | Chỉ lưu trạng thái hiện tại nên mất chặng cũ và khó truy trách nhiệm | Sai: cả tuyến đều là XE-B → Đúng: giữ chặng Kho Bắc–G bằng XE-A, thêm chặng từ G bằng XE-B cho đúng tập nhận |
| 2 | Nhận chìa khóa đồng nghĩa nhận tất cả hàng | Gộp bàn giao tài sản với hàng; kỹ thuật viên bị gán trách nhiệm không thực nhận | Tách phạm vi nhận xe/nhận hàng; chỉ cập nhật người quản lý hàng khi có xác nhận danh sách và bằng chứng tương ứng |
| 3 | Quét lại T02 làm tăng số nhận hoặc cộng túi và kiện vào cùng tổng | Thiếu kiểm tra sự kiện gửi lại và không xác định cấp đếm | Giữ mã sự kiện khi gửi lại, kiểm tra trùng nghiệp vụ theo đơn vị/hồ sơ; báo cáo số túi riêng và số kiện thành phần riêng |
| 4 | Nhận 119 thì sửa bảng kê nguồn 120 thành 119 | Muốn khớp số bằng cách xóa kỳ vọng, làm biến mất dấu vết P080 | Giữ nguồn 120, lập bảng kê nhận 119, liên kết ngoại lệ P080; mọi điều chỉnh sau đó có phiên bản và lý do |
| 5 | Màn hình báo hoàn tất ngay sau quét ngoại tuyến hoặc theo thứ tự tải lên | Nhầm lưu tại máy với chấp nhận trên hệ thống; có thể bỏ qua dữ liệu dỡ còn thiếu | Hiển thị riêng đã lưu/chờ đồng bộ/chờ đối chiếu/đã chấp nhận; xét quan hệ sự kiện và xác nhận, không chỉ giờ máy chủ |
| 6 | Nhận kiện có COD là đã nhận tiền; chữ ký TX-02 là đã giao khách | Dùng chung trạng thái cho hàng, tiền và bằng chứng giao cuối; tạo số thu giả | Tách bảng kê hàng, bảng kê tiền và bằng chứng giao cuối; chỉ phát sinh thu/nộp khi có sự kiện tiền hợp lệ, không từ thao tác đổi xe |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, không cộng dồn dữ kiện giữa các bài. Mỗi bài cần nêu kết quả theo tập hàng và căn cứ thay vì chỉ ghi tổng số.

### Bài 1. Đổi người lái, không đổi xe

**Đầu vào:** Chuyến C11 dùng xe V11 chở K11–K20 trong một túi S11 có danh sách thành phần chốt, niêm phong nguyên vẹn. Tài xế D11 bàn giao cho D12 tại điểm M; không dỡ hàng. Chính sách nội bộ cho phép D12 nhận lái xe và nhận trách nhiệm hàng theo túi niêm phong khi hai bên xác nhận. Không có tiền thực thu đi kèm.

**Yêu cầu:** Lập bảng đầu ra gồm phân công tài xế, vị trí mười kiện, căn cứ nhận, tiền thực bàn giao. Nêu ba sự kiện không được tự tạo từ bàn giao này.

### Bài 2. Chuyển một phần và nhận qua khu lưu tạm

**Đầu vào:** Bảng kê BK22 có K21–K26 trên xe V21 do D21 quản lý. Tại điểm M, K21–K24 được dỡ và nhân viên L nhận vào vị trí TAM-1, sau đó D22 xác nhận nhận đúng bốn kiện lên V22. K25 được xác nhận còn trên V21 do D21 quản lý. K26 không tìm thấy sau kiểm tra; điều hành mở ngoại lệ, chưa kết luận nguyên nhân. Không có hàng thừa.

**Yêu cầu:** Lập ba tập đối soát không giao nhau; mô tả hai lần chuyển quản lý của K21–K24; xác định vị trí và người quản lý/đầu mối xử lý cho phần còn lại. Viết một tiêu chí Given–When–Then để không gán cả sáu kiện lên V22.

### Bài 3. Nhật ký ngoại tuyến và đối soát tiền riêng

**Đầu vào:** Hồ sơ H33 chuyển trực tiếp K31 từ V31 sang V32, bảng kê phiên bản 1 có đúng K31. Nhật ký sau là thứ tự máy chủ nhận, không phải thứ tự hiện trường:

| Lượt đến máy chủ | Mã sự kiện | Nội dung |
|---|---|---|
| 1 | E332 | Nhận K31 lên V32; thiết bị có tham chiếu sự kiện dỡ E331 chưa đồng bộ |
| 2 | E332 | Gửi lại cùng nội dung lần 1 |
| 3 | E331 | Dỡ K31 khỏi V31; bằng chứng nguồn hợp lệ, thời điểm hiện trường trước E332 |
| 4 | E333 | Quét nhận K31 lần nữa vào H33, mã sự kiện mới |

Sau lượt 3, hai bên xác nhận hợp lệ đúng danh sách, không có xung đột khác. Một bảng kê tiền độc lập được phép bàn giao trong cùng đợt: bên giao khai 5.000.000 đồng, bên nhận đếm 4.900.000 đồng và chưa chấp nhận số khai. Không có căn cứ điều chỉnh khoản COD dự kiến.

**Yêu cầu:** Viết kết quả xử lý từng lượt và tổng kiện được nhận sau khi đủ điều kiện. Tính chênh lệch tiền; chỉ rõ các số phải giữ, tình trạng đối soát và vì sao không sửa COD dự kiến để cân bằng.

### Bài 4. Tổng hợp hồ sơ thay xe và đổi tài xế

Sử dụng đúng dữ kiện CH-041 ở mục 8, độc lập với biến thể xe chỉ nhận ba túi. Trong lúc chuyển hàng:

1. Thiết bị của TX-02 gửi lại cùng sự kiện nhận T02 hai lần.
2. Sự kiện nhận T05 tới máy chủ trước sự kiện dỡ T05 do thiết bị bên giao mất kết nối.
3. Điều hành muốn sửa bảng kê nguồn từ 120 xuống 119 để “hai bên khớp số”.
4. TX-02 chỉ đồng ý ký nhận tập hàng thực tế, không đồng ý ký “đã nhận đủ 120 kiện”.
5. Có 40 kiện trong tập nhận mang tổng COD dự kiến 12.000.000 đồng, chưa có khoản thu từ người nhận cuối và không có tiền mặt bàn giao.

Hãy xác định số kiện được nhận, mức bằng chứng của từng nhóm hàng, cách xử lý hai sự kiện bất thường, nội dung cần giữ trên bảng kê và cách thể hiện COD. Sau đó viết một tiêu chí nghiệm thu cho trạng thái của P080.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.**

| Đầu ra | Kết quả |
|---|---|
| Phân công | Kết thúc vai trò tương ứng của D11, mở vai trò D12 theo mốc hai bên xác nhận và đúng phạm vi nhận |
| Hàng | K11–K20 vẫn trên V11; D12 nhận trách nhiệm theo S11 và danh sách thành phần đã chốt |
| Căn cứ | Xác nhận hai bên gắn với S11, tình trạng niêm phong và phiên bản danh sách; không tuyên bố đã quét trực tiếp mười kiện |
| Tiền | Thực bàn giao 0 đồng, không tạo bản ghi thu/nộp tiền |

Không tạo lượt dỡ/xếp giả, không tạo lần giao cuối và không tạo trạng thái giao thành công/thu COD. Lý do: chỉ thay người lái và người nhận trách nhiệm theo chính sách, không có các hành vi vật lý hoặc giao cuối tương ứng.

**Bài 2.** Ba tập là {K21, K22, K23, K24} đã nhận trên V22, {K25} còn ở nguồn V21, {K26} chưa xác định vị trí; tổng 4 + 1 + 1 = 6. Bốn kiện đầu có hai lần chuyển: D21 → L tại TAM-1, rồi L → D22 trên V22; không được bỏ qua L vì đã có nhận lưu tạm. K25 do D21 quản lý trên V21. Với K26, giữ người quản lý cuối theo nhật ký và đầu mối ngoại lệ do điều hành phân công, không gán trách nhiệm gây mất cho một người chỉ từ số thiếu. **Given** BK22 có sáu kiện nhưng V22 chỉ xác nhận bốn mã, **When** chốt kết quả chuyển, **Then** chỉ K21–K24 chuyển sang V22/D22; K25 vẫn ở V21/D21; K26 vẫn là ngoại lệ chưa xác định vị trí. Cách chia này làm rõ nơi giữ hàng thay vì cho trạng thái xe xuất phát che phần chưa nhận.

**Bài 3.** Lượt 1 giữ E332 chờ dữ liệu điều kiện trước, chưa chốt nhận chính thức; lượt 2 nhận biết gửi lại cùng mã/nội dung, không tăng lượng; lượt 3 đối chiếu E331 và E332, sau xác nhận hợp lệ cho một kiện K31 có hiệu lực trên V32; lượt 4 phát hiện trùng nghiệp vụ dù mã E333 mới, không tăng số kiện. Tổng nhận hợp lệ là 1 vì số thao tác quét không phải số đơn vị vật lý khác nhau. Giữ số bên giao khai 5.000.000 đồng, bên nhận đếm 4.900.000 đồng và chênh lệch 100.000 đồng, kèm bằng chứng và hồ sơ chờ đối soát; không ghi nhận hai bên đã đồng thuận đủ 5.000.000 đồng. COD dự kiến không đổi vì đó là nghĩa vụ thu, không phải công cụ bù sai lệch tiền thực bàn giao.

**Bài 4.**

- Kết quả chốt vẫn là sáu túi có tập thành phần được nhận tương ứng 119 kiện; không thành bảy túi vì gửi lại T02. Năm túi được nhận theo niêm phong và thành phần đã chốt; 19 kiện của T04 được kiểm đếm trực tiếp rồi đóng lại theo phiên bản mới.
- Sự kiện T05 tới sớm được giữ để đối chiếu điều kiện trước. Chỉ khi dữ liệu còn thiếu được bổ sung và hợp lệ mới áp dụng kết quả xác nhận theo quy tắc; nếu chưa có, hồ sơ thể hiện rõ phần đang chờ.
- Không xóa kỳ vọng 120 kiện ban đầu. Giữ bảng kê nguồn, bảng kê nhận 119 và ngoại lệ thiếu P080 có liên kết. Một phiên bản điều chỉnh nếu có phải giữ lịch sử và không làm mất chênh lệch đã phát sinh.
- TX-02 ký đúng phạm vi 119 kiện với mức bằng chứng và bảo lưu chênh lệch, không bị buộc xác nhận một sự thật sai để xe được đi.
- COD dự kiến vẫn là 12.000.000 đồng cho tập 40 kiện theo dữ kiện; đã thu từ người nhận là 0 đồng trong tình huống này và tiền thực bàn giao cũng là 0 đồng. Ba số được giữ đúng bản chất, không tạo khoản thu giả.
- Tiêu chí mẫu: khi hồ sơ chuyển xe xác nhận tập nhận không chứa P080, hệ thống không gán P080 lên XE-B, giữ ngoại lệ chưa xác định vị trí và lịch sử quản lý cuối đã ghi nhận, đồng thời cho phép tra cứu từ chuyến, bảng kê và đối tượng vận chuyển liên quan.

</details>

## Câu hỏi tự kiểm tra

1. Bàn giao chìa khóa cho kỹ thuật viên có đủ làm người đó thành người nhận toàn bộ hàng không? Vì sao?
2. Vì sao quét túi đã chốt thành phần không được mô tả là đã quét trực tiếp mọi kiện bên trong?
3. Một hồ sơ bàn giao đã chốt có thể liên kết hồ sơ thiếu hàng còn mở không? Điều kiện cần nêu rõ là gì?
4. Cùng một sự kiện được gửi lại khác gì với một lượt quét mới cho cùng kiện? Cần kiểm tra ở những cấp nào?
5. Khi sự kiện nhận hàng tới trước sự kiện dỡ, có nên dùng giờ máy chủ để kết luận thứ tự hiện trường không?
6. Vì sao bằng chứng bàn giao giữa hai tài xế không thay cho bằng chứng giao cho người nhận cuối và không chứng minh đã thu COD?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Không.** Người nhận chìa khóa có thể chỉ quản lý tài sản hoặc sửa xe; trách nhiệm hàng chỉ chuyển theo phạm vi hàng được xác nhận và căn cứ phù hợp, nếu không sẽ gán sai người giữ hàng.
2. **Vì mức bằng chứng khác nhau.** Nhận túi dựa trên niêm phong và thành phần đã chốt, còn quét kiện trực tiếp ghi nhận từng mã tại hiện trường; phải lưu sự khác biệt để điều tra đúng khi có thiếu kiện.
3. **Có, nếu quy trình doanh nghiệp cho phép chốt kết quả bàn giao có chênh lệch.** Cần định nghĩa rõ trạng thái, tập nhận, phần chưa nhận, liên kết ngoại lệ và người xử lý; nếu không, người vận hành có thể hiểu nhầm đã chốt là đã tìm đủ hàng.
4. **Gửi lại giữ cùng mã và nội dung; quét mới có thể có mã sự kiện mới nhưng vẫn trùng nghiệp vụ.** Vì vậy cần kiểm tra mã sự kiện, sau đó kiểm tra đơn vị hàng–hồ sơ–thao tác và xung đột vị trí hiệu lực; chỉ kiểm tra một cấp sẽ vẫn có thể đếm trùng.
5. **Không.** Mất kết nối có thể làm đảo thứ tự tiếp nhận; cần quan hệ trước/sau theo nghiệp vụ, thời gian thực hiện có kiểm tra độ tin cậy và bằng chứng/xác nhận, đồng thời giữ trạng thái chờ đối chiếu khi thiếu dữ liệu.
6. **Vì người nhận, mục đích và phạm vi xác nhận khác nhau.** Tài xế nhận hàng trung chuyển chưa phải người nhận cuối; hàng có yêu cầu COD chưa chứng minh đã thu tiền, nên phải tách bằng chứng giao cuối, sự kiện thu và bảng kê tiền.

</details>

## Checklist nghiệm thu

- [ ] Phân loại rõ nhận xe, đổi người lái và chuyển hàng; nhận chìa khóa không tự đổi người quản lý hàng.
- [ ] Mỗi tập nhận có mã kiện hoặc đơn vị chứa truy được thành phần và phiên bản, không chỉ có tổng đếm.
- [ ] Kỳ vọng nguồn bằng tập đã nhận cộng tập còn ở vị trí xác định và tập chưa xác định; các tập không trùng nhau.
- [ ] Bảng kê nguồn, bảng kê nhận và xác nhận các bên gắn đúng phiên bản; sửa danh sách sau ký phải được đối chiếu lại.
- [ ] Lịch sử xe/tài xế và chặng trước được giữ; tập hàng tách đi hai xe có hai nhánh thực hiện riêng.
- [ ] Nhận theo niêm phong và kiểm đếm trực tiếp có mức bằng chứng riêng; không cộng trùng túi với kiện thành phần.
- [ ] Kiểm thử gửi lại cùng mã sự kiện và quét lại bằng mã mới đều không tăng số nhận hợp lệ.
- [ ] Kiểm thử dữ liệu sai thứ tự và mất kết nối có trạng thái chờ rõ ràng; lưu tại máy không hiển thị thành hoàn tất chính thức.
- [ ] Phần hàng thiếu có ngoại lệ, căn cứ vị trí/người quản lý cuối và người xử lý; không bị gán lên xe nhận chỉ vì xe đã xuất phát.
- [ ] Bằng chứng trung chuyển không làm phát sinh lần giao cuối, giao thành công hoặc thu/nộp COD; lệch tiền có hai số xác nhận và hồ sơ đối soát riêng.

## Kết luận

Đổi tài xế chủ yếu thay người thực hiện; bàn giao xe thay người quản lý tài sản; thay phương tiện có thể chuyển cả vị trí và trách nhiệm với hàng. Chúng có thể xảy ra đồng thời nhưng không thể dùng thay cho nhau trong dữ liệu.

Một mô hình nghiệp vụ tốt giữ được chuỗi bằng chứng cho từng tập hàng, không bỏ mất phần chưa nhận, không đếm trùng khi quét lại và không viết lại quá khứ khi đồng bộ muộn. Khi cần kiểm tra một kiện, câu trả lời phải cụ thể hơn “đang vận chuyển”: **kiện thuộc tập nào, đang ở đâu theo bằng chứng nào, ai đã nhận và còn điều gì chưa được xác nhận**.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện hiển thị chuỗi cung ứng, thời gian sự kiện, địa điểm và thông tin hỗ trợ truy vết khi giao nhận giữa các bên.
- [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra cứu từ vựng nghiệp vụ dùng cùng EPCIS để phân biệt bước xử lý và tình trạng đối tượng; không đồng nhất nhãn sự kiện với mọi điều kiện chuyển trách nhiệm nội bộ.
- [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra cứu định danh đơn vị logistics và việc liên kết đơn vị chứa với dữ liệu phục vụ nhận hàng, đối chiếu, truy vết. Mã T01–T06 trong bài là mã giả định nội bộ, không tuyên bố là SSCC hợp chuẩn.

Các chuẩn trên hỗ trợ định danh và trao đổi dữ liệu; không thay thế quy trình xác nhận, chính sách COD hay thỏa thuận trách nhiệm của doanh nghiệp.
