# Bàn giao hàng quá hạn lưu từ điểm nhận sang luồng xử lý tiếp theo

> **Trọng tâm bài học:** Đặc tả việc chuyển kiện quá hạn từ điểm nhận sang đích xử lý tiếp theo bằng danh sách thực giao, bằng chứng hai đầu và trách nhiệm theo từng kiện. **Nguyên tắc cốt lõi:** Hết hạn lưu chỉ tạo điều kiện xem xét xử lý, không chứng minh đã bàn giao, đã hoàn hàng hay đã thu COD; mọi chuyển trạng thái phải dựa trên sự kiện hợp lệ và vẫn giữ dấu vết ngoại lệ.

## Mục tiêu học tập

- Phân biệt điều kiện quá hạn, quyết định xử lý, bàn giao thực tế và kiểm nhận tại đích trên hồ sơ của từng kiện.
- Thiết kế quy tắc chọn kiện, kiểm tra lại hạn hiệu lực và chặn xung đột giữa khách nhận hàng với xuất sang luồng khác.
- Lập bảng kê thực giao một phần, xác định bên giữ hàng và đối soát tập mã kiện giữa nguồn với đích.
- Xử lý quét trùng, bản tin sai thứ tự và bàn giao ngoại tuyến mà không tạo thêm kiện hoặc làm lùi trạng thái hợp lệ.
- Viết tiêu chí nghiệm thu tách kết quả giao hàng, chuyển trách nhiệm và đối soát COD, kể cả khi một đơn chỉ được giao một phần.

## 1. Quá hạn lưu là điều kiện xử lý, không phải bằng chứng đã hoàn hàng

Tại điểm nhận, kiện hàng được giữ để người nhận đến lấy trong khoảng thời gian đã thông báo. Khi hết khoảng thời gian này mà chưa có giao nhận hợp lệ, kiện có thể đủ điều kiện chuyển sang một luồng khác: đưa về kho xử lý, chuyển hoàn, chuyển sang điểm nhận khác hoặc giao lại theo một phương án được phê duyệt. Việc chọn luồng phụ thuộc chính sách dịch vụ và chỉ dẫn hợp lệ cho chính kiện đó; không được mặc định mọi kiện quá hạn đều phải hoàn ngay.

Bài toán nghiệp vụ không chỉ là lọc danh sách “đã quá ngày”. Điểm nhận phải xác định được **kiện nào được phép rời điểm, đi đâu, ai đang chịu trách nhiệm và bằng chứng nào xác nhận việc chuyển giao**. Kho hoặc đơn vị tiếp nhận phải biết mình thực sự nhận được gì, còn thiếu gì và phải xử lý tiếp ra sao.

Cần tách bốn sự kiện:

1. Hết hạn lưu theo chính sách đang áp dụng.
2. Có quyết định xử lý tiếp và phê duyệt cần thiết.
3. Bàn giao thực tế cho người vận chuyển hoặc đơn vị nhận trách nhiệm.
4. Nơi đến kiểm nhận và thực hiện luồng tiếp theo.

Chỉ sự kiện thứ nhất không đủ để ghi “đã rời điểm”. Sự kiện thứ ba cũng không chứng minh hàng đã đến kho hoàn, càng không chứng minh người gửi đã nhận lại hàng.

### 1.1. Đối tượng phải phân biệt

| Đối tượng | Ý nghĩa trong bài toán | Sai sót cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh, có thể được thực hiện bằng nhiều kiện | Một kiện quá hạn không làm mọi kiện của đơn hàng cùng quá hạn |
| Kiện hàng | Đơn vị hàng vật lý được nhận diện và kiểm đếm tại điểm | Dùng số đơn thay mã kiện khiến bàn giao thiếu hoặc nhầm kiện |
| Vận đơn | Thông tin dịch vụ vận chuyển và theo dõi theo mô hình của doanh nghiệp | Suy rằng một mã vận đơn luôn tương ứng đúng một kiện |
| Lần giao/lần nhận | Một lần thực hiện cụ thể với thời gian, người thực hiện, kết quả và bằng chứng riêng | Ghi việc chuyển về kho như một lần giao thành công cho khách |
| Bảng kê bàn giao | Danh sách kiện, tuyến và bên tham gia của một đợt bàn giao | Lấy việc tạo bảng kê làm bằng chứng đã giao toàn bộ hàng |
| Túi/lồng/bao gom | Đơn vị chứa nhiều kiện trong một chặng | Quét một túi nhưng không biết danh sách kiện bên trong tại lúc niêm phong |

Điểm nhận đang giữ hàng có thể là quầy của đối tác hoặc điểm do đơn vị vận chuyển quản lý. Tên đơn vị không quyết định việc chuyển trách nhiệm. Cần mô tả ranh giới bàn giao đã thỏa thuận, ví dụ khi hai bên xác nhận kiểm đếm, tình trạng kiện và bảng kê. Không tự suy ra trách nhiệm pháp lý chỉ từ một lần quét mã.

### 1.2. Kết quả nghiệp vụ cần đạt

- Không thất thoát kiện trong khoảng giữa “loại khỏi hàng chờ khách lấy” và “được nơi đến xác nhận”.
- Không cho khách nhận cùng một kiện sau khi kiện đã được bàn giao sang luồng khác.
- Không tạo thêm lần thu COD hoặc ghi nhận đã thu chỉ vì kiện được chuyển đi.
- Chênh lệch số lượng, tình trạng hoặc tiền được giữ thành ngoại lệ có người xử lý, không bị xóa khi đóng bảng kê.
- Có thể dựng lại chuỗi lưu giữ và bàn giao từ nhật ký quét mã, bảng kê, bằng chứng nhận và hồ sơ đối soát.

## 2. Xác định đúng kiện quá hạn và đủ điều kiện xuất khỏi điểm

### 2.1. Mốc bắt đầu lưu và thời điểm hết hạn

Phải xác định rõ thời gian nào được dùng để tính hạn. Một chính sách minh họa có thể bắt đầu tính từ lúc điểm nhận xác nhận đã nhận đúng kiện và kiện sẵn sàng để khách lấy. Đây không nhất thiết là lúc xe đến cổng, lúc kiện được quét tại kho nguồn hoặc lúc hệ thống lần đầu nhận dữ liệu.

Hồ sơ hạn lưu của từng kiện nên có:

| Dữ liệu | Câu hỏi cần trả lời |
|---|---|
| Thời điểm bắt đầu lưu | Kiện thực sự ở điểm và đủ điều kiện giao cho người nhận từ khi nào? |
| Chính sách và phiên bản | Dịch vụ, điểm nhận và loại khách hàng áp dụng quy tắc nào? |
| Hạn gốc | Theo quy tắc ban đầu thì khi nào hết thời gian lưu? |
| Hạn hiệu lực hiện tại | Có gia hạn hoặc điều chỉnh được phê duyệt không? |
| Múi giờ, lịch phục vụ | Tính theo giờ liên tục, ngày lịch hay ngày làm việc của điểm? |
| Trạng thái thông báo | Khách đã được thông báo bằng cách nào, khi nào; thông báo thất bại có ảnh hưởng hạn không? |
| Tạm giữ xử lý | Có lệnh giữ do khiếu nại, sai dữ liệu hoặc kiểm tra tình trạng không? |
| Lịch sử thay đổi | Ai thay hạn, căn cứ nào, trước và sau thay đổi là gì? |

Không dùng một công thức chung cho mọi dịch vụ. Nếu tính theo ngày làm việc, phải xác định ngày nghỉ, giờ đóng cửa và cách xử lý ngày bắt đầu không đủ ngày. Nếu hợp đồng yêu cầu thông báo thành công trước khi bắt đầu tính hạn, thất bại thông báo phải được xử lý theo điều kiện đó. Nếu không có điều kiện này thì cũng không được tự gia hạn vô thời hạn chỉ vì thiếu xác nhận khách đã đọc tin.

Trong bài này, các ví dụ dùng thời gian và chính sách giả định để minh họa, không đại diện cho hạn lưu bắt buộc của một doanh nghiệp.

### 2.2. Tách quá hạn với đủ điều kiện bàn giao

