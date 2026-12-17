# Máy quét mã và điều kiện sử dụng tại cửa nhập, cửa xuất và tuyến giao

> **Trọng tâm bài học:** Phân tích điều kiện dùng máy quét tại cửa nhập, cửa xuất và tuyến giao để mỗi bản ghi xác định đúng kiện, công việc và trách nhiệm bàn giao. **Nguyên tắc cốt lõi:** Đọc được mã chỉ là dữ liệu đầu vào; chỉ chuyển trạng thái khi kiểm tra nghiệp vụ và bằng chứng đạt yêu cầu, đồng thời tách kết quả hàng hóa khỏi kết quả thu, nộp COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi diễn giải một nhật ký quét.
- Xác định điều kiện sử dụng thiết bị và phản hồi phù hợp cho cửa nhập, cửa xuất và tuyến giao.
- Thiết kế quy tắc chấp nhận sự kiện, chống hiệu lực trùng và xử lý bản ghi ngoại tuyến hoặc đến muộn.
- Tính số kiện duy nhất, nghĩa vụ COD, số thực thu và khoản nộp chưa được xác nhận trong một ca giao một phần.
- Viết tiêu chí nghiệm thu kiểm chứng được bằng nhật ký, bảng kê bàn giao và bằng chứng giao hàng.

Một lần máy phát tiếng báo đọc được mã chưa có nghĩa kiện đã nhập kho, đã rời kho hoặc đã giao thành công. Máy quét cung cấp dữ liệu nhận dạng; hệ thống nghiệp vụ phải xác định mã thuộc đối tượng nào, thao tác đang thực hiện là gì và bằng chứng đã đủ để chuyển trạng thái hay chưa.

Bài học tập trung vào cách phân tích việc dùng máy quét trong vận hành logistics: nhận hàng tại cửa nhập, bàn giao tại cửa xuất và giao nhận trên tuyến. Thiết bị được xét theo tác động đến tốc độ xử lý, độ tin cậy của nhật ký và trách nhiệm bàn giao, không đi sâu vào cấu tạo hay cách lập trình thiết bị. Các quy tắc trong ví dụ là giả định của một doanh nghiệp minh họa, không phải quy định chung cho mọi đơn vị vận chuyển.

## 1. Xác định đúng đối tượng trước khi xác định thao tác quét

### 1.1. Bốn đối tượng không được đồng nhất

| Đối tượng | Ý nghĩa trong bài | Hệ quả khi phân tích dữ liệu quét |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng, có thể có nhiều dòng hàng và nhiều đợt thực hiện | Một kiện giao thành công không mặc nhiên làm toàn bộ đơn hàng hoàn thành |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã để xử lý, lưu chuyển và bàn giao | Cần biết chính xác kiện nào được quét; số lần quét không thay thế số kiện duy nhất |
| Vận đơn | Hồ sơ vận chuyển liên kết bên gửi, bên nhận, các kiện và điều kiện dịch vụ | Quan hệ vận đơn với kiện phải được xác nhận theo mô hình của doanh nghiệp; không mặc định một vận đơn luôn chỉ có một kiện |
| Lần giao | Một lần thực hiện công việc giao cụ thể, gắn với nhiệm vụ, người thực hiện và kết quả | Cùng một kiện có thể được giao lại; bằng chứng của lần trước không được tự gán cho lần sau |

Mã vị trí, mã cửa kho, mã bao chứa và mã bảng kê cũng có thể được quét trong cùng quy trình. Chúng là ngữ cảnh của giao dịch, không phải các kiện bổ sung. Giao diện cần phân biệt rõ loại mã đang chờ, chẳng hạn “Quét cửa xuất”, rồi “Quét kiện”.

**Ví dụ xuyên suốt:** Đơn hàng `DH-2601` được thực hiện bằng vận đơn `VD-2601`, gồm hai kiện `K-2601-A` và `K-2601-B`. Tổng tiền thu hộ được thỏa thuận là 900.000 đồng. Trước khi giao, doanh nghiệp đã cho phép giao tách kiện và xác định nghĩa vụ thu của A là 600.000 đồng, B là 300.000 đồng. Đây là phân bổ đã được phê duyệt, không phải kết quả tự chia đều theo số kiện.

Nếu lần giao `LG-01` chỉ giao được A thì:

- A có thể có kết quả giao thành công nếu đủ điều kiện và bằng chứng.
- B vẫn phải có vị trí, người chịu trách nhiệm và hướng xử lý tiếp theo.
- Vận đơn có kết quả giao một phần theo quy tắc tổng hợp của doanh nghiệp.
- Đơn hàng chỉ được cập nhật theo phạm vi hàng thực tế đã thực hiện và liên kết với hệ thống đơn hàng.
- Nghĩa vụ COD và tiền thực thu của lần giao được theo dõi riêng; không mặc nhiên ghi đã thu đủ 900.000 đồng.

### 1.2. Đọc mã khác với xác nhận nghiệp vụ

Một thao tác có thể đi qua các mức sau:

```mermaid
flowchart TD
    A["Thiết bị đọc được chuỗi mã"] --> B["Nhận dạng loại đối tượng"]
    B --> C{"Đúng loại mã và phạm vi công việc?"}
    C -->|Không| X["Báo sai loại hoặc ngoài phạm vi; không chuyển trạng thái"]
    C -->|Có| D{"Kết nối và tác vụ cho phép xác nhận?"}
    D -->|Chưa; được phép lưu tạm| P["Lưu sự kiện chờ với định danh ổn định"]
    P -->|Kết nối phục hồi| E["Kiểm tra quyền, trạng thái và ngữ cảnh hiện hành"]
    D -->|Có| E
    D -->|Chưa; không được lưu tạm| H["Giữ công việc tại bước được phép; báo người phụ trách"]
    E --> F{"Đủ điều kiện và bằng chứng bàn giao?"}
    F -->|Không| V["Từ chối hoặc chờ xác minh có lý do"]
    F -->|Có| G["Chấp nhận sự kiện với hiệu lực nghiệp vụ duy nhất"]
    G --> I["Cập nhật trạng thái phù hợp và trả phản hồi rõ ràng"]
```

Không phải mọi lần đọc đều đi hết chuỗi. Mã đọc được nhưng không thuộc chuyến xuất đang mở phải được báo là sai phạm vi, không phải “quét thành công”. Một bản ghi chờ gửi khi mất mạng phải được thể hiện là chờ xác nhận, không dùng cùng tín hiệu với bản ghi đã được hệ thống tiếp nhận.

BA cần thống nhất ít nhất ba phản hồi: **đọc được mã**, **đã ghi nhận tạm**, **đã được nghiệp vụ chấp nhận**. Khi có màn hình, âm thanh hoặc rung, ý nghĩa phải nhất quán để nhân viên không hiểu nhầm hàng đã được bàn giao chỉ vì nghe tiếng báo.

## 2. Chọn dạng thiết bị theo công việc thực tế

Không có một loại máy phù hợp cho mọi điểm xử lý. Việc lựa chọn bắt đầu từ thao tác vật lý, loại mã trên nhãn và bằng chứng phải thu thập.

| Dạng sử dụng | Bối cảnh có thể phù hợp | Điều kiện nghiệp vụ cần kiểm chứng |
|---|---|---|
| Máy quét nối với máy trạm | Bàn nhận hàng, bàn đối soát cố định | Người thao tác nhìn được phản hồi, chọn đúng phiên nhận/xuất và không phải rời kiện quá xa để xử lý lỗi |
| Máy quét cầm tay kết hợp ứng dụng kho | Nhân viên di chuyển giữa cửa kho, khu chờ, vị trí lưu | Thiết bị luôn gắn đúng tài khoản và công việc; khả năng giữ thiết bị, pin và kết nối đáp ứng ca làm việc |
| Máy quét đeo hoặc thao tác rảnh tay được phê duyệt | Tác vụ lặp lại cần hai tay xử lý hàng | Tư thế làm việc và phản hồi phù hợp; không khiến nhân viên bỏ qua kiểm tra nhãn, ngoại quan hoặc bước xác nhận |
| Điểm đọc cố định trên luồng hàng | Luồng kiện có vị trí đọc ổn định, sản lượng lớn | Xác định được kiện nào được đọc, cách tách kiện chưa đọc và cách xử lý khi một kiện bị đọc nhiều lần |
| Thiết bị di động dùng camera hoặc bộ đọc chuyên dụng | Giao nhận trên tuyến, cần ảnh hoặc chữ ký theo chính sách | Đọc được mẫu nhãn thực tế, thao tác ngoài hiện trường thuận tiện, đủ bằng chứng giao hàng và lưu tạm an toàn khi được phép |

