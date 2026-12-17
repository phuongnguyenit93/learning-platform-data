# Quét mã bao và điều kiện ghi nhận sự kiện cho các kiện bên trong

> **Trọng tâm bài học:** Xác định khi nào quét một bao được phép tạo sự kiện nghiệp vụ cho từng kiện bên trong, dựa trên phiên đóng bao, bản kê đã chốt và bằng chứng bàn giao. **Nguyên tắc cốt lõi:** Chỉ áp dụng cho tập kiện được chứng minh tại thời điểm nghiệp vụ; quét trùng không tạo tác động lần hai, dữ liệu đến muộn không kéo lùi trạng thái và quét bao không thay bằng chứng giao hàng hay thu COD.

## Mục tiêu học tập

- Phân biệt kết quả quan sát bao, tiếp nhận trách nhiệm qua bao và xác nhận giao từng kiện cho người nhận.
- Xác định đúng phiên đóng bao và bản kê có hiệu lực khi lần quét được đồng bộ sau lúc mở bao.
- Thiết kế điều kiện chung của bao, điều kiện riêng từng kiện và chính sách tiếp nhận toàn phần hoặc từng phần.
- Tính số kiện áp dụng mới, đã có và chờ đối soát mà không đếm trùng khi gửi lại hoặc quét trực tiếp xen kẽ quét bao.
- Viết tiêu chí nghiệm thu kiểm chứng được lịch sử, trách nhiệm bàn giao và giới hạn đối với kết quả giao hàng, COD.

Tại điểm trung chuyển, một nhân viên quét mã bao thay vì lần lượt quét từng kiện. Thao tác này có thể rút ngắn thời gian bàn giao, nhưng cũng có thể làm hệ thống ghi nhận sai hàng chục kiện nếu danh sách trong bao đã thay đổi, bao bị mở hoặc cùng lần quét được gửi lại khi thiết bị mất kết nối.

Bài học này phân tích khi nào một sự kiện ở cấp bao đủ điều kiện tạo sự kiện cho các kiện bên trong. Trọng tâm không phải cách đọc mã vạch, mà là mối liên hệ giữa vật chứa, hàng thực tế, bằng chứng bàn giao và trạng thái nghiệp vụ. Các mã, số lượng và quy tắc trong ví dụ là giả định phục vụ học tập, áp dụng cho hàng hóa thông thường; không phải quy định chung của mọi doanh nghiệp logistics.

## 1. Quét bao không đồng nghĩa với quét từng kiện

### Phân biệt đúng đối tượng trước khi đặt quy tắc

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra chỉ từ một lần quét bao |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại, có thể được chia thành nhiều kiện | Toàn bộ đơn đã đi qua điểm trung chuyển khi chỉ một số kiện thuộc bao |
| Kiện hàng | Đơn vị vật lý có mã riêng, được theo dõi qua các lần bàn giao | Kiện đã được kiểm đếm riêng nếu thực tế chỉ quét vật chứa |
| Vận đơn | Hồ sơ hoặc mã theo dõi dịch vụ vận chuyển theo mô hình doanh nghiệp | Một mã vận đơn luôn chỉ có một kiện; quan hệ này phải được mô tả rõ |
| Bao | Vật chứa gom nhiều kiện để xử lý, vận chuyển hoặc bàn giao theo nhóm | Bao luôn giữ nguyên thành phần trong suốt hành trình |
| Lần giao | Một lần thực hiện giao cho người nhận cuối | Kiện đã giao thành công chỉ vì bao đến một kho hoặc bưu cục |

Trong bài, mỗi kiện có mã định danh riêng. Bao cũng có mã riêng và có thể được tái sử dụng ở chu kỳ sau. Vì vậy, **mã in trên bao chưa đủ xác định nhóm kiện**. Cần phân biệt mã bao vật lý với mã phiên đóng bao, chẳng hạn `BAO-18/PHIEN-04`.

Một sự kiện quét bao có thể dẫn đến ba kết quả khác nhau:

1. **Chỉ ghi nhận ở cấp bao:** đã quan sát bao tại cổng kho, chưa đủ bằng chứng về thành phần.
2. **Tạo sự kiện suy ra cho các kiện đủ điều kiện:** xác nhận kiện đi cùng bao trên một chặng được phép.
3. **Chờ đối soát hoặc từ chối áp dụng:** bao không khớp niêm phong, danh sách thiếu tin cậy hoặc ngữ cảnh bàn giao không hợp lệ.

Phải phân biệt “đã lưu lần quét” với “đã chấp nhận nghiệp vụ” và “đã cập nhật trạng thái kiện”. Một bản ghi quét lưu thành công chưa chứng minh hai bước sau thành công.

### Sự kiện suy ra phải nói đúng mức bằng chứng

Nếu quét một bao niêm phong hợp lệ tại điểm nhận, hệ thống có thể ghi nhận “kiện được tiếp nhận qua bao” theo quy tắc vận hành đã phê duyệt. Không nên hiển thị thành “kiện được quét trực tiếp”. Hai loại bằng chứng có giá trị truy vết khác nhau.

Tương tự, quét bao tại cổng nhận không mặc nhiên có nghĩa bên nhận đã kiểm đếm và chấp nhận trách nhiệm. Doanh nghiệp phải xác định rõ mốc nào là quan sát tại cổng, mốc nào là tiếp nhận có xác nhận, ai chịu trách nhiệm trước và sau mốc đó.

## 2. Điều kiện nền: biết chính xác kiện nào thuộc bao nào

### Quan hệ đóng bao phải có lịch sử

Một bảng chỉ lưu “bao hiện tại của kiện” không đủ. Khi lần quét đến muộn, hệ thống cần xác định thành phần của bao tại thời điểm nghiệp vụ diễn ra, thay vì lấy danh sách đang có lúc nhận dữ liệu.

Mỗi phiên đóng bao cần tối thiểu:

| Dữ liệu | Mục đích nghiệp vụ |
|---|---|
| Mã bao vật lý và mã phiên đóng bao | Tránh trộn chu kỳ tái sử dụng bao |
| Mã danh sách đóng bao, phiên bản danh sách | Xác định tập kiện được chốt cho lần bàn giao |
| Các mã kiện duy nhất | Đếm đúng kiện, không đếm số dòng hoặc số lần quét |
| Thời điểm thêm, rút từng kiện và người thực hiện | Truy lại thành phần theo lịch sử |
| Thời điểm chốt, trạng thái đóng/mở, mã niêm phong nếu có | Chứng minh điều kiện bảo toàn thành phần |
| Điểm đi, điểm đến, mã chặng hoặc lượt bàn giao | Ràng buộc lần quét với hành trình đang xử lý |
| Trạng thái bàn giao và bên chịu trách nhiệm | Phân biệt dự kiến vận chuyển với đã nhận thực tế |

Một bản kê dự kiến có 12 kiện không đồng nghĩa đã có đủ 12 kiện trong bao. Cần xác định chứng cứ hoàn thành đóng bao, ví dụ đã quét xác nhận đủ từng kiện, chốt bản kê và xác nhận niêm phong. Không dùng riêng trường “số lượng dự kiến” làm danh sách thực tế.

Các điều kiện dữ liệu quan trọng:

- Mỗi kiện chỉ có một quan hệ vật chứa trực tiếp đang hiệu lực tại cùng một thời điểm, trong phạm vi quy trình được mô hình hóa.
- Không có hai dòng cùng một mã kiện trong cùng phiên bản danh sách được chốt.
- Sau khi chốt và niêm phong, không sửa âm thầm danh sách cũ. Muốn đổi thành phần phải có sự kiện mở bao, rút/thêm kiện và chốt phiên bản mới.
- Không xóa quan hệ cũ khi rút kiện. Lịch sử cũ vẫn cần để giải thích lần bàn giao trước đó.
- Danh sách đã được dùng để bàn giao phải giữ được bản chụp xác định. Một liên kết luôn trả về “danh sách mới nhất” không đáp ứng yêu cầu này.

### Lấy danh sách theo thời điểm nào?

Quy tắc đề xuất trong bài:

> Lần quét chỉ được suy ra sự kiện cho tập kiện thuộc đúng phiên đóng bao và bản kê đã chốt có hiệu lực tại thời điểm xảy ra nghiệp vụ, với bằng chứng rằng bao chưa bị thay đổi trước lần quét đó.

Không chỉ dựa vào đồng hồ thiết bị để chọn phiên bản. Nếu thời gian quét mâu thuẫn với nhật ký mở bao, lệch nhiều so với các mốc bàn giao hoặc không xác định được phiên bản, đưa vào đối soát. Không tự chọn bản kê thuận tiện nhất để làm khớp số lượng.

## 3. Ma trận quyết định: sự kiện nào được lan xuống kiện?

Không có quy tắc “quét bao là đổi trạng thái mọi kiện”. BA cần lập ma trận theo từng loại sự kiện và từng điểm kiểm soát. Bảng dưới là chính sách minh họa, phải được chủ quy trình xác nhận trước khi triển khai.

| Sự kiện ở cấp bao | Có tạo sự kiện cho kiện? | Điều kiện chính | Ý nghĩa được phép ghi nhận |
|---|---|---|---|
| Quét tra cứu thông tin bao | Không | Mục đích chỉ xem dữ liệu | Không thay đổi tiến trình kiện |
| Bao vào khu chờ xuất | Chỉ khi quy trình cho phép | Đúng khu vực, bao hợp lệ, danh sách đã chốt | Kiện đang ở khu chờ qua bao, chưa phải đã xuất kho |
| Xác nhận xuất bao theo chặng | Có điều kiện | Đúng chuyến/chặng, bên xuất có quyền, đủ bằng chứng bàn giao, bao và bản kê hợp lệ | Kiện xuất theo chặng qua bao |
| Bao đến cổng kho nhận | Tùy mốc nghiệp vụ | Phải phân biệt ghi nhận cổng với tiếp nhận trách nhiệm | Có thể chỉ là đã đến cổng, chưa phải đã nhận đủ |
| Bên nhận xác nhận tiếp nhận bao | Có điều kiện | Khớp điểm nhận, phiên bao, niêm phong và biên bản; xử lý đủ ngoại lệ | Kiện được tiếp nhận qua bao theo mức kiểm soát đã công bố |
| Mở bao để chia chọn | Không tự đổi mọi kiện thành đã chia chọn | Mở bao chỉ kết thúc điều kiện bảo toàn vật chứa | Ghi nhận mở bao; chia chọn từng kiện cần bằng chứng tương ứng |
| Quét bao rỗng hoặc thu hồi bao | Không | Đã kết thúc phiên trước | Chỉ liên quan vật chứa |
| Quét bao tại bưu cục giao | Không tạo kết quả giao cuối | Chưa có lần giao, xác nhận người nhận và bằng chứng giao hàng | Không tạo “giao thành công”, “đã thu COD” hay “đã hoàn tất đơn” |

Nếu doanh nghiệp cho phép bao lồng trong vật chứa lớn hơn, cần mô hình hóa quan hệ nhiều tầng riêng, bảo đảm không có vòng lặp và biết bằng chứng ở từng tầng. Không mặc nhiên áp dụng quy tắc của bao trực tiếp cho toàn bộ cây vật chứa khi phạm vi đó chưa được phê duyệt.

### Những cổng kiểm tra bắt buộc

Trước khi tạo sự kiện cho các kiện, cần trả lời đủ các câu hỏi:

1. **Đúng loại thao tác?** Lần quét là tra cứu, đến cổng, xuất hay nhận bàn giao?
2. **Đúng đối tượng?** Xác định được phiên bao và bản kê chốt tương ứng, không chỉ mã bao vật lý?
3. **Đủ tin cậy về thành phần?** Bao còn nguyên trạng theo quy trình; không có mốc mở bao hoặc sửa bản kê chưa giải quyết?
4. **Đúng ngữ cảnh?** Điểm quét, chặng, bên giao/nhận và quyền xác nhận phù hợp?
5. **Đúng từng kiện?** Kiện còn thuộc bản kê, đang ở trạng thái được phép chuyển trên chặng này, chưa bị tách giữ hoặc có ngoại lệ chưa xử lý?
6. **Không lặp tác động?** Sự kiện nguồn hoặc tác động tương đương trên cùng kiện đã được ghi nhận chưa?
7. **Có thể đối soát?** Hệ thống lưu được căn cứ và trả kết quả đến từng kiện hay không?

Chỉ những kiểm tra thật sự áp dụng cho từng kiện mới có thể cho phép xử lý riêng từng kiện. Lỗi chung như không biết phiên bao hoặc niêm phong không khớp làm mất độ tin cậy của cả tập, không phải lý do tùy ý chọn vài kiện để nhận thành công.

## 4. Luồng nghiệp vụ và dấu vết cần lưu

```mermaid
flowchart TD
    A["Nhận lần quét bao"] --> B["Lưu dữ liệu nguồn và mã lần quét"]
    B --> C{"Xác định được phiên bao và bản kê chốt?"}
    C -- Không --> X["Chờ đối soát, chưa cập nhật kiện"]
    C -- Có --> D{"Đạt điều kiện chung của bao và bàn giao?"}
    D -- Không --> X
    D -- Có --> E["Đánh giá từng kiện trong bản kê cố định"]
    E --> F["Phân loại: áp dụng mới, đã có, chờ hoặc từ chối"]
    F --> G["Ghi kết quả theo chính sách toàn phần hoặc từng phần"]
    G --> H["Trả kết quả bao và danh sách ngoại lệ"]
```

### Nhật ký nguồn và sự kiện suy ra

Một lần quét bao nên có dữ liệu đủ để người vận hành giải thích được kết quả:

- Mã lần quét nguồn giữ nguyên khi gửi lại; mã thiết bị, người thao tác và điểm quét.
- Thời điểm xảy ra theo thiết bị, thời điểm máy chủ nhận, thông tin xác minh thời điểm nếu có.
- Loại nghiệp vụ được xác nhận, mã bao, phiên đóng bao, bản kê và phiên bản.
- Chặng, bên giao, bên nhận, tham chiếu biên bản bàn giao và bằng chứng niêm phong theo quy trình.
- Kết quả xử lý chung, mã lý do và số lượng ở từng nhóm kết quả.