Một quy tắc minh họa:

```text
Đã quá hạn lưu khi:
    thời điểm đánh giá >= hạn lưu hiệu lực
    và kiện chưa được giao hợp lệ cho người nhận.

Đủ điều kiện đưa vào kế hoạch chuyển đi khi:
    đã quá hạn lưu
    và điểm vẫn đang chịu trách nhiệm giữ kiện
    và không có tạm giữ đang hiệu lực
    và có phương án xử lý tiếp hợp lệ.

Được phép bàn giao thực tế khi:
    còn đủ điều kiện tại thời điểm bàn giao
    và tìm thấy đúng kiện vật lý
    và tuyến/đích/người nhận trách nhiệm hợp lệ
    và kết quả kiểm tra kiện đáp ứng quy tắc của luồng đã chọn.
```

Doanh nghiệp phải chốt phép so sánh tại đúng thời điểm biên. Với quy tắc `>=` ở trên, hạn 18:00 nghĩa là đánh giá lúc 18:00 đã quá hạn. Không để màn hình điểm nhận dùng “sau 18:00” còn tác vụ lập danh sách dùng “từ 18:00”.

Một kiện bị thất lạc tại kệ có thể quá hạn nhưng không thể bàn giao. Nó cần được kiểm tìm và ghi nhận chênh lệch. Một kiện bị rách có thể cần luồng kiểm tra trước khi chuyển tiếp; không được đưa vào bảng kê thường rồi che mất tình trạng thực tế.

### 2.3. Quyết định luồng xử lý tiếp

| Điều kiện đã xác minh | Luồng có thể áp dụng | Kiểm soát bắt buộc |
|---|---|---|
| Chưa nhận, quá hạn, chính sách yêu cầu xử lý hoàn | Về kho xử lý hoàn được chỉ định | Chỉ dẫn hoàn hợp lệ và địa chỉ kho đích; chưa ghi “người gửi đã nhận” |
| Có yêu cầu gia hạn còn hiệu lực | Tiếp tục lưu | Cập nhật hạn có lịch sử; loại khỏi bảng kê nháp nếu đã lên kế hoạch |
| Có yêu cầu đổi điểm/giao lại được chấp thuận | Chuyển điểm hoặc sang luồng giao lại | Kiểm tra vùng phục vụ, chỉ dẫn mới và trách nhiệm ở chặng tiếp |
| Có tranh chấp giao nhận, sai mã hoặc nghi chênh lệch nội dung | Tạm giữ ngoại lệ | Có người phụ trách và thời điểm xem xét; không xuất như kiện thông thường |
| Kiện đã được khách nhận hợp lệ | Kết thúc lưu tại điểm | Chặn xuất; liên kết bằng chứng giao cho người nhận |
| Kiện thiếu vật lý dù hồ sơ còn tại điểm | Kiểm tìm và xử lý thiếu | Không xác nhận đã bàn giao; giữ dấu vết lần kiểm kê gần nhất |

Đây là bảng định hướng để đặc tả chính sách, không phải quyền tự chọn luồng cho nhân viên. Những hành động như tiêu hủy, thanh lý hoặc chuyển hàng cho bên không nằm trong phương án được duyệt không thuộc việc bàn giao hàng quá hạn thông thường.

## 3. Mô hình trạng thái và trách nhiệm bàn giao

### 3.1. Không gom mọi ý nghĩa vào một trạng thái

Nên phân biệt ít nhất các chiều sau:

| Chiều theo dõi | Giá trị minh họa |
|---|---|
| Thời hạn lưu | Còn hạn, quá hạn, đang gia hạn chờ duyệt |
| Điều kiện xử lý | Không bị giữ, đang tạm giữ ngoại lệ |
| Lưu giữ/trách nhiệm vận hành | Điểm nhận, đơn vị trung chuyển, kho đích |
| Vị trí được xác nhận gần nhất | Kệ tại điểm, khu chờ xuất, xe/tuyến, khu nhận kho đích |
| Tiến trình luồng tiếp theo | Chưa lập kế hoạch, chờ bàn giao, đang chuyển, đã tiếp nhận, đang xử lý chênh lệch |
| Giao cho khách và COD | Chưa giao/đã giao một phần/đã giao đủ; tiền dự kiến/đã thu thực tế/đã nộp đối soát |

“Quá hạn” có thể cùng tồn tại với “đang tạm giữ” hoặc “chờ kiểm tìm”. “Đã chuyển khỏi điểm” không đồng nghĩa “đã hoàn tất hoàn”. Nếu hệ thống chỉ có một trạng thái tổng hợp, BA vẫn phải định nghĩa rõ các điều kiện và bằng chứng phía sau để không làm mất sự phân biệt này.

### 3.2. Chuyển trạng thái có căn cứ

| Chuyển đổi | Sự kiện/căn cứ | Không được dùng thay thế |
|---|---|---|
| Đang lưu → quá hạn | Đánh giá thời gian theo hạn hiệu lực | Không dùng một lượt xe chưa đến |
| Quá hạn → chờ bàn giao | Quyết định xử lý và bảng kê hợp lệ | Không coi là hàng đã rời điểm |
| Chờ bàn giao → đang chuyển | Xác nhận bàn giao thực tế theo ranh giới trách nhiệm đã thỏa thuận | Không chỉ dựa vào việc in nhãn hoặc tạo bảng kê |
| Đang chuyển → đã tiếp nhận tại đích | Kiểm nhận của nơi đến theo từng kiện hoặc cơ chế bao gom đã được quy định | Không dùng giờ xe dự kiến đến |
| Chờ bàn giao → tiếp tục lưu | Gia hạn/đổi quyết định được duyệt trước bàn giao, có điều chỉnh bảng kê | Không xóa lịch sử quá hạn |
| Đang chuyển → ngoại lệ chặng | Thiếu, sai đích, hỏng hoặc bằng chứng không khớp | Không tự lùi về “đang lưu ở điểm” |

Trách nhiệm đối với kiện thiếu sau bàn giao phải được xác định bằng chuỗi sự kiện và quy tắc bàn giao, không phải bằng người bấm nút xử lý ngoại lệ cuối cùng. Khi có tranh chấp, giữ cả xác nhận phía gửi và phía nhận; kết quả điều tra có thể bổ sung kết luận nhưng không được sửa bằng chứng gốc thành một câu chuyện khác.

Sơ đồ dưới đây biểu diễn các quyết định vận hành, không phải một trạng thái tổng hợp duy nhất. Nhánh giao cho khách chỉ được mở nếu chính sách nhận muộn cho phép và thao tác xuất chưa chuyển trách nhiệm.

```mermaid
flowchart TD
    A["Kiện còn do điểm giữ"] --> B{"Đã quá hạn hiệu lực?"}
    B -->|Chưa| C["Tiếp tục lưu theo hạn"]
    B -->|Rồi| D{"Có chặn hoặc thiếu chỉ dẫn?"}
    D -->|Có| E["Giữ tại điểm và giao người xử lý"]
    D -->|Không| F["Gom hàng và lập bảng kê nháp"]
    F --> G{"Kiểm tra lại ngay trước bàn giao"}
    G -->|Gia hạn hoặc tạm giữ| E
    G -->|Khách nhận hợp lệ trước xuất| H["Loại khỏi bảng kê rồi giao khách"]
    G -->|Thiếu kiện vật lý| I["Mở ngoại lệ kiểm tìm tại điểm"]
    G -->|Đủ điều kiện và có mặt| J["Hai bên chốt tập kiện thực giao"]
    J --> K["Đang chuyển theo chặng đã xác nhận"]
    K --> L{"Đích kiểm nhận khớp từng mã?"}
    L -->|Khớp| M["Tiếp nhận vào luồng xử lý đã duyệt"]
    L -->|Thiếu hoặc sai khác| N["Mở ngoại lệ chặng và giữ bằng chứng hai đầu"]
```

### 3.3. Các bên cần có trách nhiệm rõ ràng