Khả năng đọc mã một chiều hoặc hai chiều phụ thuộc cấu hình thiết bị và ứng dụng. Không suy luận “có camera là đọc tốt mọi nhãn” hoặc “đọc được QR là hệ thống hiểu đúng nội dung”. Cần thử với bộ nhãn đại diện: nhãn nhỏ, nhãn cong trên kiện, nhãn có nhiều mã, nhãn qua lớp bọc và nhãn bị giảm chất lượng trong vận chuyển thông thường.

### 2.1. Các điều kiện cần khảo sát tại nơi sử dụng

- **Điểm đứng và khoảng cách thao tác:** nhân viên có đưa kiện vào vị trí đọc hợp lý mà không gây cản trở luồng hàng không?
- **Chất lượng và vị trí nhãn:** mã kiện có phân biệt được với mã hàng, mã đơn và mã của đối tác không? Có nhãn cũ dễ gây chọn nhầm không?
- **Ánh sáng, bụi, độ ẩm và bề mặt kiện:** các tình huống thực tế ảnh hưởng thế nào đến khả năng đọc? Chỉ sử dụng thiết bị trong điều kiện được đơn vị có trách nhiệm chấp thuận.
- **Kết nối:** vị trí nào có kết nối không ổn định, và tại đó tác vụ nào được phép lưu tạm?
- **Ca làm việc:** cách cấp phát, sạc, đổi máy, trả máy và khôi phục công việc dở dang có tránh mất bản ghi không?
- **Phản hồi:** trong môi trường ồn hoặc nhiều người cùng quét, nhân viên có biết kết quả nào thuộc thao tác của mình không?
- **Tích hợp:** hệ thống có tiếp nhận đúng mã, đúng loại sự kiện và đúng ngữ cảnh, thay vì chỉ đưa một chuỗi ký tự vào ô đang được chọn không?

Không giải quyết áp lực sản lượng bằng cách bỏ qua chốt kiểm tra hoặc thay đổi cơ chế bảo vệ của thiết bị. Nếu thiết bị không đáp ứng điều kiện vận hành, phương án nghiệp vụ là đổi thiết bị được phê duyệt, chuyển sang điểm xử lý phù hợp hoặc tạm dừng bước có rủi ro.

## 3. Tại cửa nhập: từ đọc nhãn đến nhận trách nhiệm

### 3.1. Một phiên nhận hàng phải có ngữ cảnh

Trước khi quét kiện, hệ thống cần biết tối thiểu kho nhận, cửa hoặc khu nhận, chuyến/bảng kê giao đến nếu có, người nhận và đơn vị đang bàn giao. Nhãn được đọc trong phiên nhận nào thì phải được đối chiếu với phiên đó.

Quy trình minh họa:

1. Mở phiên nhận đúng chuyến và xác nhận cửa nhận.
2. Quét kiện, xác định mã kiện duy nhất và vận đơn liên quan.
3. Kiểm tra kiện thuộc bảng kê dự kiến hay là kiện đến ngoài dự kiến.
4. Kiểm tra ngoại quan, số lượng vật lý theo phạm vi công việc và ghi nhận bất thường.
5. Ghi nhận kết quả từng kiện; tách kiện hợp lệ khỏi kiện chờ xác minh.
6. Đối chiếu số kiện duy nhất với số thực giao, lập chênh lệch và hoàn tất bàn giao theo thẩm quyền.

Có thể tách trạng thái “đã quét tại cửa nhập”, “đang chờ kiểm nhận” và “đã tiếp nhận”. Nếu doanh nghiệp dùng một bước nhận duy nhất, BA vẫn phải nêu đầy đủ bằng chứng và điều kiện mà bước đó bao hàm. Không tự mặc định bên nhận đã chịu trách nhiệm chỉ vì thiết bị đầu tiên đã đọc nhãn.

### 3.2. Các ngoại lệ cần định nghĩa

| Tình huống | Cách xử lý nghiệp vụ cần đặc tả | Điều không được suy diễn |
|---|---|---|
| Quét lại cùng kiện trong cùng phiên | Trả lại kết quả đã ghi nhận; không tăng số kiện nhận | Hai lần đọc là hai kiện |
| Kiện không có trong bảng kê | Đưa vào danh sách ngoài dự kiến, xác minh nguồn và xin xử lý theo quyền | Có mã hợp lệ là được nhập vào tồn khả dụng |
| Một mã xuất hiện trên hai kiện vật lý | Ghi nhận nghi vấn nhãn trùng, giữ tách biệt để xác minh và quản lý trách nhiệm | Hệ thống báo trùng nghĩa là kiện thứ hai không tồn tại |
| Nhãn không đọc được | Chuyển sang tra cứu/xác minh có kiểm soát; ghi cách xác định và người xác nhận | Được gõ một mã gần giống để tiếp tục |
| Kiện hư hỏng hoặc dấu niêm phong bất thường | Ghi loại bất thường, bằng chứng và quyết định tiếp nhận có điều kiện hoặc từ chối | Quét được mã chứng minh hàng bên trong nguyên vẹn |
| Bảng kê thiếu kiện | Chốt rõ kiện đã nhận và kiện chưa nhận, lập chênh lệch | Đã quét phần lớn là có thể xác nhận đủ toàn bộ |

Trong ví dụ, bảng kê dự kiến có A và B. Nhân viên đọc A ba lần và B một lần. Tổng số lần đọc là bốn, nhưng tổng kiện nhận duy nhất chỉ là hai. Nếu tại cửa nhập xuất hiện thêm một kiện vật lý mang cùng mã A, đó là ngoại lệ định danh, không phải một lần quét thừa có thể bỏ qua mà không kiểm tra.

### 3.3. Ảnh hưởng đến tồn kho và chứng từ

BA cần chỉ rõ bước nào tạo tồn tại khu chờ, bước nào cho phép đưa hàng vào xử lý và bước nào được coi là nhận bàn giao hoàn tất. Tồn tại khu cách ly không được tự dùng như tồn sẵn sàng xuất. Biên bản hoặc bản ghi bàn giao cần thể hiện được tập kiện nhận, thiếu, thừa, hư hỏng và bên đang chịu trách nhiệm sau quyết định.

Nếu hệ thống kho và hệ thống vận chuyển cập nhật khác thời điểm, cần có trạng thái đối soát thay vì thể hiện hai thông tin mâu thuẫn như cùng lúc “chưa nhận” và “sẵn sàng xuất” mà không giải thích.

## 4. Tại cửa xuất: xác nhận đúng tập kiện và đúng bên nhận

### 4.1. Quét xuất phải gắn với chuyến hoặc nhiệm vụ bàn giao

Tại cửa xuất, câu hỏi không chỉ là “đây có phải mã hợp lệ không?” mà còn là:

- Kiện có thuộc danh sách xuất đã được duyệt không?
- Kiện có đang ở kho/khu vực phù hợp và không bị giữ xử lý không?
- Đích đến, tuyến, chuyến hoặc nhân viên nhận có đúng không?
- Kiện đã được bàn giao cho một chuyến khác chưa?
- Những bước bắt buộc trước xuất, như kiểm nhận hoặc xác minh ngoại lệ, đã hoàn tất chưa?

Một luồng có thể gồm quét gom hàng, quét đưa lên phương tiện và xác nhận bàn giao. Nếu doanh nghiệp coi đó là ba sự kiện khác nhau, phải giữ riêng ý nghĩa; quét gom không được tự ghi thành đã rời kho.

### 4.2. Chốt chuyến và xuất một phần

Tập kiện thực xuất phải được đối chiếu theo mã duy nhất với tập kiện dự kiến. Quy tắc chốt có thể là không cho chốt khi thiếu hoặc cho phép xuất một phần sau phê duyệt. BA phải ghi rõ lựa chọn và trường hợp áp dụng, không để ứng dụng tự suy đoán theo số phần trăm đã quét.