Mỗi sự kiện suy ra cho một kiện phải liên kết được với lần quét nguồn, bản kê đã dùng và căn cứ áp dụng. Nên thể hiện rõ:

```text
Nguồn: QUET_BAO
Lần quét nguồn: SCAN-204
Phiên bao: BAO-18/PHIEN-04
Bản kê: BK-204, phiên bản 3
Kiện: K-101
Loại nghiệp vụ: TIEP_NHAN_QUA_BAO
Chặng: HUB-A -> HUB-B, lượt CH-62
Bằng chứng: xác nhận tiếp nhận và kiểm tra niêm phong của lượt CH-62
Kết quả: AP_DUNG_MOI
```

Đây là ví dụ dữ liệu nghiệp vụ, không phải bộ trường bắt buộc của một phần mềm cụ thể. Mã lý do có thể khác, nhưng không được đánh mất sự khác nhau giữa quét trực tiếp và suy ra qua vật chứa.

### Chọn chính sách toàn phần hay từng phần

**Toàn phần:** với một bản kê, nếu một kiện không đủ điều kiện thì chưa áp dụng sự kiện mới cho cả nhóm. Phù hợp khi việc bàn giao được chấp nhận như một đơn vị không chia tách. Lần quét vẫn được lưu, nhưng kết quả nghiệp vụ phải là chưa chấp nhận, không phải thành công.

**Từng phần:** chấp nhận các kiện đủ điều kiện, giữ ngoại lệ cho các kiện còn lại. Chỉ dùng khi quy trình cho phép nhận một phần, xác định được phạm vi nhận thực tế và các bên biết rõ trách nhiệm còn treo. Phải có kết quả từng kiện và tổng hợp trên bao; không ghi “đã nhận đủ bao” khi vẫn có kiện chờ xử lý.

Dù chọn cách nào, lỗi giữa chừng không được làm mất khả năng truy vết. Khi xử lý lại, hệ thống phải nhận biết kiện đã áp dụng và tiếp tục phần còn lại theo cùng bản kê, không tạo tác động mới lần thứ hai. Không được đổi sang bản kê mới chỉ vì lần xử lý trước chưa hoàn thành.

## 5. Quét trùng, sai thứ tự và mất kết nối

### Cùng lần quét được gửi lại

Tình huống thường gặp: nhân viên quét xong nhưng thiết bị chưa nhận phản hồi, sau đó ứng dụng tự gửi lại. Đây là cùng một lần quét nguồn, không phải một lần bàn giao mới.

Yêu cầu nghiệp vụ:

- Dữ liệu gửi lại giữ nguyên mã lần quét nguồn.
- Cùng mã nguồn và cùng nội dung trả lại kết quả đã ghi nhận hoặc tình trạng xử lý hiện tại; không tạo thêm sự kiện cho kiện.
- Cùng mã nguồn nhưng khác phiên bao, bản kê hoặc loại nghiệp vụ là xung đột dữ liệu. Không ghi đè bản cũ; đưa vào kiểm tra.
- Nếu lần đầu chỉ áp dụng được một phần, gửi lại không áp dụng lại phần đã thành công. Kết quả phải chỉ ra phần đã có và phần còn chờ.

### Hai lần bấm quét khác nhau nhưng cùng một nghiệp vụ

Chỉ chống trùng theo mã nguồn chưa đủ: nhân viên có thể vô tình quét lại và tạo một mã mới. Cần thêm quy tắc nhận biết tác động nghiệp vụ đã tồn tại, ví dụ cùng kiện, cùng loại tiếp nhận và cùng lượt bàn giao đã được xác nhận.

Khóa nghiệp vụ phải gắn đúng **kiện + loại sự kiện + lượt bàn giao/chặng phù hợp** và liên kết với phiên bao, bản kê làm bằng chứng. Không chống trùng vĩnh viễn chỉ theo mã kiện hoặc mã bao: một kiện có thể hợp lệ đi qua nhiều chặng, và một bao có thể được dùng lại. Cũng không xem mọi lần quét cách nhau vài giây là trùng; hai điểm kiểm soát khác nhau có thể tạo hai sự kiện hợp lệ.

Lần quan sát thứ hai có thể vẫn được lưu vào nhật ký, nhưng kết quả là “nghiệp vụ đã được ghi nhận”, không làm tăng số kiện tiếp nhận, phí xử lý hoặc số lần bàn giao tính theo sự kiện đó.

### Một kiện có cả quét trực tiếp và quét bao

Giả sử `K-201` đã có sự kiện tiếp nhận trực tiếp cho lượt `CH-63`. Sau đó, một lần quét bao của cùng lượt được đồng bộ muộn và có đủ bằng chứng hợp lệ về thành phần tại thời điểm quét. Không tạo hai lần tiếp nhận và không tăng số lượng lên hai. Có thể liên kết thêm bằng chứng quét bao với kết quả đã có, giữ rõ nguồn gốc của cả hai lần quan sát.

Nếu hai bằng chứng mâu thuẫn về địa điểm hoặc thời điểm, không tự gộp chỉ vì cùng mã kiện. Cần kiểm tra quan hệ vật chứa, chặng và lịch sử thực tế.

### Dữ liệu đến muộn không được kéo lùi trạng thái

Thiết bị có thể ghi nhận xuất bao lúc 08:10 nhưng đến 09:00 mới đồng bộ; kho nhận đã ghi nhận kiện lúc 08:50. Hệ thống phải giữ cả thời điểm xảy ra và thời điểm nhận, không dùng thứ tự đến máy chủ làm thứ tự vận hành duy nhất.

Một sự kiện đến muộn, đủ căn cứ, có thể bổ sung lịch sử còn thiếu mà không đổi trạng thái hiện tại từ “đã tiếp nhận tại kho B” về “đã xuất kho A”. Nếu sự kiện mâu thuẫn hoặc thiếu mốc xác minh, chờ đối soát thay vì tự sắp xếp lại lịch sử cho đẹp.

### Bao đã mở khi dữ liệu quét mới đến máy chủ

Không lấy danh sách hiện tại để áp dụng ngược. Cần xác minh lần quét thuộc phiên bao nào, xảy ra trước hay sau lần mở, bản kê khi đó là gì và bằng chứng có đáng tin hay không. Có dữ liệu xác thực rằng lần quét xảy ra trước mở bao thì đánh giá theo bản kê cũ; không đủ căn cứ thì giữ chờ.

Trong chế độ mất kết nối, thiết bị cần cho người dùng biết “đã lưu trên thiết bị, chưa được xác nhận” thay vì báo đã bàn giao thành công. Việc cho phép vận hành tiếp khi chưa đồng bộ là quyết định riêng về trách nhiệm và xử lý ngoại lệ, không phải hệ quả tự động của lưu cục bộ.

## 6. Sản phẩm mẫu: một bao, ba kiện, hai thời điểm xử lý

### Dữ kiện

Doanh nghiệp giả định cho phép tiếp nhận từng phần nếu ngoại lệ nằm ở trạng thái của từng kiện và danh sách vật lý của bao vẫn đáng tin. Nếu niêm phong hoặc phiên bao có vấn đề, cả lượt tiếp nhận phải chờ đối soát.