- **Điểm nhận:** kiểm đếm hàng thực có, bảo quản, kiểm tra yêu cầu khách đến lấy và tạo bằng chứng xuất đúng kiện.
- **Điều phối hoặc chủ luồng:** xác định đích đến, tuyến nhận hàng, chỉ dẫn xử lý và thay đổi kế hoạch trong phạm vi được phân quyền.
- **Người nhận bàn giao/trung chuyển:** kiểm đếm, xác nhận hoặc từ chối có lý do, bảo quản hàng trong chặng và cung cấp bằng chứng giao tiếp.
- **Kho/điểm đến:** kiểm nhận thực tế, phân loại chênh lệch và đưa hàng vào đúng luồng tiếp theo.
- **Bộ phận đối soát:** kiểm tra COD đã thu, tiền đã nộp, điều chỉnh hợp lệ và các khoản đang tranh chấp.
- **Người xử lý ngoại lệ:** có tên hoặc nhóm nhận việc, thời hạn phản hồi và quyền kết luận cụ thể. “Đang xử lý” không có người nhận việc là một khoảng trống vận hành.

## 4. Luồng bàn giao từ phát hiện quá hạn đến kiểm nhận

### Bước 1. Lập danh sách ứng viên

Đánh giá từng kiện còn do điểm giữ theo hạn hiệu lực và thời điểm đánh giá. Danh sách cần kèm mã kiện, vận đơn liên quan, vị trí kệ, hạn lưu, trạng thái khách nhận, lý do quá hạn và các chặn xử lý.

Đây là danh sách ứng viên, chưa phải bảng kê xuất. Nếu kiện chưa đồng bộ được trạng thái giao cho khách, danh sách có thể sai. Vì vậy phải có bước kiểm tra lại ngay trước khi chốt bàn giao.

### Bước 2. Rà soát chặn và chốt phương án

Kiểm tra yêu cầu gia hạn, đổi điểm, giao lại, khiếu nại, tạm giữ, tình trạng tiền và chỉ dẫn riêng. Chốt kho hoặc điểm đến cụ thể, không chỉ ghi “hoàn”. Trường hợp chưa có đích hợp lệ phải ở hàng chờ quyết định, không giao xe để “về kho rồi tính”.

Nếu cần phê duyệt, lưu người phê duyệt và phạm vi: phê duyệt đổi hạn không mặc nhiên phê duyệt đổi điểm; phê duyệt tuyến không mặc nhiên cho phép bỏ qua kiểm đếm.

### Bước 3. Gom hàng và lập bảng kê nháp

Nhân viên lấy hàng theo vị trí rồi quét từng mã kiện. So sánh mã quét với danh sách được phép xuất. Với từng kiện, ghi nhận tình trạng bao bì, nhãn và các dấu hiệu bất thường có ảnh hưởng đến tiếp nhận.

Bảng kê nháp có thể thay đổi, nhưng mỗi lần thay phải nhận biết được phiên bản. Nếu dùng bao gom, liên kết danh sách kiện với mã bao và dấu niêm phong; khi thay kiện bên trong phải mở lại quy trình chốt nội dung và niêm phong theo quy định. Không dùng danh sách thành phần cũ cho bao đã thay nội dung.

### Bước 4. Kiểm tra lần cuối và xác nhận bàn giao

Trước khi xác nhận, kiểm tra lại:

- Kiện chưa được khách nhận trong thời gian chuẩn bị.
- Chưa có gia hạn, tạm giữ hoặc thay đổi luồng có hiệu lực.
- Không đang thuộc một bảng kê đã bàn giao khác.
- Người đến nhận, tuyến và nơi đến đúng với kế hoạch.
- Kiện có mặt thực tế, số lượng và tình trạng được bên nhận xác nhận.

Đóng băng danh sách thực giao tại thời điểm bàn giao. Bằng chứng tối thiểu cần liên kết được bên giao, bên nhận, thời điểm, địa điểm, danh sách kiện thực giao, ngoại lệ và cách xác nhận đã thỏa thuận. Ảnh hoặc chữ ký không có liên kết đến bảng kê và phiên bản danh sách có giá trị đối soát rất hạn chế.

Có thể có bàn giao một phần. Khi đó phải chốt rõ kiện nào thực giao, kiện nào ở lại và lý do. Không được đánh dấu toàn bộ danh sách kế hoạch là “đã bàn giao” chỉ vì đã xác nhận đầu bảng kê.

### Bước 5. Theo dõi chặng và kiểm nhận tại đích

Nơi đến đối chiếu hàng thực nhận với danh sách đã bàn giao, không chỉ với danh sách kế hoạch ban đầu. Các kết quả cần phân biệt:

- Nhận đủ và tình trạng phù hợp.
- Nhận thiếu so với hàng đã bàn giao.
- Nhận thừa hoặc ngoài bảng kê.
- Nhận đúng mã nhưng tình trạng khác với lúc bàn giao.
- Nhận sai đích hoặc không đủ chỉ dẫn để đi tiếp.

Một bảng kê có thể đã hoàn thành công việc xuất tại điểm nhưng vẫn còn chênh lệch ở chặng. Nếu doanh nghiệp dùng trạng thái “đóng”, cần làm rõ đóng khâu nào và có còn hồ sơ đối soát mở không. Không đóng mất trách nhiệm chỉ để đạt chỉ tiêu kết thúc bảng kê.

### Bước 6. Đối soát và đưa vào luồng tiếp theo

Xác nhận hàng đã vào kho xử lý hoàn, tuyến giao lại hoặc điểm nhận mới. Mỗi đích có bằng chứng và điều kiện tiếp nhận riêng. Kết thúc khâu chuyển khỏi điểm chỉ khi các kiện đã có kết quả rõ ràng: đã nhận tại đích hoặc ngoại lệ được giao người chịu trách nhiệm xử lý theo quy trình.

Với kiện thiếu hoặc hỏng, lưu liên kết từ kết quả kiểm nhận về lần bàn giao nguồn và các chặng trung gian. Không lập một kiện mới để thay thế lịch sử của kiện cũ.

## 5. Dữ liệu và bằng chứng để kiểm soát luồng

### 5.1. Hồ sơ theo kiện và bảng kê

| Nhóm | Nội dung nghiệp vụ cần có |
|---|---|
| Nhận diện | Mã kiện duy nhất; mã vận đơn và đơn hàng liên quan; mã điểm nguồn |
| Hạn lưu | Mốc bắt đầu, hạn gốc, hạn hiện tại, phiên bản chính sách, lịch sử gia hạn |
| Quyết định | Lý do chuyển, luồng được chọn, đích đến, căn cứ và người duyệt nếu cần |
| Bảng kê | Mã, phiên bản, tuyến, bên giao/nhận; danh sách dự kiến và danh sách thực giao |
| Kiểm đếm | Mã kiện, thời điểm quét, người quét, vị trí, kết quả khớp/không khớp |
| Tình trạng | Mô tả trước và sau bàn giao; ảnh hoặc biên bản khi cần |
| Trách nhiệm | Bên giữ trước/sau, thời điểm hiệu lực bàn giao và bằng chứng xác nhận |
| Tiếp nhận đích | Kiện thực nhận, người nhận, thời điểm, tình trạng, chênh lệch |
| Ngoại lệ | Loại lỗi, các sự kiện liên quan, người xử lý, thời hạn, kết luận và điều chỉnh |
| Tiền | COD dự kiến, đã thu thực tế, đã nộp, điều chỉnh; liên kết bảng kê tiền riêng |

Nhật ký quét mã cần phân biệt thời điểm phát sinh tại thiết bị và thời điểm hệ thống nhận sự kiện. Ngoài mã kiện, cần có định danh sự kiện hoặc giao dịch để nhận biết gửi lại cùng một sự kiện, mã điểm, người thao tác, thiết bị/nguồn ghi nhận và tham chiếu bảng kê. Các chi tiết này có ý nghĩa vận hành: giải thích được vì sao một bản quét đến muộn hoặc xuất hiện nhiều lần.

### 5.2. Ba loại bằng chứng không thay thế cho nhau