**Ví dụ:** Chuyến `CX-08` dự kiến nhận A và B nhưng chỉ A đã được quét đưa lên phương tiện. Nếu xuất một phần được duyệt, bảng kê thực xuất chỉ có A; B vẫn thuộc trách nhiệm của kho và mang lý do chưa xuất. Không cập nhật toàn bộ `VD-2601` thành “đã xuất đủ hai kiện”. Nếu không cho xuất một phần, hệ thống chặn chốt và giữ phiên mở để xử lý.

Xác nhận phía giao và phía nhận có thể cùng lúc hoặc lệch thời điểm theo quy trình. Khoảng giữa hai mốc cần có trạng thái bàn giao đang chờ xác nhận và trách nhiệm xử lý rõ ràng. Không tạo một “khoảng trống trách nhiệm” chỉ vì dữ liệu đã được gửi đi nhưng chưa có bên nhận xác nhận.

### 4.3. Quét sai và sửa sai

Nếu quét A vào nhầm chuyến chưa chốt, người có quyền có thể yêu cầu loại A khỏi danh sách gom theo quy trình, lưu lý do và dấu vết. Nếu chuyến đã chốt hoặc hàng thực tế đã rời kho, phải dùng nghiệp vụ điều chỉnh phù hợp với thực tế bàn giao. Không xóa nhật ký cũ để làm như chưa từng xảy ra sự kiện.

Máy quét không quyết định quyền đảo trạng thái. Đổi máy, đổi tài khoản hoặc quét lại không phải cách hợp lệ để vượt qua một lỗi nghiệp vụ đang chặn.

## 5. Trên tuyến giao: quét kiện, bằng chứng giao hàng và tiền thu hộ

### 5.1. Quét để kiểm tra đúng nhiệm vụ

Khi nhận tuyến, nhân viên cần đối chiếu các kiện thực nhận với bảng kê của mình. Khi giao, việc quét phải gắn với lần giao đang thực hiện, không chỉ với mã vận đơn.

Một kết quả giao thành công trong ví dụ cần thỏa các điều kiện đã quy định:

- Kiện thuộc nhiệm vụ hợp lệ của người đang thao tác, hoặc có bàn giao lại được ghi nhận.
- Hình thức giao cho người nhận phù hợp điều kiện dịch vụ.
- Có bằng chứng giao hàng bắt buộc, chẳng hạn chữ ký hoặc hình ảnh theo chính sách được áp dụng; dữ liệu được thu trong phạm vi cần thiết.
- Có kết quả thu tiền rõ ràng khi kiện có nghĩa vụ COD, hoặc có ngoại lệ được phê duyệt.
- Sự kiện được hệ thống chấp nhận; nếu chưa đồng bộ thì hiển thị rõ kết quả đang chờ xác nhận.

Quét nhãn chứng minh hệ thống đã đọc một mã trong ngữ cảnh nhất định, không tự chứng minh người nhận đã nhận kiện. Ảnh kiện, tọa độ hoặc thời gian từ thiết bị cũng không nên được coi là bằng chứng độc lập đủ cho mọi loại tranh chấp. Doanh nghiệp cần quy định bộ bằng chứng phù hợp từng hình thức giao, cách xử lý khi thiếu và quyền xem dữ liệu.

Nếu giao không thành công, phải ghi kết quả, lý do, tình trạng kiện và trách nhiệm tiếp theo. Lần giao lại cần có định danh riêng; không ghi đè kết quả cũ thành thành công làm mất lịch sử.

### 5.2. Giao một phần không phải một thao tác “hoàn tất tất cả”

Với `LG-01`, giả sử A được người nhận chấp nhận, B bị từ chối. Quy tắc minh họa cho phép giao tách kiện nhưng không cho mở kiện để giao từng mặt hàng:

| Nội dung | Kết quả đúng |
|---|---|
| Kiện A | Ghi kết quả giao thành công khi đủ bằng chứng của A |
| Kiện B | Ghi từ chối nhận, tiếp tục theo dõi người giữ kiện và luồng xử lý tiếp theo |
| Lần giao LG-01 | Lưu kết quả hỗn hợp: A thành công, B không thành công |
| Vận đơn VD-2601 | Giao một phần; không đóng toàn bộ như đã giao đủ |
| Tiền cần thu cho A | 600.000 đồng theo phân bổ đã được phê duyệt |
| Nghĩa vụ 300.000 đồng của B | Chưa được coi là đã thu; chờ kết quả xử lý B và quy tắc điều chỉnh tương ứng |

Nếu doanh nghiệp chỉ có một mã vận đơn trên cả hai kiện, ứng dụng cần thêm cách xác định từng kiện đã được chấp thuận. Không thể chỉ quét một mã rồi tự suy ra kiện nào đã giao. Khi không xác định được phạm vi vật lý của giao một phần, phải dừng xác nhận phần đó để xác minh.

Giao một phần theo mặt hàng bên trong kiện là một nghiệp vụ khác, cần dữ liệu dòng hàng, quyền mở kiện và quy trình chứng minh riêng. Bài này không mặc định nghiệp vụ đó được phép.

### 5.3. Tách giao hàng, thu tiền và nộp tiền

Ba kết quả khác nhau phải theo dõi được:

1. Hàng đã được giao cho ai, thuộc kiện và lần giao nào.
2. Nhân viên thực tế đã thu bao nhiêu, theo phương thức nào và có bằng chứng gì.
3. Tiền đã được nộp hoặc đối soát về đơn vị hay chưa.

Nếu A đã giao đúng nhưng nhân viên chỉ thu được 580.000 đồng trong khi nghĩa vụ là 600.000 đồng, không được sửa số phải thu thành 580.000 đồng chỉ để cân bảng kê. Cần ghi số thực thu, chênh lệch thiếu 20.000 đồng và chuyển xử lý theo quyền. Trạng thái giao hàng và trạng thái COD có thể là “đã giao” và “lệch thu hộ”, tùy mô hình trạng thái của doanh nghiệp; không che giấu thực tế bằng một trạng thái thành công chung.

Bảng kê thu hộ cần liên kết vận đơn, kiện hoặc phân bổ thu hộ tương ứng, lần giao, người thu, số phải thu, số thực thu, số đã nộp/đã xác nhận và chênh lệch. Nếu thu 600.000 đồng và đã nộp được xác nhận 600.000 đồng thì phần này cân; điều đó không có nghĩa nghĩa vụ 300.000 đồng của B cũng hoàn tất.

Khi hệ thống từ chối một cập nhật giao hàng nhưng nhân viên đã thực sự giữ tiền, phải ghi nhận ngoại lệ tiền đang giữ và đối soát. Không bỏ bản ghi tài chính chỉ vì trạng thái hàng chưa cập nhật được. Ngược lại, bấm hoàn tất trên ứng dụng không chứng minh tiền đã thực sự được nộp.

## 6. Nhật ký quét và quy tắc xử lý dữ liệu không lý tưởng

### 6.1. Nhật ký phải đủ để dựng lại sự việc

Không cần lưu mọi thông tin thiết bị có thể thu thập. Cần lưu đủ thông tin phục vụ vận hành, đối soát và giải quyết tranh chấp, với quyền truy cập và thời hạn lưu theo chính sách.

| Nhóm dữ liệu | Nội dung tối thiểu cần xem xét | Mục đích |
|---|---|---|
| Định danh | Mã sự kiện ổn định, mã kiện, mã vận đơn liên quan | Phân biệt gửi lại cùng sự kiện với sự kiện mới |
| Ngữ cảnh | Loại nghiệp vụ, phiên nhận/xuất, kho/cửa, chuyến hoặc lần giao | Biết một lần quét có ý nghĩa gì |
| Chủ thể | Người thao tác, thiết bị, đơn vị bàn giao/tiếp nhận khi áp dụng | Xác định trách nhiệm và hỗ trợ điều tra sai sót |
| Thời điểm | Giờ thiết bị ghi nhận và giờ hệ thống nhận, kèm ngữ cảnh múi giờ cần thiết | Nhìn thấy độ trễ, không nhầm thời điểm thao tác với thời điểm đồng bộ |
| Quyết định | Đang chờ, chấp nhận, từ chối, cần xác minh; lý do và liên kết điều chỉnh | Hiểu vì sao có hoặc không có chuyển trạng thái |
| Bằng chứng | Tham chiếu bằng chứng giao/nhận, kết quả ngoại quan hoặc xác nhận liên quan | Đối chiếu với thực tế bàn giao |
| COD khi có | Nghĩa vụ áp dụng, số thực thu, phương thức, tham chiếu đối soát | Không trộn số tiền với bộ đếm quét |