- Đơn `DH-50` được chia thành `K-101` và `K-102`; đơn `DH-51` có `K-103`.
- Bản kê `BK-204`, phiên bản 3 của `BAO-18/PHIEN-04` chốt đúng ba kiện trên lúc 07:50 tại kho A; niêm phong `NP-08`.
- Bao được bàn giao đi kho B trên lượt `CH-62` lúc 08:10, với bằng chứng xuất hợp lệ.
- Lúc 08:50, kho B xác nhận tiếp nhận bao, niêm phong khớp. Lần quét `SCAN-204` tham chiếu đúng bản kê và lượt bàn giao.
- `K-101` đủ điều kiện tiếp nhận; `K-102` đã có tiếp nhận hợp lệ cho chính lượt `CH-62` từ một lần quét bao khác lúc 08:49, cùng phiên bao và bản kê; `K-103` có xung đột dữ liệu trạng thái cần đối soát, chưa đủ điều kiện áp dụng sự kiện tiếp nhận.
- Lúc 08:55, bao được mở có nhật ký; `K-101` được đưa sang phiên bao khác. Máy chủ nhận `SCAN-204` lúc 09:00 do mất kết nối.
- Thời điểm 08:50 của lần quét được xác minh bằng bằng chứng bàn giao phù hợp; không chỉ dựa trên đồng hồ thiết bị.

### Phân tích trước khi xem kết quả

1. Khi xử lý lúc 09:00, dùng danh sách ba kiện của bản kê phiên bản 3 hay danh sách hiện tại?
2. Có tạo thêm sự kiện tiếp nhận cho `K-102` không?
3. Có được đánh dấu đã nhận đủ cả bao hoặc hoàn tất `DH-50` không?
4. Nếu `SCAN-204` được gửi lại, kết quả nào không được thay đổi?
5. Nếu thay điều kiện “niêm phong khớp” bằng “niêm phong không khớp”, kết quả chung thay đổi thế nào?

### Tự đối chiếu

Danh sách đánh giá vẫn là ba kiện của `BK-204` phiên bản 3, vì có đủ bằng chứng lần quét xảy ra khi phiên đó còn nguyên trạng. Việc `K-101` được chuyển bao sau 08:55 không loại bỏ lịch sử tiếp nhận lúc 08:50. Tuy nhiên, khi áp dụng muộn, hệ thống không được đưa kiện trở lại bao cũ hoặc làm lùi tiến trình đang hợp lệ.

| Kiện | Kết quả với `SCAN-204` | Tác động mới |
|---|---|---|
| `K-101` | Áp dụng tiếp nhận qua bao cho `CH-62` | Một sự kiện tiếp nhận; giữ các sự kiện hợp lệ diễn ra sau |
| `K-102` | Đã có tiếp nhận cùng nghiệp vụ từ lần quét bao trước | Không tạo tiếp nhận thứ hai; có thể gắn thêm bằng chứng |
| `K-103` | Chờ đối soát xung đột | Chưa đổi trạng thái tiếp nhận |

Tổng hợp: tập bản kê có 3 kiện duy nhất, trong đó 1 áp dụng mới, 1 đã có, 1 chờ. Phạm vi đã xác nhận tiếp nhận của lượt này là 2/3 kiện, không phải 3/3. Cả bao ở trạng thái tiếp nhận một phần/chờ xử lý theo chính sách giả định. Quyền và trách nhiệm với `K-103` vẫn phải được xử lý bằng quy trình ngoại lệ có người phụ trách, không được bỏ trống chỉ vì phần mềm chưa chấp nhận sự kiện.

Đơn `DH-50` có hai kiện đều đã được xác nhận tiếp nhận tại kho B, nhưng đó chỉ là mốc trung chuyển. Không có căn cứ kết luận đơn đã giao thành công cho người nhận. Đơn `DH-51` còn kiện chờ xử lý tại mốc này.

Khi gửi lại `SCAN-204`, số tiếp nhận không tăng; hệ thống giữ liên kết đúng bản kê cũ và không phát sinh tác động thứ hai. Sau khi giải quyết xung đột của `K-103`, việc áp dụng bổ sung phải tham chiếu quyết định đối soát, người có thẩm quyền và bằng chứng, không sửa lịch sử cũ thành “đã nhận đủ ngay từ đầu”.

Nếu niêm phong không khớp thì điều kiện chung về thành phần không đạt. `SCAN-204` không tạo mới sự kiện tiếp nhận qua bao cho bất kỳ kiện nào trước khi kiểm tra. Sự kiện tiếp nhận trước đó của `K-102` đã tồn tại vẫn được giữ nguyên, không bị tự xóa vì bao có ngoại lệ. Cần kiểm đếm, xác minh bàn giao và lập kết quả xử lý riêng.

### Phiếu kết quả và lý do chọn thiết kế

Phiếu kết quả nghiệp vụ sau là đầu ra hoàn chỉnh cho nhánh niêm phong khớp của `SCAN-204`; kèm bảng kết quả từng kiện ở trên để nhân viên kho không phải suy đoán từ một thông báo thành công chung.

| Thành phần đầu ra | Giá trị phải thể hiện |
|---|---|
| Nguồn và phạm vi | `SCAN-204`; `BAO-18/PHIEN-04`; `BK-204` phiên bản 3; lượt `CH-62` |
| Mốc nghiệp vụ / mốc nhận dữ liệu | Tiếp nhận lúc 08:50 / máy chủ nhận lúc 09:00; giữ tham chiếu bằng chứng xác minh thời điểm |
| Đối chiếu tập kiện | 3 kiện duy nhất = 1 áp dụng mới + 1 đã có + 1 chờ + 0 từ chối |
| Kết quả lượt tiếp nhận | Đã xác nhận 2/3 kiện; tiếp nhận một phần, chưa nhận đủ bao |
| Ngoại lệ phải bàn giao xử lý | `K-103`: xung đột trạng thái; bên nhận tại kho B phối hợp bên giao đối soát theo phân công đã thống nhất, lưu người phụ trách cụ thể và quyết định xử lý |
| Dấu vết của `K-101` | Tiếp nhận lịch sử qua bao lúc 08:50; không thay vật chứa hiện tại hoặc xóa các mốc hợp lệ sau 08:55 |
| Giới hạn kết quả | Chưa kết luận hoàn tất đơn, giao thành công hoặc thu COD; không sinh chứng từ tiền từ lần quét này |

Các quyết định thiết kế cần được chủ quy trình duyệt:

1. **Chốt bản kê theo sự kiện, không theo màn hình hiện tại:** giữ `BK-204` phiên bản 3 vì thời điểm quét đã được xác minh. Lựa chọn này bảo toàn lịch sử của `K-101` dù kiện đã chuyển bao sau đó.
2. **Chống trùng ở hai mức:** mã `SCAN-204` nhận biết gửi lại; kiện + nghiệp vụ tiếp nhận + lượt `CH-62` nhận biết tác động đã tồn tại của `K-102`. Nhờ vậy không bỏ sót lần quét mới nhưng cũng không tăng số tiếp nhận.
3. **Tách độ tin cậy của bao khỏi ngoại lệ từng kiện:** niêm phong khớp cho phép xét ba kiện; chính sách từng phần giữ riêng `K-103`. Nếu niêm phong không khớp thì dừng suy ra mới cho cả tập, không chọn ngẫu nhiên kiện để xác nhận.
4. **Tách lịch sử, trạng thái hiện tại và trách nhiệm còn treo:** bổ sung mốc 08:50 không phải đưa kiện quay lại bao cũ; kết quả 2/3 buộc có đầu mối xử lý kiện còn lại. Không đổi nhãn thành nhận đủ để đóng lượt nhanh hơn.