1. **Bằng chứng khách nhận hàng:** phục vụ kết quả giao cho người nhận cuối cùng, gắn với lần nhận cụ thể và phần hàng được giao. Có thể bao gồm xác thực nhận, chữ ký hoặc hình thức được dịch vụ chấp nhận.
2. **Bằng chứng chuyển trách nhiệm giữa các bên vận hành:** thể hiện điểm nhận giao gì cho ai, ở đâu, tình trạng ra sao. Đây không phải bằng chứng khách đã nhận.
3. **Bằng chứng tiền:** bảng kê COD đã thu, phiếu nộp hoặc xác nhận bàn giao tiền, cùng kết quả đối soát. Số COD dự kiến trên kiện không thay thế bằng chứng thu hoặc nộp tiền.

Chỉ thu thập dữ liệu cần cho xác minh; không đưa thông tin xác thực nhận hàng hoặc thông tin cá nhân không cần thiết lên bảng kê in cho mọi bên. Phân quyền tra cứu bằng chứng theo nhiệm vụ xử lý và chính sách lưu trữ của doanh nghiệp.

### 5.3. Đối soát số lượng theo hai ranh giới

Ở thời điểm xuất:

```text
Số kiện dự kiến xuất
= số kiện thực bàn giao + số kiện loại khỏi đợt xuất có lý do.
```

Ở thời điểm kiểm nhận nơi đến:

```text
Số kiện đã bàn giao từ nguồn
= số kiện khớp đã nhận + số kiện còn thiếu so với nguồn.
```

Kiện ngoài bảng kê được thống kê riêng; không dùng hàng thừa để bù cho mã kiện thiếu. Các đẳng thức kiểm đếm chỉ có ý nghĩa khi cùng phạm vi bảng kê/phiên bản và các nhóm không chồng lặp. Cần đối chiếu **tập mã kiện**, không chỉ tổng số: hai đầu đều ghi “10 kiện” vẫn có thể gồm 9 kiện đúng và 1 kiện nhầm.

## 6. Xử lý tình huống dễ làm sai trách nhiệm

### 6.1. Khách đến sau hạn hoặc trong lúc chuẩn bị xuất

Hết hạn không có nghĩa hàng đã biến mất khỏi điểm. Nếu chính sách cho phép khách nhận muộn và kiện vẫn do điểm giữ, có thể phục vụ theo điều kiện hiện hành. Trước khi giao phải kiểm tra luồng xuất:

- Chưa vào bảng kê: xử lý lần nhận của khách theo quy trình và kết thúc lưu.
- Đang trong bảng kê nháp: loại kiện khỏi phiên bản thực giao, xác nhận hủy giữ chỗ xuất rồi mới giao khách.
- Đã xác nhận bàn giao sang bên vận hành khác: không tiếp tục cho nhận bằng hồ sơ cũ tại quầy. Nếu cần lấy lại kiện, thực hiện một bàn giao ngược được ghi nhận rồi mới xử lý phương án mới.

Hai thao tác khách nhận và xuất khỏi điểm không thể cùng thành công đối với cùng kiện. Nếu cùng xảy ra sát nhau, cần có một quyết định hiệu lực duy nhất và hồ sơ ngoại lệ cho thao tác còn lại, thay vì để hai bộ phận tự tin rằng mình đều đã hoàn tất.

### 6.2. Giao một phần rồi chuyển phần còn lại

Giả sử đơn DH-20 gồm K20A và K20B. Khách đã nhận K20A, K20B còn tại điểm và quá hạn. Chỉ K20B được xem xét chuyển đi. Lần nhận K20A giữ nguyên kết quả và bằng chứng; không đổi toàn đơn thành “chưa giao” hoặc “đã hoàn”.

Nếu quy trình cho phép giao một phần nội dung trong một kiện, phải có định danh phần hàng/số lượng còn lại và bằng chứng mở kiện, tái đóng gói phù hợp. Không mặc định một mã kiện nguyên vẹn vẫn mô tả đúng phần hàng sau khi đã rút bớt. Phạm vi bàn giao phải phản ánh đơn vị đang được kiểm đếm thực tế.

### 6.3. Quét trùng

Một kiện có thể bị quét lại do người dùng chưa thấy phản hồi hoặc thiết bị gửi lại dữ liệu. Quy tắc cần phân biệt:

- Cùng định danh sự kiện được gửi lại: chỉ ghi nhận một tác động nghiệp vụ.
- Sự kiện quét mới của cùng kiện trong cùng bước: lưu được dấu vết quét nhưng không cộng thêm kiện hoặc tạo bàn giao mới.
- Cùng kiện được quét ở bước khác hoặc chặng khác hợp lệ: có thể là sự kiện mới cần thiết, không được loại hết chỉ vì trùng mã kiện.
- Quét cùng kiện vào hai bảng kê đang có hiệu lực xuất: phải chặn hoặc đưa vào xử lý xung đột; không để cả hai bảng kê cùng xác nhận bàn giao.

### 6.4. Cập nhật sai thứ tự và mất kết nối

Ví dụ kho đích đã gửi xác nhận nhận kiện, sau đó hệ thống mới nhận bản quét xuất từ điểm do thiết bị vừa nối mạng lại. Cần giữ nguyên hai mốc thời gian của mỗi sự kiện, kiểm tra quan hệ chặng và bằng chứng để nối lại lịch sử. Không dùng nguyên tắc “bản tin đến sau luôn thắng” khiến kiện đang ở kho đích quay lại trạng thái ở điểm.

Khi mất kết nối, phải chốt rõ doanh nghiệp cho phép tiếp tục bàn giao đến đâu. Hai phương án không được trộn lẫn:

- **Không cho bàn giao khi chưa kiểm tra được điều kiện:** hàng tiếp tục được giữ tại điểm, thao tác trên thiết bị chỉ là chuẩn bị.
- **Cho bàn giao ngoại tuyến có kiểm soát:** cần bằng chứng giao nhận được chấp nhận, danh sách đủ nhận diện, người chịu trách nhiệm và quy trình đồng bộ/đối soát sau đó. Nếu thiếu điều kiện kiểm soát thì dừng bàn giao.

Với phương án ngoại tuyến, thiết bị có thể hiển thị “đã ghi nhận cục bộ, chờ đối soát”, không được giả vờ đã xác nhận toàn mạng. Nếu sau đồng bộ phát hiện một lệnh tạm giữ có hiệu lực trước bàn giao, phải mở ngoại lệ và thông báo bên đang giữ hàng để xử lý theo thẩm quyền. Không xóa sự kiện đã chuyển hàng nhằm làm dữ liệu có vẻ đúng chính sách.

Thời gian trên thiết bị có dấu hiệu sai phải được xem xét cùng các bằng chứng liên quan. Không dựa vào thời gian thiết bị chưa được kiểm chứng để tự động bỏ qua kiểm soát tại hạn lưu.

### 6.5. COD và tiền đã thu

Kiện chưa được khách lấy thường chưa phát sinh thu COD tại điểm, nhưng không được suy đoán chỉ từ trạng thái hàng. Có thể đã có thanh toán trước, giao một phần hoặc một khoản thu đang chờ đối soát. Cần kiểm tra sổ tiền thực tế.

- Chuyển kiện quá hạn không tạo giao dịch “đã thu COD”.
- Tiền COD dự kiến phải đi theo chỉ dẫn dịch vụ để bên xử lý tiếp biết điều kiện tài chính, nhưng không được cộng vào tiền mặt phải bàn giao nếu chưa thu.
- Tiền đã thu phải đối soát bằng bảng kê tiền tương ứng, tách khỏi bảng kê kiện.
- Nếu số đã thu và đã nộp lệch nhau, giữ hồ sơ chênh lệch; không sửa số tiền đã thu thành bằng số đã nộp để khớp sổ.
- Nếu cần hoàn tiền hoặc điều chỉnh chỉ dẫn thu, đó là nghiệp vụ được phân quyền riêng. Không tự động coi việc chuyển về kho là đã hoàn tiền cho khách.

Chênh lệch tiền có chặn xuất hàng hay không phải được xác định trong chính sách. Khi không chặn, ngoại lệ tiền vẫn phải tiếp tục có chủ xử lý; việc kiện rời điểm không làm khoản chênh lệch biến mất.