Lưu dấu lần đọc thô và lưu sự kiện nghiệp vụ được chấp nhận có thể là hai nhu cầu khác nhau. Nếu giữ cả hai, báo cáo phải tách rõ. Một thiết bị đọc mã A mười lần không được tạo mười bản ghi nhập kho được chấp nhận.

### 6.2. Quét trùng và gửi lại

Có hai trường hợp cần phân biệt:

- **Gửi lại cùng sự kiện:** thiết bị không nhận được phản hồi nên gửi lại bản ghi có cùng mã sự kiện. Hệ thống cần trả lại kết quả đã xử lý và không tạo hiệu lực nghiệp vụ lần hai.
- **Thao tác mới trên cùng kiện:** nhân viên quét lại kiện ở một thời điểm hoặc bước khác. Hệ thống kiểm tra ngữ cảnh: quét lại trong cùng phiên có thể chỉ nhắc “đã ghi nhận”; quét khi nhận ở kho kế tiếp có thể là sự kiện hoàn toàn hợp lệ.

Không dùng quy tắc “cùng mã trong vài giây thì bỏ” làm tiêu chí duy nhất. Quy tắc đó có thể bỏ sót sự kiện hợp lệ hoặc vẫn nhận trùng khi bản tin gửi lại đến muộn. BA cần đặc tả hiệu lực duy nhất theo mã sự kiện và quy tắc công việc theo kiện, phiên, bước xử lý, lần giao tương ứng.

Đối với COD, gửi lại cùng bản ghi thu không được làm tăng tổng thực thu. Một khoản thu bổ sung thực sự cần là giao dịch được định danh riêng, có lý do và được kiểm tra với tổng nghĩa vụ còn lại; không được dùng việc đổi mã sự kiện để biến bản ghi trùng thành khoản thu mới.

### 6.3. Cập nhật sai thứ tự

Giả sử kho đích đã ghi nhận nhận A, sau đó một thiết bị của kho đi mới gửi bản ghi xuất A do trước đó mất mạng. Nếu chỉ lấy bản tin đến sau làm trạng thái mới nhất, A có thể bị lùi từ “đã đến kho đích” về “đã xuất kho đi”.

Cách phân tích đúng là:

1. Xác định quan hệ nghiệp vụ của các sự kiện theo kiện, chặng và phiên bàn giao.
2. Kiểm tra sự kiện đến muộn có bổ sung lịch sử hợp lệ hay mâu thuẫn với dữ liệu đã xác nhận.
3. Nếu hợp lệ, lưu vào lịch sử và liên kết đúng chặng, nhưng không làm lùi trạng thái hiện hành một cách máy móc.
4. Nếu thiếu điều kiện hoặc mâu thuẫn, chuyển kiểm tra; không tự sửa dữ liệu cho khớp bằng việc bỏ sự kiện đã được xác nhận.

Giờ trên thiết bị có thể sai; giờ máy chủ nhận chỉ phản ánh lúc bản tin đến. Cả hai đều hữu ích nhưng không đủ để quyết định thứ tự nghiệp vụ một mình. Nếu chưa có liên kết chặng hoặc bằng chứng đủ rõ, hệ thống nên thể hiện chưa đối soát thay vì tự đoán.

### 6.4. Mất kết nối và chế độ lưu tạm

Phải thống nhất theo từng tác vụ xem có được tiếp tục khi mất mạng hay không. Có thể cho phép ghi nhận kiểm đếm vào vùng chờ nhưng không cho chốt bàn giao nếu cần kiểm tra giữ hàng theo thời gian thực. Không có quy tắc chung rằng mọi thao tác quét đều được làm ngoại tuyến.

Nếu được phép lưu tạm, yêu cầu nghiệp vụ tối thiểu gồm:

- Hiển thị rõ đang ngoại tuyến, số bản ghi chờ và công việc mà bản ghi thuộc về.
- Giữ định danh sự kiện khi gửi lại; không biến một bản ghi cũ thành bản ghi mới sau mỗi lần thử.
- Giữ được kết quả dở dang theo thiết kế được phê duyệt khi ứng dụng gián đoạn; nêu rõ những giới hạn cần người vận hành xử lý.
- Khi nối lại, kiểm tra lại quyền, phân công, hiệu lực bảng kê và điều kiện chuyển trạng thái hiện hành.
- Tách bản ghi được chấp nhận khỏi bản ghi bị từ chối hoặc chờ xác minh; hướng dẫn hành động tiếp theo.
- Có quy trình khi đổi máy hoặc kết thúc ca mà vẫn còn bản ghi chờ, tránh giao thiết bị đi rồi mất trách nhiệm đối soát.

**Ví dụ xung đột:** Nhân viên lưu tạm xác nhận giao B, nhưng trước lúc đồng bộ nhiệm vụ đã bị thu hồi. Hệ thống không tự xác nhận thành công chỉ vì bản ghi có giờ thiết bị sớm hơn. Cần kiểm tra thực tế bàn giao và thời điểm có hiệu lực của thay đổi phân công. Nếu hàng hoặc tiền đã thực sự được giao/thu, ghi ngoại lệ và giải quyết đủ cả trách nhiệm hàng lẫn tiền.

### 6.5. Không đọc được mã và nhập tay

Nhập tay là một đường xử lý ngoại lệ cần kiểm soát, không phải cách bỏ qua toàn bộ kiểm tra. Cần quy định ai được nhập, phải xác minh thêm dữ kiện nào, có cần người thứ hai xác nhận hay không và nhật ký thể hiện phương thức nhận dạng ra sao.

Nếu cấp lại nhãn, phải có quy trình liên kết mã cũ với mã mới và ngăn tạo hai đối tượng nghiệp vụ cho cùng một kiện. Không tự tạo mã mới ngoài quy trình chỉ để vượt qua điểm quét bị lỗi.

## 7. Chuyển yêu cầu vận hành thành điều kiện nghiệm thu