Ba tiêu chí nghiệm thu gắn trực tiếp với phiếu:

- **Cho trước** đúng dữ kiện niêm phong khớp và chính sách từng phần, **khi** xử lý `SCAN-204` lúc 09:00, **thì** có một tiếp nhận mới của `K-101`, không thêm tiếp nhận cho `K-102`, giữ `K-103` chờ và hiển thị 2/3.
- **Cho trước** phiếu đã ghi nhận, **khi** gửi lại cùng nguồn và nội dung, **thì** không phát sinh tác động mới; trả phiếu cũ hoặc trạng thái xử lý tiếp có dấu vết, không cộng thêm vào tổng đã nhận.
- **Cho trước** nhánh thay thế có niêm phong không khớp, **khi** xử lý cùng tập bản kê, **thì** không có tiếp nhận qua bao mới; tiếp nhận hợp lệ trước đó của `K-102` vẫn còn và có hồ sơ ngoại lệ chung của bao.

## 7. Các ngoại lệ BA cần đưa vào quy tắc vận hành

| Ngoại lệ | Xử lý an toàn về nghiệp vụ | Điều cần tránh |
|---|---|---|
| Mã bao có nhưng không tìm được phiên đang bàn giao | Lưu quan sát, yêu cầu xác định phiên và chứng từ | Áp dụng cho phiên mới nhất theo mã bao |
| Bản kê chứa mã kiện lặp | Chặn chốt hoặc chờ sửa có lịch sử; đối chiếu tập mã duy nhất | Đếm hai dòng thành hai kiện |
| Kiện xuất hiện đồng thời trong hai bao | Giữ ngoại lệ quan hệ vật chứa, kiểm tra thời gian và thao tác đóng/rút | Chọn ngẫu nhiên một bao rồi tiếp nhận |
| Bao đến sai kho | Ghi nhận vị trí quan sát thực tế, xử lý tuyến sai theo thẩm quyền | Ghi nhận tiếp nhận đúng tuyến chỉ vì quét được mã |
| Đủ số lượng nhưng khác mã kiện | Lập thiếu/thừa theo từng mã, đối chiếu chứng từ | Coi tổng số khớp là không có chênh lệch |
| Bao mở, rách hoặc niêm phong sai | Không suy ra hàng loạt; kiểm đếm và lập bằng chứng theo quy trình | Xem lần quét bao là bằng chứng nhận đủ từng kiện |
| Một kiện đang giữ xử lý ngoại lệ | Áp dụng chính sách toàn phần/từng phần đã thống nhất | Quét bao làm mất trạng thái giữ của kiện |
| Bản kê hoặc trạng thái thay đổi trong lúc xử lý | Kiểm tra lại điều kiện trước khi áp dụng; giữ bản kê nguồn cố định | Kết quả nửa theo phiên bản cũ, nửa theo bản mới mà không có dấu vết |
| Không đồng bộ được một phần kết quả | Hiển thị phần đã xác nhận và phần chưa rõ; tra cứu theo mã nguồn | Yêu cầu quét lại mọi kiện như lần nghiệp vụ hoàn toàn mới |

Không xóa bản quét sai để “làm sạch” lịch sử. Khi cần điều chỉnh, lưu sự kiện sửa/hủy hiệu lực có lý do, căn cứ và người phê duyệt. Phải đánh giá tác động tới các kiện và các lượt bàn giao sau đó, thay vì chỉ sửa nhãn trạng thái của bao.

### Giới hạn với giao hàng và COD

Quét bao không phải bằng chứng người nhận đã nhận hàng, không thay cho bằng chứng giao hàng và không chứng minh đã thu tiền. Để xác nhận giao một phần hoặc giao thành công, cần theo dõi từng kiện thuộc lần giao tương ứng, kết quả thực tế và bằng chứng theo quy trình giao nhận.

Với COD, các mốc “phải thu”, “đã thu”, “đã nộp” và “đã đối soát” phải có căn cứ riêng. Khi cần xử lý lệch tiền, đối chiếu kết quả giao, số tiền phải thu theo phạm vi thực giao và bảng kê COD. Không dùng sự kiện “đã nhận bao tại bưu cục” để tạo dòng đã thu hoặc cân bằng một khoản lệch.

## 8. Tiêu chí nghiệm thu bám vào kết quả quan sát được

Các tiêu chí dưới đây dùng chính sách và dữ kiện giả định của bài; cần thay tên trạng thái bằng tên đã thống nhất của doanh nghiệp.

| Mã | Điều kiện ban đầu và thao tác | Kết quả phải kiểm chứng |
|---|---|---|
| AC-01 | Bao hợp lệ, bản kê chốt có 3 kiện đủ điều kiện; xác nhận tiếp nhận đúng lượt | Có đúng 3 tác động tiếp nhận mới, từng kiện liên kết lần quét và bản kê; nguồn ghi rõ qua bao |
| AC-02 | Gửi lại cùng mã lần quét và nội dung sau khi AC-01 hoàn tất | Không tăng số sự kiện nghiệp vụ hoặc số kiện tiếp nhận; trả kết quả lần trước |
| AC-03 | Quét lại bằng mã lần quét mới nhưng cùng bao, cùng lượt tiếp nhận đã hoàn tất | Lưu được lần quan sát mới nếu cần; không tạo tác động tiếp nhận lần hai cho từng kiện |
| AC-04 | Một kiện đã quét trực tiếp cùng lượt, hai kiện còn lại đủ điều kiện | 2 áp dụng mới, 1 đã có, tổng phạm vi xác nhận 3 kiện; không thành 4 lượt tiếp nhận |
| AC-05 | Cùng mã lần quét nhưng tham chiếu bản kê khác | Báo xung đột, không ghi đè nguồn và không áp dụng theo nội dung mới |
| AC-06 | Bao mở sau lúc quét nhưng trước lúc đồng bộ; bằng chứng xác minh được lịch sử | Dùng đúng bản kê tại lần quét; không gán lại vật chứa hiện tại và không kéo lùi trạng thái kiện |
| AC-07 | Không xác minh được thời điểm quét so với mở bao | Chờ đối soát, không suy ra hàng loạt theo bản kê hiện tại |
| AC-08 | Niêm phong không khớp | Không có sự kiện tiếp nhận qua bao mới; có ngoại lệ và tham chiếu bằng chứng cần kiểm tra |
| AC-09 | Một kiện chưa đủ điều kiện, quy trình cho phép từng phần | Hiển thị số áp dụng mới/đã có/chờ/từ chối đúng tập kiện; bao không được đánh dấu nhận đủ |
| AC-10 | Một kiện chưa đủ điều kiện, quy trình yêu cầu toàn phần | Không áp dụng mới cho nhóm; lưu được lý do chưa chấp nhận và lần quét nguồn |
| AC-11 | Sự kiện xuất đến muộn sau tiếp nhận hợp lệ | Bổ sung lịch sử nếu đủ căn cứ; trạng thái hiện tại không bị lùi về đã xuất |
| AC-12 | Bao vật lý được tái sử dụng cho phiên mới | Lần quét phiên mới không bị coi là trùng chỉ vì cùng mã bao; không ảnh hưởng kiện của phiên cũ |
| AC-13 | Xác nhận bao đến bưu cục có kiện COD | Không sinh kết quả giao thành công, không ghi đã thu COD, không đóng đơn |