## 7. Sản phẩm mẫu: một đợt xuất chỉ bàn giao được một phần

### 7.1. Chính sách và dữ kiện giả định

Điểm DN-07 áp dụng chính sách minh họa: hạn lưu của các kiện dưới đây là 18:00 ngày 15/07/2028, quá hạn được xác định từ đúng 18:00. Trước bàn giao thực tế, nhân viên phải kiểm tra lại gia hạn và tình trạng nhận hàng. Gia hạn do điều phối phê duyệt có hiệu lực ngay. Kiện quá hạn đủ điều kiện sẽ được đưa về kho XL-02 để **xử lý tiếp**, chưa phải xác nhận hoàn cho người gửi.

Lúc 08:00 ngày 16/07, DN-07 lập kế hoạch xuất gồm năm kiện sau. Cả năm đều đang được sổ điểm ghi là còn tại DN-07. Các mã, thời gian và số tiền chỉ dùng trong ví dụ này.

| Kiện | Đơn/vận đơn | Thông tin xác minh sau khi lên kế hoạch | Kết quả trước khi chốt xuất |
|---|---|---|---|
| K01 | DH01 / VD01 | Tìm thấy, bao bì bình thường, không có chặn | Đủ điều kiện |
| K02 | DH02 / VD02 | Gia hạn được duyệt lúc 08:10, hạn mới 18:00 ngày 17/07 | Loại khỏi đợt xuất |
| K03 | DH03 / VD03 | Có yêu cầu kiểm tra tình trạng đang tạm giữ | Giữ tại điểm theo hồ sơ ngoại lệ |
| K04B | DH04 / VD04 | DH04 có hai kiện; K04A đã được khách nhận, K04B chưa nhận và tìm thấy tại điểm | Chỉ K04B đủ điều kiện |
| K05 | DH05 / VD05 | Không tìm thấy khi lấy từ kệ, chưa có bằng chứng bàn giao ra ngoài | Mở hồ sơ kiểm tìm, không xác nhận xuất |

VD01 có COD dự kiến 450.000 đồng, chưa thu. VD04 có COD tổng 600.000 đồng. Theo phân bổ đã được duyệt cho ví dụ, lần khách nhận K04A phải thu 250.000 đồng; phần chưa giao K04B còn 350.000 đồng dự kiến thu nếu được giao theo chỉ dẫn tiếp theo. Tiền thực thu cho K04A là 250.000 đồng, nhưng bảng kê nộp tiền mới xác nhận 230.000 đồng. Có chênh lệch 20.000 đồng đang chờ làm rõ. Chính sách giả định cho phép chuyển phần hàng còn lại khi vẫn giữ mở ngoại lệ tiền này.

### 7.2. Chuỗi sự kiện và bằng chứng

| Thời điểm nghiệp vụ | Sự kiện | Tác động đúng |
|---|---|---|
| 08:00 | Tạo bảng kê nháp BK-1607 với năm mã kiện | Chỉ là kế hoạch, chưa giảm tồn trách nhiệm tại điểm |
| 08:10 | Gia hạn K02 được phê duyệt | Hạn mới được ghi nhận có lịch sử; K02 không còn đủ điều kiện xuất |
| 08:20–08:35 | Quét gom K01, K04B; quét lại K01 do chưa thấy phản hồi | Hai kiện duy nhất đã được gom; quét lại không làm thành ba kiện |
| 08:40 | Ghi nhận K03 bị giữ, K05 chưa tìm thấy | Có lý do loại khỏi đợt xuất và chủ xử lý riêng |
| 09:00 | DN-07 và đơn vị trung chuyển xác nhận thực giao K01, K04B | Trách nhiệm vận hành của hai kiện chuyển theo ranh giới đã thỏa thuận |
| 10:00 | XL-02 kiểm nhận được K01; chưa nhận K04B | K01 có tiếp nhận; K04B là thiếu so với danh sách đã bàn giao |
| 10:15 | Dữ liệu quét xuất 09:00 mới tới hệ thống sau khi thiết bị có mạng | Bổ sung chuỗi sự kiện, không làm K01 lùi từ XL-02 về DN-07 |

Giả sử ngoại tuyến tại 09:00 đã được cho phép theo quy trình, có bảng kê thực giao hai kiện và xác nhận hai bên đủ điều kiện. Kết quả ở 10:15 vẫn cần kiểm tra bằng chứng và xung đột trước khi hoàn tất đồng bộ, không chỉ chấp nhận vì thiết bị báo thành công.

### 7.3. Đối soát đúng

- **Tại nguồn:** 5 kiện dự kiến = 2 kiện thực giao + 3 kiện loại khỏi đợt xuất. Ba lý do khác nhau là gia hạn, tạm giữ và chưa tìm thấy.
- **Tại đích:** 2 kiện đã bàn giao = 1 kiện nhận khớp + 1 kiện thiếu đang xử lý.
- **Trách nhiệm:** K02, K03 vẫn được giữ tại điểm; K05 là chênh lệch tồn tại điểm, không được đánh dấu đang trung chuyển. K04B có bằng chứng đã bàn giao nên phải điều tra theo chặng từ DN-07 đến XL-02, không tự trả trách nhiệm về điểm chỉ vì kho chưa thấy hàng.
- **Đơn DH04:** đã giao K04A, K04B đang có ngoại lệ sau bàn giao. Không ghi đơn “đã giao đủ” hoặc “đã hoàn đủ”.
- **COD:** không phát sinh khoản thu mới từ việc chuyển K01 và K04B. Tổng COD dự kiến chưa thu của hai kiện là 800.000 đồng, không phải tiền mặt bàn giao. Khoản đã thu 250.000 đồng cho K04A vẫn đối soát riêng: 230.000 đồng đã nộp + 20.000 đồng chênh lệch chưa giải quyết.

Không được lấy khoản 20.000 đồng thiếu để giảm nghĩa vụ thu dự kiến của K04B từ 350.000 xuống 330.000 đồng. Hai con số thuộc hai nghiệp vụ khác nhau: chênh lệch tiền đã thu và chỉ dẫn thu cho phần chưa giao.

### 7.4. Đầu ra đặc tả hoàn chỉnh cho đợt BK-1607

Trong phạm vi ví dụ, bản ghi nghiệp vụ chốt lúc 10:15 phải thể hiện đầy đủ:

| Thành phần đầu ra | Giá trị và hành động đã chốt |
|---|---|
| Danh sách kế hoạch lúc 08:00 | K01, K02, K03, K04B, K05; lưu phiên bản nháp để giải thích thay đổi |
| Danh sách thực giao lúc 09:00 | Chỉ K01, K04B; gắn xác nhận DN-07, đơn vị trung chuyển và đích XL-02 |
| Ba kiện không xuất | K02: gia hạn đến 18:00 ngày 17/07; K03: giữ theo hồ sơ kiểm tra; K05: kiểm tìm thiếu tại điểm |
| Kiểm nhận XL-02 lúc 10:00 | K01 nhận khớp; K04B chưa nhận, mở hồ sơ thiếu so với thực giao; không coi K04B vẫn ở kệ DN-07 |
| Chủ công việc ngoại lệ | Nhóm xử lý tại điểm phụ trách K03, K05; điều phối chặng phụ trách làm rõ K04B với hai đầu; đối soát tiền phụ trách lệch COD |
| Tiền và lần khách nhận | Giữ bằng chứng nhận K04A và thu 250.000 đồng; nộp 230.000 đồng; lệch 20.000 đồng còn mở; COD dự kiến chưa thu của K01 và K04B là 800.000 đồng |
| Bản quét gửi lại/đến muộn | Không tăng số kiện vì quét lại K01; bản tin xuất đến lúc 10:15 được nối vào sự kiện 09:00 sau xác minh, không ghi đè kết quả nhận K01 |

Ba điểm thiết kế giải thích vì sao đầu ra này cần được giữ:

1. **Đóng băng tập thực giao thay vì sửa mất kế hoạch:** giúp chứng minh 5 = 2 + 3 và biết ba kiện ở lại vì lý do nào. Kho đích đối chiếu với hai mã thực giao, không báo thiếu cả năm mã nháp.
2. **Tách tiếp nhận khỏi bàn giao:** K04B có bằng chứng xuất nhưng chưa có bằng chứng nhận. Giữ ngoại lệ chặng giúp điều tra đúng phạm vi, không kết luận mất ở đâu hoặc ai phải bồi thường khi chưa đủ căn cứ.
3. **Tách hàng khỏi tiền:** K04A đã được khách nhận không bị đảo kết quả vì K04B chưa đến đích. Khoản lệch 20.000 đồng không làm thay đổi chỉ dẫn thu cho hàng chưa giao và không bị đóng theo bảng kê hàng.

Các tiêu chí nghiệm thu gắn trực tiếp với sản phẩm này:

- **Given** BK-1607 còn nháp và K02 được gia hạn lúc 08:10, **When** chốt xuất lúc 09:00, **Then** K02 không nằm trong tập thực giao và lịch sử hạn cũ vẫn tra cứu được.
- **Given** tập thực giao chỉ có K01, K04B, **When** XL-02 chỉ nhận K01, **Then** đúng một mã K04B được mở ngoại lệ thiếu chặng; K02, K03, K05 không bị báo thiếu tại XL-02.
- **Given** K01 đã được XL-02 xác nhận nhận, **When** sự kiện xuất phát sinh lúc 09:00 đến hệ thống lúc 10:15 và được xác minh hợp lệ, **Then** lịch sử được bổ sung nhưng vị trí xác nhận mới nhất của K01 vẫn là XL-02.
- **Given** tiền đã thu của K04A là 250.000 đồng và đã nộp 230.000 đồng, **When** đóng phần xuất hàng tại điểm, **Then** ngoại lệ 20.000 đồng vẫn mở và không phát sinh khoản thu mới cho K04B.

## 8. Đặc tả quy tắc và tiêu chí nghiệm thu

### 8.1. Những bất biến phải giữ

1. Một mã kiện chỉ có một bên chịu trách nhiệm giữ theo hồ sơ vận hành tại một thời điểm hiệu lực; tranh chấp được thể hiện bằng ngoại lệ, không bằng hai bản ghi “chắc chắn đang giữ”.
2. Một kiện không được đồng thời hoàn tất giao cho khách và hoàn tất xuất sang luồng khác trong cùng giai đoạn mà không có sự kiện đảo/điều chỉnh hợp lệ.
3. Không ghi bàn giao thực tế cho mã kiện chỉ có trên kế hoạch nhưng không được giao.
4. Bản quét lặp không làm tăng số lượng hoặc tăng số tiền.
5. Điều chỉnh không xóa sự kiện gốc; có lý do, người thực hiện, thời điểm và liên kết đến bản điều chỉnh.
6. Đích xử lý và kết quả tiếp nhận phải rõ ràng theo từng kiện, kể cả khi gom trong một bảng kê.
7. Bàn giao giữa các bên vận hành không được ghi thành bằng chứng giao hàng cuối cho khách.
8. COD dự kiến, tiền thực thu, tiền đã nộp và chênh lệch là các đại lượng khác nhau.

### 8.2. Tiêu chí nghiệm thu theo tình huống

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Đánh giá ngay tại hạn 18:00 với quy tắc `>=` | Kiện chưa giao được đánh dấu quá hạn; chưa tự ghi đã xuất |
| Có gia hạn hợp lệ trước khi chốt bàn giao | Không cho xuất theo hạn cũ; bảng kê thực giao không chứa kiện đó |
| Một đơn có hai kiện, khách đã nhận một | Chỉ kiện còn lại được xét; kết quả và bằng chứng của phần đã giao không bị thay đổi |
| Bảng kê dự kiến 5 kiện nhưng chỉ thực giao 2 | Chỉ hai kiện đổi trách nhiệm; ba kiện còn lại có lý do và công việc tiếp tục |
| Gửi lại đúng sự kiện xuất đã được tiếp nhận | Một tác động nghiệp vụ; không tạo lần bàn giao hay dòng kiểm đếm thứ hai |
| Quét lại cùng mã bằng sự kiện mới ở bước gom | Báo đã có trong danh sách, tổng mã kiện duy nhất không tăng |
| Cùng kiện xuất hiện trong hai bảng kê đang chuẩn bị | Không cho cả hai cùng chốt xuất; xung đột được chỉ rõ để xử lý |
| Bản tin xuất tới sau bản tin nhận kho | Lịch sử thể hiện đúng quan hệ chặng khi bằng chứng hợp lệ; trạng thái hiện tại không bị lùi bởi thứ tự nhận bản tin |
| Mất mạng mà chính sách không cho bàn giao ngoại tuyến | Không thể xác nhận đã xuất; hàng vẫn trong trách nhiệm tại điểm |
| Ngoại tuyến được phép nhưng đồng bộ phát hiện lệnh giữ trước đó | Lưu bằng chứng chuyển thực tế, mở ngoại lệ, báo bên đang giữ và chủ xử lý; không xóa dấu vết |
| Kho nhận 1/2 mã đã bàn giao và có thêm mã ngoài bảng kê | Một mã thiếu và một mã ngoài bảng kê được xử lý riêng, không bù trừ bằng tổng số |
| Hàng có COD dự kiến nhưng chưa thu được chuyển về kho | Không phát sinh thu tiền; dữ liệu chỉ dẫn COD được bảo toàn cho xử lý tiếp |
| Có 250.000 đồng đã thu nhưng mới xác nhận nộp 230.000 đồng | Chênh lệch 20.000 đồng tiếp tục mở, không sửa lịch sử thu cho khớp số nộp |
| Khách đến nhận sau khi đã bàn giao sang trung chuyển | Chặn nhận tại quầy theo hồ sơ cũ; hướng sang phương án hợp lệ có kiểm soát |
| Nhận đúng mã nhưng bao bì khác tình trạng nguồn | Ghi nhận sai khác, liên kết bằng chứng hai đầu và người xử lý; không nhận sạch mặc định |

Tiêu chí nghiệm thu nên kiểm tra cả màn hình thao tác, lịch sử sự kiện, danh sách thực giao, kết quả tồn/trách nhiệm và bảng kê tiền có liên quan. Một thông báo “thành công” trên màn hình không đủ nếu tồn kho hoặc hồ sơ COD bị cập nhật sai.

### 8.3. Câu hỏi chốt nghiệp vụ trước khi triển khai

- Hạn lưu bắt đầu từ khi nào; lịch và múi giờ nào được áp dụng? Ai được gia hạn, có được thay hạn sau khi đã xuất không và điều chỉnh đó mang ý nghĩa gì?
- Điểm nào chấp nhận khách đến nhận muộn? Ai có quyền hủy kế hoạch xuất và mốc nào không còn được hủy đơn giản?
- Bằng chứng nào làm chuyển trách nhiệm: quét một bên, đối chiếu hai bên, chữ ký bảng kê hay quy trình bao gom? Khi hai bên không đồng ý thì ai tiếp tục giữ hàng?
- Được phép bàn giao ngoại tuyến không? Điều kiện dừng là gì, ai đối soát và khi nào phải xử lý dữ liệu chưa đồng bộ?
- Nơi đến kiểm nhận theo kiện hay theo bao; trường hợp được nhận theo bao thì thiếu bên trong được xác minh bằng chứng nào?
- Chênh lệch COD có chặn xuất không, và công việc tiền tiếp tục được giao cho ai khi kiện đã rời điểm?
- Bao lâu sau khi đã bàn giao mà chưa có kiểm nhận phải cảnh báo? Ai nhận cảnh báo, mốc xử lý và tuyến báo cấp tiếp theo là gì?