Các tiêu chí sau minh họa một phạm vi nghiệm thu. Doanh nghiệp cần điền các quyết định riêng như được phép ngoại tuyến ở đâu, ai có quyền xuất một phần và bộ bằng chứng nào là bắt buộc.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Mở phiên nhập có A, B; quét A hợp lệ | Hiển thị đúng A, vận đơn liên quan và kết quả nhận theo bước đã cấu hình; chỉ tăng một kiện duy nhất |
| NT-02 | Quét lại A hai lần trong cùng bước của phiên nhập | Báo đã ghi nhận; tổng kiện vẫn là một; không phát sinh hai lần tăng tồn |
| NT-03 | Sau A, quét mã vị trí vào ô đang yêu cầu mã kiện | Báo sai loại mã; không tạo kiện hoặc sự kiện nhận giả |
| NT-04 | Quét một kiện ngoài bảng kê | Tách ngoại lệ ngoài dự kiến và yêu cầu xử lý theo quyền; không tự đưa vào nhóm đã nhận đủ |
| NT-05 | Hai kiện vật lý cùng mang mã A được phát hiện | Có đường ghi nhận nhãn trùng và giữ trách nhiệm với cả hai vật thể để xác minh |
| NT-06 | A được đánh dấu hư hỏng khi nhận | Bằng chứng và quyết định nhận có điều kiện được liên kết; không tự thành tồn sẵn sàng nếu quy tắc yêu cầu cách ly |
| NT-07 | Quét kiện thuộc chuyến khác tại cửa xuất | Bị từ chối với lý do; danh sách thực xuất của chuyến đang mở không tăng |
| NT-08 | Chuyến yêu cầu A và B nhưng mới có A, chưa được duyệt xuất một phần | Không chốt đủ chuyến; hiển thị rõ thiếu B |
| NT-09 | Phê duyệt xuất một phần với A | Bảng kê thực xuất chỉ có A; B vẫn được theo dõi tại kho với lý do chưa xuất |
| NT-10 | Quét A khi giao nhưng chưa có bằng chứng bắt buộc | Không coi lần quét là giao thành công; hiển thị bằng chứng còn thiếu |
| NT-11 | LG-01 giao A, B bị từ chối; chính sách cho giao tách | A và B có kết quả riêng; vận đơn giao một phần; tiền phải thu của A là 600.000 đồng |
| NT-12 | Gửi lại cùng sự kiện giao A và thu 600.000 đồng | Không nhân đôi kết quả giao hoặc tổng thực thu; trả kết quả xử lý nhất quán |
| NT-13 | Thực thu cho A là 580.000 đồng | Giữ nghĩa vụ 600.000 đồng; ghi thực thu 580.000 đồng, lệch thiếu 20.000 đồng và người xử lý |
| NT-14 | Nộp tiền mới chỉ có yêu cầu nộp, chưa được xác nhận | Không coi nghĩa vụ nộp đã hoàn tất; người thu và bộ phận đối soát thấy cùng trạng thái chờ |
| NT-15 | Điểm làm việc mất mạng, tác vụ không được phép ngoại tuyến | Không ghi thành công giả; hướng dẫn giữ hàng ở bước được phép và xử lý tiếp |
| NT-16 | Tác vụ được phép lưu tạm, sau đó kết nối phục hồi | Mỗi bản ghi chỉ có hiệu lực một lần; thấy riêng số được nhận, bị từ chối và chờ xác minh |
| NT-17 | Bản ghi xuất đến sau bản ghi nhận ở kho kế tiếp | Không làm lùi trạng thái máy móc; lưu lịch sử hoặc ngoại lệ theo quan hệ chặng |
| NT-18 | Bản ghi ngoại tuyến mâu thuẫn với phân công mới | Không tự gán vào người/lần giao mới; có kiểm tra và xử lý thực tế hàng, tiền nếu đã phát sinh |
| NT-19 | Nhãn không đọc được và xử lý nhập tay được phép | Kiểm tra đúng đối tượng vẫn được thực hiện; lưu người, lý do và phương thức nhập tay |
| NT-20 | Kết thúc ca còn bản ghi chờ và kiện chưa bàn giao xong | Có danh sách đối soát cùng người nhận xử lý; không báo đóng ca sạch khi còn nghĩa vụ chưa giải quyết |

Không chỉ kiểm thử bằng mã in đẹp trên bàn làm việc. Bộ nghiệm thu nên có nhãn, đóng gói, luồng di chuyển và điều kiện kết nối đại diện, được thực hiện trong phạm vi vận hành an toàn. Những chỉ tiêu về độ trễ, tỷ lệ đọc được hoặc thời gian ca phải được chốt theo mục tiêu thực tế; không tự lấy thông số quảng cáo của thiết bị làm cam kết nghiệp vụ.

## 8. Sản phẩm mẫu: phân tích một ca quét liên hoàn

### Bối cảnh và đầu vào

Dùng đúng mô hình minh họa `DH-2601`, `VD-2601`, hai kiện A và B, nghĩa vụ COD đã phân bổ A 600.000 đồng và B 300.000 đồng. Các diễn biến dưới đây thuộc cùng một ca:

1. Cửa nhập dự kiến nhận A và B. Nhật ký có ba lần đọc A và một lần đọc B; kiểm đếm vật lý xác nhận chỉ có hai kiện, nhãn không trùng trên hai vật thể.
2. Cửa xuất quét đủ A và B. Hai bên xác nhận bàn giao hai kiện cho nhân viên theo tuyến. Thiết bị lưu sự kiện xuất trong lúc mất mạng theo quy trình cho phép.
3. Trong `LG-01`, người nhận chấp nhận A và từ chối B. Chính sách cho phép giao tách kiện; A có đủ bằng chứng giao hàng.
4. Nhân viên thực thu của A là 580.000 đồng, đã khai báo đúng số thực thu. B được trả về điểm xử lý và kho đã xác nhận nhận lại B.
5. Sau khi có bản ghi kho nhận lại B, bản ghi xuất B ở bước 2 mới đến hệ thống. Không có khoản thu nào khác cho vận đơn.
6. Nhân viên đề nghị nộp toàn bộ 580.000 đồng thực thu nhưng bộ phận đối soát chưa xác nhận nhận tiền.

Sản phẩm BA cần chốt:

- Số kiện nhận tại cửa nhập và vì sao không bằng tổng số lần đọc.
- Kết quả cần lưu cho A, B, vận đơn và `LG-01`.
- Số tiền còn chênh lệch của phần đã giao và trạng thái nộp tiền.
- Cách xử lý bản ghi xuất B đến muộn.
- Những liên kết dữ liệu cần có để truy lại ca này mà không dựa vào trí nhớ nhân viên.

### Kết quả đối chiếu hoàn chỉnh

- Cửa nhập nhận **hai kiện duy nhất**. Bốn lần đọc chỉ là số thao tác đọc; dữ kiện đã loại trừ tình huống hai kiện vật lý có cùng mã.
- A giao thành công khi đủ điều kiện; B có kết quả giao bị từ chối và sự kiện kho nhận lại riêng. `LG-01` giữ kết quả hỗn hợp. Vận đơn không được coi là giao đủ; trạng thái tổng hợp cụ thể có thể là giao một phần, kèm thông tin B đã về điểm xử lý. Không đánh dấu B là hoàn trả người gửi nếu mới chỉ về kho.
- Nghĩa vụ cho phần A là **600.000 đồng**, thực thu **580.000 đồng**, chênh lệch thiếu **20.000 đồng**. Phần 300.000 đồng của B chưa thu, được theo dõi theo kết quả xử lý B, không cộng thành tiền đã thu của A.
- Yêu cầu nộp 580.000 đồng chưa được xác nhận nên trạng thái nộp vẫn chờ. Có thể tính số thực thu chưa được xác nhận nộp là 580.000 đồng trong ca này; không gọi toàn bộ 900.000 đồng là khoản tiền nhân viên đã thu mà chưa nộp.
- Bản ghi xuất B đến muộn cần được đối chiếu đúng chuyến/chặng trước lần giao và lần kho nhận lại. Nếu hợp lệ, nó bổ sung lịch sử, không đưa B từ kho trở lại trạng thái đang trên tuyến. Nếu chưa chứng minh được liên kết, đưa vào danh sách cần xác minh.
- Cần liên kết mã kiện, vận đơn, đơn hàng, phiên nhập, bảng kê xuất, bên giao/nhận, tuyến, `LG-01`, bằng chứng giao A, lý do từ chối B, sự kiện nhận lại B, giao dịch thu và bảng kê/yêu cầu nộp tiền. Các quyết định sửa sai phải truy vết được.

### Bộ quy tắc và trạng thái đầu ra bàn giao cho đội triển khai

| Điểm chốt | Quy tắc áp dụng trong ca | Đầu ra được nghiệm thu |
|---|---|---|
| Kiểm nhận | Đếm kiện duy nhất đã kiểm nhận, không đếm số lần đọc | Tập nhận là `{K-2601-A, K-2601-B}`, số lượng 2; không tăng tồn vì A được đọc lại |
| Xuất tuyến | Tập thực xuất chỉ có hiệu lực khi đủ xác nhận bàn giao; bản ghi ngoại tuyến chưa đồng bộ phải hiển thị chờ | Bảng kê thực xuất A, B gắn người giao và người nhận; giữ định danh bản ghi xuất khi gửi lại |
| Kết quả giao | Cho phép tách kiện, không tách mặt hàng trong kiện; mỗi kiện có kết quả riêng | A đã giao có bằng chứng; B từ chối; `LG-01` hỗn hợp; `VD-2601` giao một phần |
| Nhận lại B | Nhận lại tại kho là sự kiện sau lần giao, không phải hoàn trả người gửi | B đang tại kho nhận lại và thuộc trách nhiệm kho sau xác nhận; lưu lý do và liên kết `LG-01` |
| Thu hộ | Không thay nghĩa vụ để khớp số thực thu | A phải thu 600.000, thực thu 580.000, thiếu thu 20.000 đồng; B còn nghĩa vụ 300.000 đồng chưa thu, chưa kết luận miễn/điều chỉnh |
| Nộp tiền | Chỉ giảm khoản thực thu chưa xác nhận nộp khi bên đối soát xác nhận | Yêu cầu nộp 580.000 đồng ở trạng thái chờ; số đã được xác nhận nộp là 0 đồng |
| Sự kiện xuất B đến muộn | Đối chiếu chặng xuất trước `LG-01` và bằng chứng bàn giao | Nếu hợp lệ, bổ sung lịch sử xuất; trạng thái hiện tại của B vẫn ở kho nhận lại. Nếu chưa đủ liên kết, tạo ngoại lệ có người xử lý |