Khi kiểm thử kết quả từng phần, tổng các nhóm loại trừ nhau phải bằng số kiện duy nhất trong bản kê đã chọn. Ví dụ `áp dụng mới + đã có + chờ + từ chối = 3`, không cộng số lần thiết bị gửi dữ liệu. Đồng thời kiểm tra màn hình bao, lịch sử từng kiện và bảng kê bàn giao cho cùng một kết quả; không chỉ kiểm tra thông báo “thành công” trên thiết bị.

Các chỉ số vận hành hữu ích là số lượt quét bao chờ đối soát, số kiện chưa được xác nhận trong lượt tiếp nhận một phần, tỷ lệ gửi lại không tạo tác động mới và số chênh lệch giữa bản kê với kiểm đếm. Chỉ số về thời gian xử lý cần tách thời gian chờ đồng bộ khỏi thời gian xử lý nghiệp vụ để tránh quy lỗi nhầm cho kho hoặc thiết bị.

## 9. Chốt yêu cầu với các bên vận hành

Trước khi nghiệm thu, BA cần có câu trả lời rõ cho những quyết định sau:

- Ai chốt danh sách thực tế trong bao, bằng chứng chốt là gì và ai được mở lại?
- Sự kiện nào chỉ ghi nhận quan sát, sự kiện nào chuyển trách nhiệm, sự kiện nào được suy ra cho kiện?
- Lúc quét không biết phiên bao hoặc niêm phong không khớp thì ai giữ hàng, ai đối soát và bằng chứng cần bổ sung là gì?
- Tiếp nhận một phần có được phép không; ai chịu trách nhiệm với những kiện còn treo?
- Sự kiện đến muộn được bổ sung lịch sử theo điều kiện nào, ai có quyền giải quyết mâu thuẫn?
- Cách trình bày kết quả trên thiết bị có giúp nhân viên biết rõ đã xác nhận bao nhiêu kiện và còn phải làm gì không?

Điểm cốt lõi: **quét bao chỉ được thay cho một nhóm thao tác trên kiện khi có một tập thành phần xác định, bằng chứng bảo toàn phù hợp và quy tắc lan truyền được chấp thuận cho đúng nghiệp vụ**. Luôn giữ liên kết từ trạng thái kiện về lần quét nguồn và bản kê, không để quét trùng tăng số lượng, dữ liệu đến muộn làm sai hành trình, hoặc một mốc trung chuyển biến thành bằng chứng giao hàng hay thu COD.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng danh sách hiện tại khi xử lý lần quét trước lúc mở bao | Mất tham chiếu phiên bản; kiện được thêm sau bị nhận nhầm, kiện đã rút bị bỏ sót lịch sử | Sai: luôn lấy bản kê mới nhất. Đúng: cố định phiên bao, bản kê và thời điểm đã xác minh; không xác minh được thì chờ đối soát |
| Hiển thị mọi lần quét cổng là đã tiếp nhận trách nhiệm | Đồng nhất quan sát với xác nhận bàn giao; hai kho có thể cùng cho rằng bên kia đang giữ trách nhiệm | Tách loại quan sát cổng và loại xác nhận tiếp nhận; chỉ loại thứ hai chuyển trách nhiệm khi đủ chứng từ và đúng bên nhận |
| Chỉ chống trùng bằng mã lần quét hoặc chỉ bằng mã bao vĩnh viễn | Cách thứ nhất bỏ lọt lần bấm mới cùng nghiệp vụ; cách thứ hai chặn cả lần bàn giao hoặc phiên tái sử dụng hợp lệ | Dùng mã nguồn cho gửi lại, kèm kiểm tra tác động theo kiện + nghiệp vụ + lượt bàn giao; giữ phiên bao và bản kê làm căn cứ |
| Niêm phong sai nhưng vẫn nhận vài kiện chỉ vì trạng thái kiện cho phép | Nhầm lỗi chung về độ tin cậy thành phần với lỗi riêng từng kiện; tạo bằng chứng tiếp nhận không được chứng minh | Dừng suy ra mới cho cả tập khi cổng chung không đạt; chỉ chia nhóm áp dụng/chờ khi điều kiện bao đạt và quy trình từng phần được duyệt |
| Lấy số lượng dự kiến hoặc số dòng bản kê làm số kiện đã nhận | Không đối chiếu mã duy nhất và kết quả từng kiện; số tổng có thể khớp dù sai hàng hoặc còn ngoại lệ | Đếm tập mã duy nhất; kiểm tra tổng các nhóm loại trừ nhau; ví dụ 1 mới + 1 đã có + 1 chờ không được báo đã nhận đủ 3 |
| Từ trạng thái bao đến bưu cục suy ra giao xong hoặc đã thu COD | Bỏ qua lần giao, bằng chứng người nhận và bảng kê tiền; làm sai công nợ và báo cáo hoàn tất đơn | Giữ mốc trung chuyển riêng; chỉ xác nhận giao theo kiện/lần giao có bằng chứng và ghi nhận tiền theo chứng từ thu, nộp, đối soát tương ứng |

## Bài thực hành

Bốn bài dưới đây là các ca giả định độc lập, không cộng dồn kết quả giữa các bài. Tất cả áp dụng cho hàng hóa thông thường; chỉ bổ sung giả định nếu nêu rõ trong bài làm.

### Bài 1. Lập kết quả tiếp nhận cơ bản

**Đầu vào:** `B-11/P-01`, bản kê `M-11` phiên bản 1 chốt đúng hai kiện `C-11`, `C-12`; niêm phong khớp, đúng kho B và lượt `L-11`. Lần quét `S-11` là xác nhận tiếp nhận hợp lệ, không phải tra cứu. Cả hai kiện đủ điều kiện, chưa có tiếp nhận cho lượt này. Không có lần giao cho người nhận hay chứng từ thu tiền.

**Yêu cầu đầu ra:** Lập bảng kết quả hai kiện và tổng mới/đã có/chờ/từ chối; ghi kết luận về phạm vi tiếp nhận. Viết một câu nêu kết quả này có cho phép kết luận giao thành công hoặc đã thu COD hay không và vì sao.

### Bài 2. Gửi lại và quét mới cho cùng nghiệp vụ

**Đầu vào:** `B-21/P-03`, bản kê `M-21` phiên bản 2 có `C-21`, `C-22`, cùng lượt tiếp nhận `L-21`. Bao, bằng chứng và ngữ cảnh đều hợp lệ. Trước 10:00, `C-21` đã tiếp nhận trực tiếp hợp lệ trong chính lượt này; `C-22` chưa có tiếp nhận và đủ điều kiện. Máy chủ lần lượt nhận:

| Mốc nhận | Thông điệp |
|---|---|
| 10:00 | `S-21`, lần đầu xác nhận tiếp nhận qua bao |
| 10:02 | Gửi lại `S-21`, toàn bộ nội dung giữ nguyên |
| 10:03 | `S-22`, nhân viên vô tình bấm quét mới cho cùng phiên bao, bản kê và lượt tiếp nhận |

**Yêu cầu đầu ra:** Với mỗi thông điệp, ghi số tác động tiếp nhận mới phát sinh và tổng kiện đã xác nhận của `L-21` sau xử lý. Nêu hai kiểm tra chống trùng cần có và cách trình bày phản hồi để không cộng lại số mới của lần xử lý trước.

### Bài 3. Đồng bộ sau mở bao và sau sự kiện tiếp theo

**Đầu vào:** Bản kê `M-31` phiên bản 4 của `B-31/P-02` chốt lúc 11:00, chỉ có `C-31`, `C-32`. `S-31` xác nhận tiếp nhận lúc 11:10 cho lượt `L-31`, khi bao và niêm phong hợp lệ, cả hai kiện đủ điều kiện và chưa có tiếp nhận lượt này. Lúc 11:20, bao được mở có nhật ký, `C-32` rút ra và `C-33` thêm vào, tạo phiên bản 5. Lúc 11:50, `C-31` có sự kiện xuất chặng tiếp theo đã được xác minh bằng chứng từ, dù mốc tiếp nhận trước đó chưa đồng bộ. Đến 12:00 máy chủ mới nhận `S-31`; chứng từ xác minh được lần quét xảy ra trước khi mở bao.

**Yêu cầu đầu ra:** Xác định tập mã phải đánh giá, số tiếp nhận lịch sử mới, ảnh hưởng tới `C-33`, trạng thái hiện tại của `C-31` và quan hệ bao hiện tại của `C-32`. Sau đó xét riêng nhánh thay thế: không có bằng chứng tin cậy về thời điểm `S-31` so với mở bao. Nêu quyết định xử lý và dữ liệu cần kiểm tra thêm ở nhánh này.

### Bài 4. So sánh hai chính sách và viết tiêu chí nghiệm thu

**Đầu vào:** `B-41/P-01`, bản kê `M-41` phiên bản 1 có bốn kiện trên lượt `L-41`. Các điều kiện chung của bao đều đạt. `C-41` đã tiếp nhận hợp lệ trong lượt này; `C-42` và `C-44` đủ điều kiện nhưng chưa được tiếp nhận; `C-43` có xung đột trạng thái cần đối soát. `S-41` chưa xử lý. Không có bằng chứng giao người nhận hoặc thu tiền; bản kê có kiện thuộc dịch vụ COD.

**Yêu cầu đầu ra:** Đánh giá hai phương án độc lập từ cùng đầu vào, không thực hiện nối tiếp: (a) cho phép từng phần, (b) yêu cầu toàn phần khi có kiện chưa đủ điều kiện. Với mỗi phương án, nêu tác động mới, tiếp nhận có sẵn phải giữ, số kiện được xác nhận và việc cần xử lý tiếp. Viết ba tiêu chí Cho trước–Khi–Thì kiểm tra kết quả từng phần, gửi lại không tăng tác động và không suy ra giao hàng/COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Kiện | Kết quả | Tác động mới |
|---|---|---|
| `C-11` | Áp dụng tiếp nhận qua bao cho `L-11` | 1 |
| `C-12` | Áp dụng tiếp nhận qua bao cho `L-11` | 1 |

Tổng: 2 mới + 0 đã có + 0 chờ + 0 từ chối = 2 kiện; xác nhận đủ 2/2 kiện ở mốc tiếp nhận kho B. Mỗi sự kiện phải liên kết `S-11`, phiên bao, bản kê và lượt bàn giao. Chưa thể kết luận giao thành công hoặc đã thu COD vì chưa có lần giao, bằng chứng giao và chứng từ tiền; mốc kho không thay những bằng chứng đó.

### Bài 2

| Thông điệp | Tác động tiếp nhận mới phát sinh | Tổng kiện được xác nhận sau xử lý |
|---|---|---|
| `S-21` lần đầu | 1, chỉ cho `C-22` | 2/2, gồm tiếp nhận trực tiếp trước đó của `C-21` |
| Gửi lại `S-21` | 0 | 2/2 |
| `S-22` | 0 | 2/2 |

Kiểm tra mã nguồn nhận biết bản gửi lại `S-21`; kiểm tra kiện + nghiệp vụ tiếp nhận + lượt `L-21` nhận biết tác động đã có ngay cả khi nguồn đổi thành `S-22`. Phản hồi gửi lại có thể hiển thị phiếu gốc với “1 áp dụng mới tại lần xử lý đầu”, nhưng phải tách rõ “0 phát sinh thêm lần này”. Không cộng phiếu trả lại vào tổng vận hành. `S-22` được lưu như quan sát bổ sung nếu quy trình yêu cầu, không tạo tiếp nhận thứ hai cho hai kiện.

### Bài 3

Đánh giá đúng tập `C-31`, `C-32` của `M-31` phiên bản 4; tạo hai mốc tiếp nhận lịch sử lúc 11:10, có tham chiếu bằng chứng xác minh và `S-31`. `C-33` không nhận sự kiện từ lần quét này vì được thêm sau. `C-31` vẫn giữ trạng thái xuất chặng tiếp theo lúc 11:50; `C-32` vẫn được rút khỏi bao từ 11:20, không bị gán trở lại bao chỉ vì bổ sung lịch sử tiếp nhận. Cách xử lý này tách thời điểm nghiệp vụ khỏi thứ tự đồng bộ.

Ở nhánh thay thế không xác minh được thời điểm, lưu lần quét và giữ chờ đối soát, chưa tạo tiếp nhận qua bao mới cho cả tập. Cần kiểm tra nhật ký đóng/mở, các phiên bản bản kê, chứng từ bàn giao và căn cứ thời điểm của thiết bị với người phụ trách. Không dùng riêng giờ thiết bị hoặc phiên bản 5 để tự giải quyết mâu thuẫn; các sự kiện hợp lệ đã tồn tại vẫn được giữ.

### Bài 4

| Chính sách độc lập | Tác động mới | Tiếp nhận có sẵn | Kết quả và việc tiếp theo |
|---|---|---|---|
| Từng phần | 2: `C-42`, `C-44` | Giữ `C-41` | Xác nhận 3/4; `C-43` chờ đối soát. Phiếu ghi 2 mới + 1 đã có + 1 chờ + 0 từ chối; chỉ rõ người phụ trách ngoại lệ |
| Toàn phần | 0 | Vẫn giữ `C-41` | Chưa chấp nhận phần mới của nhóm; chỉ có 1/4 được xác nhận từ trước. `C-42`, `C-43`, `C-44` chờ xử lý lượt này, trong đó `C-43` là lý do chặn, hai kiện còn lại chờ vì chính sách toàn phần |

Không xóa tiếp nhận cũ của `C-41` để làm nhóm trông đồng nhất. Khi xử lý lại theo toàn phần, phải giải quyết xung đột và kiểm tra lại điều kiện, không mặc định ba kiện còn lại tự được nhận.

Ba tiêu chí có thể viết:

1. **Cho trước** đầu vào trên và chính sách từng phần, **khi** xử lý `S-41` lần đầu, **thì** tạo đúng hai tiếp nhận mới của `C-42`, `C-44`, giữ `C-41` đã có, `C-43` chờ; màn hình bao và lịch sử kiện cùng thể hiện 3/4 đã xác nhận.
2. **Cho trước** kết quả từng phần đã lưu và chưa có quyết định đối soát mới, **khi** gửi lại `S-41` cùng nội dung, **thì** không thêm tiếp nhận, không tăng tổng 3/4 và giữ tham chiếu bản kê phiên bản 1 cùng lý do chờ.
3. **Cho trước** chỉ có bằng chứng tiếp nhận bao ở kho, **khi** ghi nhận kết quả lượt này cho kiện COD, **thì** không sinh kết quả giao thành công, chứng từ đã thu hoặc thay đổi số tiền đã nộp/đối soát; các mốc đó cần căn cứ riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã bao vật lý không đủ xác định tập kiện để suy ra sự kiện?
2. Quét ở cổng kho khác xác nhận tiếp nhận trách nhiệm ở điểm nào? Hai mốc này có thay được bằng chứng giao người nhận không?
3. Vì sao phải kiểm tra cả mã lần quét nguồn lẫn tác động theo kiện và lượt bàn giao?
4. Bản kê có đủ số dòng như dự kiến nhưng có hai dòng trùng mã kiện. Có thể dùng tổng dòng đó để xác nhận nhận đủ không, và cần sửa ở bước nào?
5. Bao sai niêm phong khác một kiện bị giữ xử lý về phạm vi dừng áp dụng thế nào?
6. Khi quét trực tiếp và quét bao cùng nói về một kiện nhưng khác địa điểm, vì sao không được tự gộp thành một tiếp nhận hợp lệ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Bao được tái sử dụng và có thể đổi thành phần giữa các lần mở. Cần phiên đóng bao, bản kê đã chốt và hiệu lực theo thời điểm; chỉ mã vật lý có thể đưa kiện của chu kỳ khác vào lần bàn giao.
2. Quan sát cổng chỉ chứng minh bao được nhìn thấy tại điểm đó; tiếp nhận trách nhiệm cần xác nhận của đúng bên nhận cùng điều kiện/chứng từ theo quy trình. Cả hai vẫn là mốc trung chuyển, chưa chứng minh người nhận cuối nhận hàng hoặc số tiền thực thu.
3. Mã nguồn nhận biết cùng thông điệp được gửi lại; kiểm tra tác động nghiệp vụ nhận biết lần bấm mới hoặc quét trực tiếp xen quét bao cho cùng lượt. Chỉ dùng một mức sẽ đếm lặp hoặc chặn nhầm sự kiện hợp lệ ở chặng khác.
4. Không. Tổng dòng khác số kiện duy nhất; cần phát hiện mã lặp trước khi chốt bản kê, đối chiếu tập mã thực tế và sửa có lịch sử. Nếu đã chốt hoặc dùng bàn giao thì giữ dấu vết phiên cũ và đối soát, không âm thầm xóa dòng để làm tổng đẹp.
5. Niêm phong sai làm mất độ tin cậy chung của thành phần nên dừng suy ra mới cho cả tập. Lỗi trạng thái riêng một kiện chỉ có thể giữ riêng kiện đó khi các điều kiện chung đạt và chính sách từng phần được phê duyệt; toàn phần thì chặn phần mới của nhóm.
6. Cùng mã kiện chưa chứng minh hai quan sát thuộc cùng lượt hoặc cùng ngữ cảnh thực tế. Phải kiểm tra chặng, thời điểm, phiên bao và chứng từ; nếu mâu thuẫn còn tồn tại thì giữ ngoại lệ thay vì tạo tiếp nhận hai nơi hoặc ghi đè bằng chứng trước.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt trên giao diện và nhật ký giữa tra cứu, quan sát cổng và xác nhận tiếp nhận có chuyển trách nhiệm.
- [ ] Mỗi lần suy ra truy được mã nguồn, phiên bao, bản kê cố định, lượt bàn giao và bằng chứng đã dùng.
- [ ] Bản kê chốt chứa mã kiện duy nhất; dữ liệu thêm/rút/mở bao được lưu lịch sử, không sửa ngầm phiên cũ.
- [ ] Kiểm tra niêm phong, địa điểm và bên giao/nhận trước khi xét từng kiện; lỗi chung không lọt sang xử lý từng phần.
- [ ] Kiểm thử được cả toàn phần và từng phần; giữ nguyên tiếp nhận hợp lệ có sẵn khi chặn phần mới của nhóm.
- [ ] Gửi lại cùng mã và nội dung không thêm tác động; cùng mã khác nội dung tạo xung đột để kiểm tra, không ghi đè.
- [ ] Quét mới hoặc quét trực tiếp xen quét bao cho cùng nghiệp vụ không tăng số kiện đã nhận, nhưng vẫn truy được các quan sát.
- [ ] Đồng bộ sau mở bao dùng được bản kê lịch sử khi đủ chứng cứ; thiếu căn cứ thời điểm phải giữ chờ, không chọn bản mới nhất.
- [ ] Bổ sung sự kiện đến muộn không kéo lùi trạng thái hiện tại hoặc tái gán kiện vào vật chứa đã rời.
- [ ] Tổng mới + đã có + chờ + từ chối khớp tập kiện duy nhất; báo riêng số đã xác nhận và số phát sinh thêm, không cộng lại phiếu gửi lại.
- [ ] Mỗi ngoại lệ có lý do, bằng chứng cần bổ sung và người phụ trách; xử lý bổ sung có quyết định và dấu vết thay vì sửa lịch sử thành nhận đủ từ đầu.
- [ ] Quét bao không tự sinh kết quả giao thành công, thu/nộp COD hoặc hoàn tất đơn; có ca kiểm thử đối chiếu lịch sử kiện, màn hình bao và chứng từ liên quan.

## Tài liệu tham khảo

Các tài liệu GS1 giúp đối chiếu định danh, quan hệ vật chứa và ngữ nghĩa sự kiện. Chính sách niêm phong, chuyển trách nhiệm và tiếp nhận toàn phần/từng phần trong bài vẫn là quy tắc nghiệp vụ minh họa, không mặc định do GS1 quy định.

1. [GS1 EPCIS — Electronic Product Code Information Services](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện truy xuất, thời điểm xảy ra/ghi nhận, điểm đọc và quan hệ gộp/tách đối tượng; dùng để phân biệt bằng chứng sự kiện với nhãn trạng thái hiện tại.
2. [GS1 Core Business Vocabulary (CBV), tra cứu trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra cứu từ vựng bước nghiệp vụ và trạng thái sử dụng cùng EPCIS; hỗ trợ thống nhất ý nghĩa nhận, xuất và quan sát, tránh suy diễn mọi lần đọc mã thành cùng một nghiệp vụ.
3. [GS1 Logistic Label Guideline, tra cứu trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra cứu nhãn đơn vị logistics và vai trò mã SSCC khi nối đơn vị vật lý với thông tin điện tử; đối chiếu việc nhận diện vật chứa, không coi nhãn là bằng chứng đã kiểm đếm đủ kiện bên trong.