Các câu trả lời phải trở thành quy tắc có thể kiểm chứng và trách nhiệm có người nhận, thay vì lời nhắc chung “xử lý theo thực tế”. Bàn giao hàng quá hạn đạt yêu cầu khi từng kiện rời điểm có đích đi, bên nhận trách nhiệm và bằng chứng phù hợp; từng kiện chưa rời điểm có lý do và hướng xử lý; còn dữ liệu giao nhận và tiền vẫn phản ánh đúng điều đã thực sự xảy ra.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tác vụ hết hạn tự ghi “đã hoàn” | Nhầm điều kiện thời gian với kết quả vận chuyển; hàng còn tại điểm nhưng hồ sơ nói đã trả người gửi | Sai: hết hạn → hoàn tất hoàn. Đúng: hết hạn → xét điều kiện → quyết định luồng → xác nhận từng lần bàn giao/tiếp nhận |
| Dùng năm mã nháp làm danh sách đã xuất khi xe chỉ nhận hai | Chỉ xác nhận ở đầu bảng kê; tạo ba kiện thiếu giả tại kho đích | Chốt hai tập riêng: thực giao và loại khỏi đợt có lý do; chỉ tập thực giao đổi trách nhiệm |
| Dùng số đơn để xuất nốt toàn bộ đơn đã giao một phần | Thiếu kiểm soát cấp kiện; có thể đảo kết quả phần đã giao hoặc xuất nhầm kiện | Đối chiếu mã kiện còn giữ với bằng chứng từng lần khách nhận; phần đã giao giữ nguyên lịch sử |
| Cộng số lượt quét thành số kiện | Không nhận diện sự kiện gửi lại và mã kiện đã có; làm phình tồn xuất | Chống lặp theo định danh sự kiện; quét mới cùng bước chỉ cảnh báo đã có; kiểm đếm tập mã kiện duy nhất |
| Cho bản tin đến sau ghi đè trạng thái hiện tại | Bỏ qua thời điểm phát sinh và quan hệ chặng; hàng đã nhận tại kho lại hiện ở điểm | Giữ hai mốc thời gian, xác minh bằng chứng rồi ghép lịch sử; bản tin muộn không tự tạo chuyển ngược |
| Cho khách lấy bằng hồ sơ cũ sau khi đã giao xe | Quầy không kiểm tra ranh giới chuyển trách nhiệm; hai bên đều có thể ghi thành công | Chặn lần nhận tại quầy; nếu được duyệt lấy lại, lập bàn giao ngược có bằng chứng trước khi mở phương án mới |
| Đóng lệch tiền cùng với bảng kê hàng hoặc sửa số thu cho khớp số nộp | Nhầm hoàn tất chặng hàng với hoàn tất đối soát; mất dấu tiền còn thiếu | Giữ bảng kê tiền và hồ sơ chênh lệch riêng; điều chỉnh có thẩm quyền, không ghi đè giao dịch thu gốc |

## 10. Bài thực hành

Các bài độc lập, dùng dữ kiện giả định của từng bài, không cộng gộp số kiện hoặc tiền giữa các bài.

1. **Sàng lọc tại thời điểm biên.** Lúc đánh giá 18:00 ngày 02/08/2028, quy tắc quá hạn là `>=`; tất cả kiện đều chưa giao và còn tại điểm. A có hạn 18:00, không chặn, chỉ dẫn về kho H1 hợp lệ. B có hạn cũ 18:00 nhưng đã gia hạn đến 18:00 ngày 03/08. C có hạn 17:00 nhưng bị tạm giữ. D có hạn 17:30, không chặn nhưng chưa có đích xử lý được duyệt. Hãy lập bảng cho bốn kiện gồm: quá hạn hay chưa, đủ điều kiện đưa vào kế hoạch hay chưa, lý do; nêu điều kiện còn phải kiểm tra để A được bàn giao thực tế.

2. **Đối soát xuất và nhận một phần.** Bảng kê nháp N2 dự kiến P1, P2, P3, P4. Hai bên chỉ xác nhận giao P1, P3; P2 gia hạn, P4 chưa tìm thấy tại điểm. Đích nhận P1 và một kiện X không thuộc bảng kê, chưa thấy P3. Hãy lập hai đẳng thức số lượng theo ranh giới nguồn/đích, nêu tập mã ngoài bảng kê và xác định phạm vi công việc xử lý cho P3, P4, X. Chưa có kết luận điều tra trách nhiệm thiếu.

3. **Sự kiện ngoại tuyến, quét trùng và bản tin muộn.** Quy trình cho phép ngoại tuyến có kiểm soát; hồ sơ đã xác minh không có chặn trước bàn giao. Sự kiện E31 ghi hai bên giao Q1 lúc 09:00, hệ thống nhận 10:20. Xác nhận nhận Q1 tại kho lúc 10:00 đã đến hệ thống lúc 10:02. E31 được gửi lại lúc 10:21 với cùng định danh. Lúc 10:22 thiết bị gửi sự kiện quét gom E32 cho Q1, có thời điểm phát sinh 08:50, cùng bảng kê và cùng bước gom đã có Q1. Hãy dựng thứ tự nghiệp vụ, xác định trạng thái hiện tại, số tác động bàn giao và cách xử lý E32. Nêu bằng chứng tối thiểu phải kiểm tra trước khi chấp nhận E31.

4. **Thiết kế nghiệm thu kết hợp hàng và COD.** Đơn O4 có S1 đã được khách nhận và S2 chưa nhận, đang quá hạn tại điểm. Phân bổ COD đã duyệt: S1 thu 300.000 đồng, S2 dự kiến thu 500.000 đồng. Sổ tiền xác nhận đã thu S1 đủ 300.000 đồng, nộp 280.000 đồng. Chính sách cho phép chuyển S2 về kho H4 khi ngoại lệ tiền vẫn mở. Trước bàn giao thực tế, nếu khách nhận S2 hợp lệ thì phải loại S2 khỏi bảng kê nháp; nếu đã giao xe thì không cho nhận tại quầy bằng hồ sơ cũ. Hãy viết ít nhất bốn tiêu chí Given–When–Then bao phủ hai thời điểm khách đến, bảo toàn kết quả S1 và lệch COD; nêu trạng thái, tiền và bằng chứng cần đối chiếu trong mỗi tiêu chí.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **A:** đã quá hạn, đủ điều kiện lên kế hoạch vì đạt mốc `>=`, không chặn và có H1. **B:** chưa quá hạn theo hạn hiệu lực mới, không lên kế hoạch theo hạn cũ. **C:** quá hạn nhưng bị giữ, không lên kế hoạch xuất thường. **D:** quá hạn nhưng thiếu đích được duyệt, chờ quyết định. Với A, lúc bàn giao phải kiểm tra lại chưa giao khách/gia hạn/tạm giữ, đúng kiện vật lý, tình trạng đáp ứng, đúng người nhận trách nhiệm, tuyến và H1, không có bảng kê xuất khác; sau đó lấy xác nhận thực giao. Lên kế hoạch chưa chuyển trách nhiệm.

2. **Nguồn:** 4 dự kiến = 2 thực giao (P1, P3) + 2 loại khỏi đợt (P2, P4). **Đích:** 2 đã giao = 1 nhận khớp (P1) + 1 thiếu (P3). X là một kiện ngoài bảng kê, thống kê riêng; không dùng X bù cho P3. P3 thuộc ngoại lệ chặng, điều phối phối hợp hai đầu truy bằng chứng; P4 là kiểm tìm tại điểm vì chưa có bằng chứng xuất; X được nơi nhận giữ theo quy trình hàng ngoài bảng kê và xác minh nguồn/đích trước điều chuyển. Phạm vi xử lý chưa phải kết luận lỗi hoặc bồi thường của bên nào.

3. Thứ tự nghiệp vụ: gom Q1 lúc 08:50 → bàn giao E31 lúc 09:00 → kho nhận lúc 10:00. Hiện tại Q1 đã nhận tại kho nếu các bằng chứng được chấp nhận, không lùi về điểm lúc 10:20. E31 chỉ có **một** tác động bàn giao; bản gửi lại 10:21 được nhận diện là lặp. E32 được giữ dấu vết là quét gom đã có, không cộng kiện, không tạo xuất mới và không thay trạng thái kho. Kiểm tra định danh Q1/bảng kê, tập thực giao, xác nhận hai bên, người nhận trách nhiệm, tuyến/đích, thời điểm phát sinh/nhận, tính đáng tin của thời gian thiết bị và quyền bàn giao ngoại tuyến; đối chiếu không có chặn/xung đột. Quan hệ chặng hợp lệ quan trọng hơn thứ tự bản tin tới hệ thống.