Ba điểm lựa chọn thiết kế cần giải thích cho vận hành:

1. **Giữ cấp kiện trước khi tổng hợp vận đơn:** A và B có số phận khác nhau nên kết quả cấp vận đơn chỉ là kết quả tổng hợp. Cách này tránh việc một lần quét A đóng luôn nghĩa vụ của B và vẫn giữ được phạm vi thực hiện của đơn hàng.
2. **Tách ba sổ kết quả hàng, thu và nộp:** Giao A có bằng chứng không xóa thiếu thu 20.000 đồng; yêu cầu nộp cũng chưa chứng minh đã nhận tiền. Liên kết các sổ bằng kiện, lần giao và giao dịch thu giúp đối soát mà không cộng trùng nghĩa vụ.
3. **Giữ lịch sử theo quan hệ bàn giao thay vì thứ tự bản tin đến:** Bản ghi xuất B thuộc chặng trước không được kéo B ra khỏi kho nhận lại. Định danh sự kiện ổn định còn giúp việc gửi lại không nhân đôi số kiện hay khoản thu.

**Nhánh biên của ca:** Nếu bản ghi xuất B không xác định được chuyến hoặc bên nhận, không ép ghép chỉ theo giờ thiết bị. Giữ nguyên vị trí đã được kho xác nhận, treo riêng bản ghi chờ xác minh và giao người phụ trách đối chiếu bảng kê gốc; tiền của A vẫn phải được đối soát độc lập trong lúc xử lý nhánh này.

## 9. Theo dõi hiệu quả sau triển khai

Một giải pháp quét mã tốt không chỉ làm bộ đếm thao tác tăng nhanh. Cần theo dõi kết quả vận hành và chi phí xử lý ngoại lệ.

| Chỉ số | Cách hiểu cần thống nhất |
|---|---|
| Tỷ lệ nhận dạng ngay ở lần thử đầu | Tính trên tập thao tác và loại nhãn đã định nghĩa, không tính mã sai phạm vi là giao dịch thành công |
| Tỷ lệ sự kiện được chấp nhận không cần nhập tay | Tách khỏi tỷ lệ thiết bị đọc được ký tự; chỉ số này phản ánh cả dữ liệu và quy trình |
| Số kiện xử lý duy nhất theo cửa/ca | Không dùng tổng số lần đọc làm sản lượng kiện |
| Bản ghi chờ đồng bộ và thời gian chờ | Theo dõi theo điểm làm việc và mức ảnh hưởng; bản ghi cũ chưa giải quyết phải có người chịu trách nhiệm |
| Ngoại lệ sai tuyến, ngoài bảng kê, nhãn trùng | Phân loại nguyên nhân để sửa dữ liệu, nhãn hoặc quy trình, không mặc định do lỗi nhân viên quét |
| Giao thành công thiếu bằng chứng | Xác định theo bộ bằng chứng bắt buộc của loại dịch vụ, không suy từ việc có lần quét |
| Chênh lệch COD chưa xử lý | Tách thiếu thu, khoản đang giữ, nộp chưa xác nhận và lệch đối soát; tránh cộng trùng cùng một nghĩa vụ |

Khi đánh giá thay đổi thiết bị, nên so sánh trong điều kiện tương đương về loại kiện, chất lượng nhãn, lưu lượng và độ ổn định kết nối. Nếu máy đọc nhanh hơn nhưng tăng kiện xuất sai chuyến hoặc tăng bản ghi không đối soát được, mục tiêu vận hành chưa đạt.

Điểm cốt lõi của phân tích là xác định **quét đối tượng nào, trong công việc nào, bằng chứng nào đủ, ai nhận trách nhiệm và khi nào trạng thái được chấp nhận**. Thiết bị chỉ tạo giá trị khi chuỗi đó vẫn đúng lúc giao một phần, đọc trùng, dữ liệu đến muộn, mất kết nối hoặc tiền thu hộ không khớp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng tổng lượt đọc làm số kiện nhận | Trộn thao tác thiết bị với đơn vị vật lý; quét lại có thể làm tăng tồn và sản lượng giả | Đếm tập kiện duy nhất được chấp nhận trong đúng phiên/bước; sai: A đọc ba lần = ba kiện → đúng: một kiện A, ba lượt đọc |
| Phát cùng tín hiệu “thành công” cho đọc được, lưu tạm và đã chấp nhận | Nhân viên tưởng hàng đã bàn giao trong khi bản ghi vẫn chờ hoặc bị từ chối | Tách thông báo và ý nghĩa âm/rung/màn hình cho ba mức; thử tại nơi làm việc để nhân viên phân biệt được kết quả của mình |
| Quét mã vận đơn rồi đóng toàn bộ các kiện là đã giao | Không xác định phạm vi kiện được người nhận chấp nhận; mất dấu kiện bị từ chối và thu sai COD | Xác nhận từng kiện thuộc lần giao, kiểm tra bằng chứng và tổng hợp vận đơn sau đó; A giao, B từ chối → vận đơn giao một phần |
| Chọn trạng thái từ bản tin đến sau cùng | Nhầm giờ nhận dữ liệu với thứ tự bàn giao; xuất ngoại tuyến đến muộn làm lùi kiện đã nhận lại | Đối chiếu kiện, chặng, phiên và bằng chứng; lưu lịch sử hợp lệ nhưng giữ trạng thái hiện tại, treo xác minh khi thiếu liên kết |
| Gửi lại bản ghi thu với mã sự kiện mới sau mỗi lần mất phản hồi | Hệ thống tưởng là nhiều khoản thu; số thực thu trên bảng kê tăng dù không có tiền bổ sung | Giữ định danh sự kiện cho lần gửi lại và trả kết quả cũ; khoản thu bổ sung thật phải có giao dịch, bằng chứng và nghĩa vụ còn lại riêng |
| Sửa phải thu bằng thực thu hoặc coi yêu cầu nộp là đã nộp | Che thiếu thu và tiền còn phải đối soát; không thể xác định trách nhiệm cuối ca | Giữ riêng phải thu, thực thu, số được xác nhận nộp và chênh lệch; 600.000 phải thu, 580.000 thực thu → thiếu thu 20.000, không sửa phải thu |
| Nhập tay hoặc đổi máy để vượt lỗi sai chuyến/nhãn không đọc được | Xem ngoại lệ thiết bị là quyền bỏ kiểm tra nghiệp vụ; có thể xuất sai hàng và mất dấu người xác nhận | Dùng quy trình xác minh có quyền, lưu người/lý do/phương thức nhập; vẫn kiểm tra tập kiện và trạng thái. Thiết bị không phù hợp phải đổi sang phương án được phê duyệt, không bỏ chốt kiểm tra |

## Bài thực hành

Các bài độc lập với nhau và với ca `VD-2601`; không cộng số kiện hay tiền giữa các bài. Mọi kiện trong bài là hàng thông thường, tác vụ được thực hiện theo quy trình được đơn vị phê duyệt.

### Bài 1. Đếm đúng tại cửa nhập

**Đầu vào:** Phiên `PN-11` dự kiến ba kiện `N1`, `N2`, `N3`. Trong bước kiểm nhận, nhật ký đọc theo thứ tự là `N1`, `N1`, `VT-09`, `N2`, `NX`. `VT-09` là mã vị trí; `NX` là kiện ngoài bảng kê. Kiểm đếm vật lý xác nhận có N1, N2 và NX, không có nhãn trùng trên hai vật thể. N1 và N2 đủ điều kiện tiếp nhận; chính sách yêu cầu giữ NX ở khu chờ xác minh, không cộng vào số đã nhận theo bảng kê. Chưa có phê duyệt xử lý thiếu N3.

**Đầu ra:** Lập bảng kết quả cho năm lượt đọc; tính số kiện đã nhận theo bảng kê, tập thiếu, tập ngoài dự kiến và số kiện vật lý đang có. Nêu vì sao chưa thể xác nhận nhận đủ cả bảng kê.

### Bài 2. Chốt cửa xuất khi thiếu điều kiện

**Đầu vào:** Chuyến `CX-22` cần `E1`, `E2`; không được xuất một phần nếu chưa có phê duyệt. E1 đã được chấp nhận ở bước đưa lên phương tiện. Sau đó có một thao tác quét mới với E1 trong cùng bước; E3 được quét nhưng thuộc chuyến khác; E2 đang bị giữ để kiểm tra ngoại quan nên chưa đủ điều kiện xuất. Mạng mất trước lúc chốt; chính sách cho lưu tạm thao tác kiểm đếm nhưng không cho chốt bàn giao ngoại tuyến. Không có phê duyệt thay đổi nào khác.

**Đầu ra:** Lập quyết định cho việc quét lại E1, quét E3, yêu cầu xuất E2 và yêu cầu chốt. Ghi tập kiện được chấp nhận ở bước đưa lên phương tiện, trạng thái bàn giao và người/bộ phận còn trách nhiệm xử lý E2. Phân biệt đưa lên phương tiện với bàn giao đã hoàn tất.

### Bài 3. Giao tách và khoản thu gửi lại

**Đầu vào:** `VD-44` gồm P và Q, được phép giao tách trong `LG-44`; nghĩa vụ được duyệt là P 400.000 đồng, Q 200.000 đồng. P được giao với đủ bằng chứng, thực thu 380.000 đồng; Q bị từ chối và vẫn do nhân viên giao giữ, chưa có kho xác nhận nhận lại. Chính sách cho lưu tạm kết quả giao và thu khi ngoại tuyến. Khi có mạng, hệ thống đã chấp nhận kết quả giao P và giao dịch thu `TH-44` 380.000 đồng; do mất phản hồi, thiết bị gửi lại chính `TH-44` hai lần. Nhân viên mới tạo yêu cầu nộp 380.000 đồng, chưa được xác nhận. Không có thu hay nộp nào khác.

**Đầu ra:** Lập một dòng đối soát cho mỗi kiện và một dòng cho lần giao. Ghi kết quả hàng, người đang giữ Q, số phải thu phần đã giao, thực thu duy nhất, thiếu thu và thực thu chưa được xác nhận nộp. Nêu phản hồi cần trả cho hai lần gửi lại `TH-44`.

### Bài 4. Thiết kế nghiệm thu dữ liệu đến muộn

**Đầu vào:** Kiện `R1` đã được kho xác nhận nhận lại bằng `SK-74` sau lần giao `LG-70` bị từ chối; biên bản nhận lại xác định kho đang giữ kiện. Bản ghi xuất `SK-70` từ kho đi đến hệ thống sau `SK-74`, nhưng có đủ liên kết bảng kê, bên giao/nhận và chặng trước `LG-70`; nghiệp vụ xác minh nó hợp lệ. Tiếp đó có lần gửi lại đúng `SK-70` và bản ghi xuất `SK-99` chỉ có mã R1, giờ thiết bị sớm hơn, không xác định được chuyến/chặng hay bên nhận. Người phụ trách đối soát ca được giao xử lý bản ghi chưa đủ liên kết.

**Đầu ra:** Thiết kế bảng quyết định cho `SK-70`, lần gửi lại và `SK-99`, chỉ rõ lịch sử, trạng thái hiện tại, trách nhiệm và phản hồi. Viết bốn tiêu chí Given–When–Then: sự kiện hợp lệ đến muộn; gửi lại; thiếu liên kết; báo cáo cuối ca còn ngoại lệ. Không dùng giờ thiết bị làm chứng cứ duy nhất để ghép `SK-99`.

## Câu hỏi tự kiểm tra

1. Vì sao tín hiệu đọc được mã không thể thay cho xác nhận bàn giao, kể cả khi thiết bị luôn đọc chính xác?
2. Phân biệt gửi lại cùng sự kiện với quét cùng kiện tại kho kế tiếp. Vì sao không nên chỉ bỏ các mã giống nhau trong một khoảng vài giây?
3. Vì sao một vận đơn có hai kiện không đủ để xác định nghĩa vụ COD của từng kiện khi giao một phần?
4. Một bản ghi nhận kiện đến sau có luôn chứng minh việc nhận xảy ra sau bản ghi xuất không? Cần thêm dữ kiện nào?
5. Nếu sự kiện giao bị hệ thống từ chối nhưng nhân viên đã thực thu tiền, có được bỏ khoản thu khỏi ca không? Vì sao?
6. Khi nhãn đọc tốt tại bàn thử nhưng không ổn định tại cửa xuất, BA cần kiểm chứng gì trước khi kết luận phải thay toàn bộ thiết bị?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Lượt đọc | Kết quả cần thể hiện | Hiệu lực với số nhận theo bảng kê |
|---|---|---|
| N1 lần đầu | Kiểm nhận hợp lệ | Tăng 1 |
| N1 lần hai | Đã ghi nhận trong cùng bước | Không tăng |
| VT-09 | Sai loại mã vì đang chờ mã kiện | Không tăng |
| N2 | Kiểm nhận hợp lệ | Tăng 1 |
| NX | Ngoài dự kiến, đưa khu chờ và giao người xác minh | Không tăng |

Số nhận theo bảng kê là **2**, tập đã nhận `{N1, N2}`, thiếu `{N3}`, ngoài dự kiến `{NX}`. Vật lý đang có **3 kiện**, trong đó NX chưa được chấp nhận vào tập nhận theo bảng kê. Không được báo nhận đủ vì N3 chưa đến và chưa có quyết định xử lý thiếu; lượt đọc lặp và mã vị trí không bù được N3.

### Bài 2

| Yêu cầu | Quyết định và phản hồi |
|---|---|
| Quét lại E1 | Báo đã ghi nhận trong bước đưa lên phương tiện; không tăng số kiện hoặc tạo thêm hiệu lực xuất |
| Quét E3 | Từ chối vì sai chuyến; tách xử lý để đưa kiện về đúng luồng, không thêm vào CX-22 |
| Xuất E2 | Chưa chấp nhận vì còn giữ kiểm tra; kho và bộ phận kiểm nhận tiếp tục chịu trách nhiệm xử lý theo phân công |
| Chốt chuyến | Không cho chốt: thiếu E2, không có phê duyệt xuất một phần và không được chốt ngoại tuyến |

Tập được chấp nhận ở bước đưa lên phương tiện là `{E1}`, số lượng 1. Đây **chưa phải bảng kê bàn giao hoàn tất**: phiên vẫn mở/chưa chốt, phải đối chiếu việc giữ E1 và trách nhiệm theo quy trình tại cửa xuất. Không tự chuyển trách nhiệm sang bên nhận chỉ vì E1 đã nằm trên phương tiện. E2 vẫn tại kho trong luồng kiểm tra; cần giải quyết điều kiện giữ, rồi kiểm tra lại trạng thái hiện hành khi nối mạng trước khi thực hiện bước tiếp theo.

### Bài 3

| Phạm vi | Hàng và trách nhiệm | Kết quả COD |
|---|---|---|
| P | Đã giao, đủ bằng chứng gắn LG-44 | Phải thu 400.000; thực thu duy nhất 380.000; thiếu thu 20.000 đồng |
| Q | Từ chối trong LG-44; nhân viên giao vẫn giữ và chịu trách nhiệm cho đến bàn giao được xác nhận | 200.000 đồng chưa thu; tiếp tục theo quyết định xử lý Q, không tự miễn nghĩa vụ |
| LG-44 / VD-44 | Lần giao hỗn hợp, vận đơn giao một phần | Phần đã giao phải thu 400.000; thực thu 380.000; xác nhận nộp 0; thực thu chưa xác nhận nộp 380.000 đồng |

Hai lần gửi lại TH-44 phải trả lại kết quả đã chấp nhận của giao dịch cũ, không tạo khoản thu mới: tổng vẫn 380.000 đồng, không phải 1.140.000 đồng. Thiếu thu 20.000 và khoản 380.000 chờ xác nhận nộp là hai loại theo dõi khác nhau, không cộng lại rồi gọi là một khoản “đã thu chưa nộp”. Q chưa được coi là đã về kho vì chưa có xác nhận nhận lại.