4. Một bộ bốn tiêu chí có thể nghiệm thu:
   - **Given** S2 còn trong bảng kê nháp và điểm vẫn giữ, **When** khách nhận S2 hợp lệ trước xuất, **Then** S2 bị loại khỏi tập thực giao, có bằng chứng lần khách nhận và xử lý thu theo chỉ dẫn 500.000 đồng; không ghi đã thu nếu chưa có giao dịch thực tế. Kiểm tra bảng kê, trách nhiệm, bằng chứng nhận và sổ tiền để tránh hai kết quả cùng thành công.
   - **Given** S2 đã được hai bên xác nhận giao xe đến H4, **When** khách yêu cầu nhận tại quầy theo hồ sơ cũ, **Then** không ghi thành công lần nhận đó, không tạo giao dịch thu tại quầy chỉ từ yêu cầu; giữ bằng chứng bàn giao và hướng xử lý được duyệt. Nếu lấy lại hàng phải có bàn giao ngược trước, vì điểm không còn giữ kiện.
   - **Given** bằng chứng giao S1 và giao dịch thu 300.000 đồng đã hợp lệ, **When** S2 được bàn giao về H4, **Then** S1 vẫn đã giao, O4 không thành “đã hoàn đủ”; sổ thu S1 vẫn 300.000 đồng, còn S2 chỉ có bằng chứng chuyển vận hành chứ không có bằng chứng khách nhận. Kiểm tra đồng thời cấp đơn, cấp kiện và lần nhận để không đảo phần đã hoàn tất.
   - **Given** đã thu 300.000 đồng và đã nộp 280.000 đồng, **When** hoàn tất khâu xuất S2, **Then** ngoại lệ 20.000 đồng vẫn có chủ xử lý, không giảm chỉ dẫn S2 xuống 480.000 đồng, không ghi thu COD mới chỉ vì chuyển hàng. Đối chiếu bảng kê tiền, giao dịch thu/nộp và bảng kê hàng riêng vì đây là hai phạm vi nghĩa vụ khác nhau.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao danh sách ứng viên quá hạn không thể dùng ngay làm bằng chứng hàng đã rời điểm?
2. Bằng chứng chuyển trách nhiệm giữa hai bên vận hành khác gì bằng chứng giao cho người nhận cuối cùng?
3. Vì sao không thể chống mọi quét trùng chỉ bằng cách bỏ tất cả sự kiện có cùng mã kiện?
4. Điều gì xảy ra nếu hệ thống dùng tổng số kiện khớp để bỏ qua việc mã kiện thực nhận khác danh sách thực giao?
5. Một bảng kê hàng được đóng có đồng nghĩa mọi chênh lệch COD liên quan đều đã giải quyết không? Vì sao?
6. Khi không xác minh được thời gian thiết bị và quyền bàn giao ngoại tuyến, có được tự dùng bản quét cục bộ để kết luận chuyển trách nhiệm không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không: ứng viên mới thỏa điều kiện đánh giá thời gian, có thể vừa gia hạn, bị giữ hoặc không tìm thấy. Phải kiểm tra điều kiện hiện hành và lấy bằng chứng thực giao để kết luận kiện rời điểm.
2. Bằng chứng vận hành xác nhận ai giao/nhận trách nhiệm đối với tập kiện, theo chặng và tình trạng nào. Bằng chứng khách nhận xác nhận kết quả lần giao cho khách và phần hàng cụ thể; loại thứ nhất không thay được loại thứ hai hay bằng chứng thu tiền.
3. Một mã kiện cần nhiều sự kiện hợp lệ: gom, xuất, nhận kho ở các chặng. Phải phân biệt gửi lại cùng định danh, quét mới cùng bước và sự kiện ở bước khác; bỏ hết theo mã kiện sẽ xóa mất chuỗi bàn giao cần thiết.
4. Hàng thừa sẽ che mất hàng thiếu hoặc sai đích, dù tổng số giống nhau. Cần đối chiếu tập mã và mở hai ngoại lệ riêng để truy được từng kiện.
5. Không. Đóng phải nêu rõ khâu hàng đã hoàn tất; tiền đã thu, đã nộp và khoản lệch có hồ sơ riêng. Nếu chưa có kết luận/điều chỉnh hợp lệ, khoản lệch vẫn mở với người phụ trách dù kiện đã đến kho.
6. Không được tự kết luận. Phải giữ bản ghi gốc, kiểm chứng bằng chứng hai bên và điều kiện cho phép ngoại tuyến, đưa xung đột cho người có thẩm quyền. Nếu quy trình không cho ngoại tuyến thì phải dừng trước bàn giao; nếu hàng thực tế đã chuyển trái kiểm soát, ghi ngoại lệ và xác minh bên đang giữ thay vì xóa sự kiện.

</details>

## 12. Checklist nghiệm thu

- [ ] Mỗi kiện có mốc bắt đầu, hạn hiệu lực, múi giờ/lịch và phiên bản chính sách đủ để tính lại kết quả quá hạn tại mốc biên.
- [ ] Hết hạn chỉ đổi điều kiện xử lý, không tự tạo kết quả đã xuất, khách đã nhận hoặc hoàn tất hoàn.
- [ ] Kiểm tra lại gia hạn, tạm giữ, khách nhận và đích hợp lệ ngay trước khi chốt tập thực giao.
- [ ] Chỉ đúng mã kiện thực có và được xác nhận mới chuyển trách nhiệm; kiện không xuất có lý do và người tiếp tục xử lý.
- [ ] Bảng kê giữ được phiên bản kế hoạch, tập thực giao và bằng chứng bên giao/bên nhận, thời gian, địa điểm, tình trạng.
- [ ] Trường hợp khách nhận sát lúc xuất chỉ có một kết quả hiệu lực; nhận sau bàn giao phải theo phương án có kiểm soát.
- [ ] Nhận tại đích đối chiếu tập mã thực giao; thiếu, thừa, sai đích và khác tình trạng được mở riêng, không bù trừ theo tổng.
- [ ] Gửi lại cùng sự kiện không tăng kiện/tiền; quét ở chặng khác hợp lệ vẫn được lưu và liên kết.
- [ ] Bản tin đến muộn không làm lùi trạng thái hợp lệ; giữ cả thời điểm phát sinh và thời điểm hệ thống nhận.
- [ ] Quyền bàn giao ngoại tuyến, điều kiện dừng và quy trình đối soát sau kết nối được kiểm thử với cả nhánh được phép/không được phép.
- [ ] Kết quả phần đã giao và bằng chứng khách nhận không bị đảo khi phần còn lại quá hạn hoặc chuyển đi.
- [ ] COD dự kiến, thực thu, đã nộp và lệch tiền đối chiếu riêng; đóng khâu hàng không xóa ngoại lệ tiền hoặc bằng chứng gốc.

## 13. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình sự kiện và cách quy định hàng không phát được. Hạn lưu, quyền nhận muộn, luồng hoàn và ranh giới trách nhiệm của một dịch vụ vẫn phải lấy từ hợp đồng/chính sách áp dụng; không suy ra một hạn lưu chung từ các nguồn này.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): tra cứu mô hình sự kiện truy xuất hàng hóa, nhận diện đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để thiết kế nhật ký bàn giao/kiểm nhận có thể đối soát.
2. [UPU — Universal Postal Convention và Convention Regulations](https://www.upu.int): tại trang chính thức, tra bộ Acts và các quy định về bưu gửi không phát được, chuyển tiếp và gửi trả; dùng để phân biệt quyết định gửi trả với từng bước xử lý thực tế, trong phạm vi dịch vụ bưu chính áp dụng.
3. [USPS — Domestic Mail Manual, mục 507 Mailer Services](https://pe.usps.com): tra DMM 507 về forwarding, undeliverable-as-addressed mail và xử lý gửi trả; dùng như ví dụ chính thức về việc hạn giữ và cách xử lý phụ thuộc loại dịch vụ/chỉ dẫn, không áp dụng máy móc cho điểm nhận tại Việt Nam.