### Bài 4

| Bản ghi | Lịch sử / phản hồi | Trạng thái hiện tại và trách nhiệm |
|---|---|---|
| SK-70 hợp lệ đến muộn | Bổ sung xuất ở chặng trước LG-70, báo chấp nhận và liên kết bằng chứng | R1 vẫn ở kho theo SK-74; không đảo ngược bàn giao nhận lại |
| Gửi lại SK-70 | Trả lại kết quả đã xử lý, không thêm hiệu lực xuất | Không đổi vị trí, tồn hoặc trách nhiệm |
| SK-99 thiếu liên kết | Lưu ở danh sách chờ xác minh có lý do và mã theo dõi; chưa coi là xuất hợp lệ | Kho vẫn giữ R1 theo bằng chứng hiện có; phụ trách đối soát ca xử lý ngoại lệ dữ liệu |

Bốn tiêu chí nghiệm thu:

1. **Given** R1 đã nhận lại theo SK-74 và SK-70 được xác minh thuộc chặng trước LG-70, **When** SK-70 được tiếp nhận muộn, **Then** lịch sử có liên kết chặng xuất, nhưng trạng thái hiện tại vẫn ở kho nhận lại. Điều này bảo toàn thứ tự nghiệp vụ thay vì thứ tự bản tin.
2. **Given** SK-70 đã được chấp nhận, **When** gửi lại cùng định danh SK-70, **Then** trả cùng quyết định và không tạo thêm lần xuất hay chuyển trách nhiệm; người kiểm thử đối chiếu được hiệu lực duy nhất.
3. **Given** SK-99 chỉ có mã kiện và giờ thiết bị, **When** kiểm tra thiếu chuyến/chặng và bên nhận, **Then** đưa chờ xác minh, giữ trạng thái theo SK-74 và gán phụ trách đối soát ca; không ghép tự động vào chặng đã biết.
4. **Given** cuối ca SK-99 chưa được giải quyết, **When** lập báo cáo ca, **Then** hiện rõ mã ngoại lệ, lý do, người xử lý và liên kết R1/SK-74; không báo ca đã đối soát sạch. Nhờ vậy ca sau nhận được công việc tồn thay vì chỉ nhận một tổng đếm.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Máy chỉ xác nhận chuỗi mã đã đọc; còn phải kiểm tra đối tượng, phạm vi công việc, điều kiện, bằng chứng và bên nhận trách nhiệm. Đọc đúng một kiện sai chuyến vẫn là thao tác không được chấp nhận để xuất chuyến hiện tại.
2. Gửi lại dùng cùng định danh sự kiện và không có hiệu lực lần hai; nhận tại kho kế tiếp là công việc mới, có phiên/chặng và trách nhiệm mới. Cửa sổ vài giây không phản ánh ý nghĩa này, nên có thể bỏ sự kiện hợp lệ hoặc nhận trùng một bản tin gửi lại muộn.
3. Số kiện không cho biết giá trị hay thỏa thuận thu. Phải có phân bổ/điều kiện đã được phê duyệt và quy tắc giao tách, nếu không chia đều có thể thu sai hoặc đóng sai nghĩa vụ của kiện chưa giao.
4. Không. Giờ nhận dữ liệu phản ánh lúc bản tin đến, không đủ xác định lúc bàn giao; cần liên kết kiện, chặng, phiên, bên giao/nhận, bằng chứng và thời điểm nghiệp vụ với ngữ cảnh múi giờ. Giờ thiết bị cũng cần xem xét độ tin cậy, không dùng riêng lẻ để ghi đè trạng thái.
5. Không được bỏ. Tiền đang giữ là thực tế cần ghi nhận ngoại lệ và đối soát dù cập nhật trạng thái hàng bị từ chối. Phải giữ liên kết khoản thu với người thu, kiện/lần giao và lý do xung đột để giải quyết cả hàng lẫn tiền.
6. Kiểm chứng bộ nhãn và bao bì thực tế, ánh sáng, vị trí/khoảng cách đọc, nhiều mã trên cùng kiện, cách dùng và phản hồi, kết nối, cấu hình ứng dụng được phê duyệt và điều kiện ca làm việc. Tách lỗi không nhận dạng khỏi lỗi sai phạm vi hoặc chờ đồng bộ để tránh mua thiết bị mới cho một lỗi quy trình; không thử bằng cách vô hiệu hóa chốt bảo vệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tác vụ quy định rõ đang chờ mã cửa/vị trí, kiện, vận đơn hay bảng kê; mã sai loại không tạo hiệu lực nhận/xuất.
- [ ] Đã thử nhãn và luồng thao tác đại diện tại cửa nhập, cửa xuất và tuyến giao trong điều kiện được phê duyệt, không chỉ nhãn đẹp trên bàn.
- [ ] Người vận hành phân biệt được phản hồi đọc mã, lưu tạm và được nghiệp vụ chấp nhận, kể cả tại môi trường ồn.
- [ ] Nhật ký có mã sự kiện ổn định, kiện, công việc/chặng, chủ thể, hai loại thời điểm và quyết định kèm lý do.
- [ ] Gửi lại cùng sự kiện không tăng tồn, số kiện xuất, kết quả giao hoặc thực thu; thao tác hợp lệ ở kho kế tiếp vẫn được nhận.
- [ ] Số kiện nhận/xuất được đối chiếu theo tập mã duy nhất, có luồng riêng cho thiếu, thừa và hai vật thể cùng nhãn.
- [ ] Quyền xuất/giao một phần và kết quả từng kiện được chốt rõ; kết quả vận đơn không đóng nhầm kiện chưa hoàn tất.
- [ ] Trách nhiệm hàng được xác định cả khi bàn giao chờ xác nhận, giao từ chối, nhận lại hoặc còn ngoại lệ cuối ca.
- [ ] Sự kiện đến muộn có quy tắc xác minh chặng và không làm lùi trạng thái máy móc; thiếu liên kết có người xử lý.
- [ ] Danh sách tác vụ được phép ngoại tuyến, bước bị chặn và kiểm tra lại khi đồng bộ được nghiệm thu; đổi máy/cuối ca không làm mất bản ghi chờ.
- [ ] Tiêu chí giao thành công kiểm tra bộ bằng chứng bắt buộc, đúng kiện và đúng lần giao; dữ liệu có quyền xem và thời hạn lưu phù hợp.
- [ ] Bảng kê COD giữ riêng phải thu, thực thu, xác nhận nộp và chênh lệch; thử cả thiếu thu, gửi lại khoản thu và nộp đang chờ.
- [ ] Nhập tay, cấp lại nhãn và sửa sai có phân quyền, lý do, dấu vết; không dùng đổi máy hoặc bỏ kiểm tra để vượt lỗi nghiệp vụ.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ tra cứu nhận dạng, dữ liệu quét và sự kiện; chính sách giao tách, bằng chứng giao hàng và COD trong bài là quy tắc doanh nghiệp minh họa, không phải yêu cầu do các nguồn này ấn định.

1. [GS1 — Barcode Verification Process Implementation Guidelines](https://ref.gs1.org/guidelines/barcode-verification/)
   - Tra cứu hướng dẫn đánh giá chất lượng mã vạch để phân biệt việc máy tình cờ đọc được với đánh giá chất lượng nhãn phục vụ vận hành.
2. [Zebra Technologies TechDocs — Barcode Input](https://techdocs.zebra.com/datawedge/latest/guide/input/barcode/)
   - Tra cứu cách thu dữ liệu từ bộ đọc và phạm vi thiết bị/ứng dụng liên quan; dùng để đặt câu hỏi khảo sát đầu vào, không coi dữ liệu đọc được là quyết định bàn giao.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   - Tra cứu mô hình sự kiện truy xuất, thời điểm sự kiện/ghi nhận, điểm đọc và ngữ cảnh nghiệp vụ khi đặc tả nhật ký quét; không mặc định doanh nghiệp phải triển khai toàn bộ chuẩn.
4. [GS1 — Core Business Vocabulary 2.0](https://ref.gs1.org/standards/cbv/2.0.0/)
   - Tra cứu ý nghĩa bước nghiệp vụ và tình trạng đối tượng để thống nhất cách diễn giải sự kiện tại các điểm giao nhận.
