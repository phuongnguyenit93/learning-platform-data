# Thực hành hoàn tất đợt lấy hàng khi hai đơn cùng cần phần tồn cuối

> Trọng tâm bài học là hoàn tất đợt lấy hàng khi hai đơn cạnh tranh phần tồn cuối, nhưng không cấp trùng hàng hoặc bỏ quên phần nhu cầu chưa đáp ứng. Nguyên tắc cốt lõi là chỉ chuyển trạng thái theo lượng đã được phân bổ đúng chính sách và bằng chứng đã xác minh; hoàn tất đợt lấy không đồng nghĩa giao đủ đơn hay đối soát xong COD.

## Mục tiêu học tập

- Tính phương án phân bổ theo tồn đủ điều kiện, thứ tự ưu tiên và ngưỡng chia giao đã duyệt.
- Phân biệt thiếu khi phân bổ với thiếu phát hiện trong lúc lấy bằng bảng đối soát số lượng.
- Thiết kế quyết định xử lý bản quét lặp, ngoại tuyến đến muộn và xác nhận sai thứ tự mà không nhân đôi tác động.
- Lập biên bản đóng đợt, bảng bàn giao kiện và hồ sơ theo dõi phần nhu cầu còn mở.
- Kiểm chứng riêng kết quả lấy hàng, giao từng kiện, thực thu và nộp COD bằng tiêu chí nghiệm thu có bằng chứng.

## 1. Bối cảnh và phạm vi bài thực hành

Hai đơn hàng cùng cần một mã hàng, nhưng lượng hàng đủ điều kiện xuất không đáp ứng cả hai. Đây không chỉ là phép trừ tồn kho. Quyết định chia phần tồn cuối ảnh hưởng đến nhiệm vụ lấy hàng, trách nhiệm giữ hàng, khả năng giao một phần, lời hẹn với khách và số tiền phải thu sau này.

Bài này đặt người học vào vai trò BA của một đơn vị logistics vận hành kho và giao nhận. Nhiệm vụ là lập phương án hoàn tất một đợt lấy hàng, chứng minh không cấp trùng cùng một đơn vị tồn, xử lý nhật ký quét mã đến muộn và bàn giao đúng phần hàng đã được kiểm chứng. Không thiết kế thuật toán tối ưu đường đi hoặc cấu trúc cơ sở dữ liệu. Mọi quy tắc kỹ thuật chỉ được xét theo tác động đến vận hành.

> Toàn bộ mã, số lượng, mức tiền và quy tắc ưu tiên dưới đây là dữ liệu giả định của bài thực hành. Chúng không phải chính sách mặc định cho mọi kho. Khi áp dụng thực tế, BA phải xác nhận quyền quyết định và chính sách đang có hiệu lực của đơn vị vận hành.

## 2. Phân biệt những đối tượng dễ bị gộp nhầm

| Đối tượng | Vai trò trong bài | Không được suy diễn thành |
|---|---|---|
| Đơn hàng | Nhu cầu khách hàng cần được đáp ứng; có dòng hàng và điều kiện giao | Một kiện hàng hoặc một lần giao |
| Dòng đơn | Mã hàng, số lượng yêu cầu, số lượng đã đáp ứng và còn mở | Một nhiệm vụ lấy duy nhất |
| Phân bổ tồn | Quyền sử dụng một phần hàng đủ điều kiện cho một nhu cầu | Bằng chứng hàng đã được lấy khỏi vị trí |
| Nhiệm vụ lấy | Chỉ dẫn lấy lượng xác định từ vị trí nguồn cho một đơn | Bằng chứng đã đóng gói hoặc giao thành công |
| Khay gom hàng | Vật chứa hàng đang được lấy cho đơn; cần nhận diện chủ sở hữu hàng | Kiện giao đã niêm phong |
| Kiện hàng | Đơn vị đóng gói có mã riêng và nội dung đã kiểm đếm | Toàn bộ đơn hàng |
| Vận đơn | Hồ sơ vận chuyển và theo dõi giao nhận theo quy ước của đơn vị | Bằng chứng mọi kiện thuộc đơn đã giao |
| Lần giao | Một lượt thực hiện giao nhận, có kết quả và bằng chứng riêng | Trạng thái kết thúc vĩnh viễn của đơn |
| Đợt lấy hàng | Tập nhiệm vụ kho được điều phối và kiểm soát cùng nhau | Toàn bộ vòng đời các đơn trong đợt |

Một đơn có thể tách thành nhiều kiện. Trong tình huống này, đơn A có hai kiện và hai vận đơn. Một kiện giao không thành công có thể có lần giao tiếp theo. Vì vậy, thông điệp “đợt lấy đã hoàn tất” chỉ nói về công việc lấy hàng trong phạm vi đã giao, không khẳng định “đơn đã giao đủ” hoặc “COD đã đối soát xong”.

## 3. Sản phẩm mẫu: hoàn tất W17 từ phân bổ đến bàn giao

Ví dụ đầu-cuối này gồm dữ kiện đầu vào, sản phẩm phải bàn giao, ba vòng quyết định, biên bản đóng đợt và kết quả kiểm tra giao nhận/COD. Các bảng ở mục 3.5–3.8 là bộ đầu ra mẫu; mục 3.9 giải thích lựa chọn thiết kế và điểm chặn ngoại lệ.

### 3.1. Tồn hàng tại thời điểm chốt đợt

Kho K1 chuẩn bị đợt lấy W17. Hai đơn cùng yêu cầu SKU `HOP-X`, tính bằng hộp. Các hộp đủ điều kiện trong bài thuộc cùng chủ hàng, cùng lô được phép xuất, cùng đơn vị tính và không có khác biệt hạn sử dụng làm thay đổi thứ tự lấy.

| Nhóm hàng | Vị trí | Số lượng | Được phân bổ cho W17? |
|---|---|---:|---|
| Hàng đủ điều kiện | L01 | 7 | Có |
| Hàng đủ điều kiện | L02 | 5 | Có |
| Hàng đang chờ kiểm tra chất lượng | Q01 | 1 | Không |
| Hàng đã xác nhận hư hỏng | D01 | 1 | Không |
| **Tổng hàng vật lý trong kho trước khi lấy** | | **14** | **Chỉ 12 hộp đủ điều kiện** |

Tại thời điểm chốt, 12 hộp đủ điều kiện chưa được phân bổ cho đơn hoặc đợt khác. Hai nhóm loại trừ là những hộp khác nhau, không bị trừ chồng. Kho không được lấy hộp ở Q01 chỉ vì nhìn thấy còn hàng vật lý. Chuyển hàng từ chờ kiểm tra sang được phép xuất là một quyết định chất lượng riêng, không thuộc quyền tự quyết của người lấy hàng.

Trong phạm vi dữ kiện này:

```text
Hàng đủ điều kiện ở vị trí nguồn = 7 + 5 = 12 hộp
Hàng đã phân bổ trước W17 = 0 hộp
Hàng khả dụng để phân bổ cho W17 = 12 - 0 = 12 hộp
```

Không áp dụng công thức này một cách máy móc cho kho khác. Nếu hệ thống đã trả về số khả dụng sau khi loại trừ hàng giữ chỗ hoặc hàng khóa, không trừ các khoản đó thêm lần nữa. Cần thống nhất ý nghĩa từng số trước khi lập bảng đối soát.

### 3.2. Hai đơn cạnh tranh phần tồn cuối

| Thuộc tính | Đơn A | Đơn B |
|---|---|---|
| Mã đơn | DH-A | DH-B |
| Nhu cầu HOP-X | 8 hộp | 7 hộp |
| Hạn bàn giao cho vận chuyển | Sớm hơn B | Muộn hơn A |
| Cho phép chia giao | Có | Có; đợt đầu ít nhất 4 hộp, đợt cuối được nhận toàn bộ phần còn lại |
| Có thể tự thay bằng mã hàng khác? | Không | Không |
| Giá thu hộ của mỗi hộp | 100.000 đồng | 100.000 đồng |
| Trả trước, phí vận chuyển, giảm giá | Không có trong bài | Không có trong bài |

Tổng nhu cầu là 15 hộp, lớn hơn 12 hộp đủ điều kiện. Không có hàng nhập mới được xác nhận sẽ đến trước hạn bàn giao của A. Không được giả định 3 hộp thiếu sẽ tự xuất hiện để làm đẹp kế hoạch.

### 3.3. Chính sách được phê duyệt cho tình huống

Trưởng ca đã phê duyệt chính sách P17, áp dụng trước khi phân bổ W17:

1. Ưu tiên đơn có hạn bàn giao sớm hơn. Nếu bằng nhau, chuyển cấp có thẩm quyền quyết định theo tiêu chí đã công bố; không lấy thời điểm bấm nút làm tiêu chí ngầm.
2. Cấp đủ cho A trước, sau đó dùng phần còn lại cho B nếu đáp ứng ngưỡng chia giao của B.
3. Chỉ phân bổ hàng đủ điều kiện. Không mượn số lượng đang phân bổ cho đơn khác và không cho phép khả dụng âm.
4. Không thay SKU, thay lô bị hạn chế hoặc sửa điều kiện chia giao khi chưa có phê duyệt tương ứng.
5. Phần chưa được phân bổ phải giữ mở, có lý do và người chịu trách nhiệm theo dõi. Không tự hủy phần thiếu của đơn.
6. Một xác nhận nghiệp vụ được gửi lại nhiều lần chỉ tạo một kết quả. Thông điệp đến muộn phải được kiểm tra theo bằng chứng và điều kiện chuyển trạng thái, không ghi đè chỉ vì nó đến sau.
7. Chỉ bàn giao kiện khi nội dung kiện khớp số lấy đã được xác nhận. Hàng đang chờ xác minh ngoại tuyến chưa đủ điều kiện bàn giao.

Ở đây, quyền quyết định ưu tiên thuộc trưởng ca theo chính sách của chủ hàng; người lấy hàng thực hiện nhiệm vụ được cấp. Nếu chính sách chưa có, đầu ra BA đúng là một điểm chặn cần quyết định, không phải tự chọn đơn A vì tên A đứng trước tên B.

### 3.4. Đề bài và sản phẩm cần bàn giao

Hãy lập một bộ kết quả đủ để trưởng ca và điều phối vận chuyển sử dụng:

- Bảng phân bổ 12 hộp cho hai đơn, chỉ rõ vị trí và phần nhu cầu còn mở.
- Danh sách nhiệm vụ lấy, tiêu chí xác nhận hoàn tất và cách giữ riêng hàng của từng đơn.
- Bảng xử lý nhật ký quét có bản gửi lặp, bản ngoại tuyến đến muộn và xác nhận đóng gói đến sai thứ tự.
- Biên bản kết thúc W17, chỉ rõ điều gì đã hoàn tất và điều gì chưa hoàn tất.
- Bảng bàn giao kiện, vận đơn và phạm vi COD để không thu tiền cho phần B chưa xuất.
- Các tiêu chí nghiệm thu có thể kiểm chứng bằng số lượng và bằng chứng, thay vì câu “hệ thống xử lý đúng”.

Người học nên tự lập bảng trước khi xem lời giải. Các phần sau trình bày cách phân tích và một phương án đối chiếu.

### 3.5. Vòng 1: Chốt phân bổ, không cấp trùng phần tồn cuối

#### 3.5.1. Tính phương án theo chính sách P17

A cần 8 hộp và được ưu tiên cấp đủ. Còn lại `12 - 8 = 4` hộp. B cho phép giao một phần từ 4 hộp trở lên nên 4 hộp đủ điều kiện được phân bổ cho B. Phần 3 hộp còn lại của B chưa được đáp ứng.

| Đơn | Yêu cầu | Phân bổ W17 | Chưa phân bổ | Lý do phần còn mở |
|---|---:|---:|---:|---|
| DH-A | 8 | 8 | 0 | Không có |
| DH-B | 7 | 4 | 3 | Thiếu tồn đủ điều kiện; chờ kế hoạch bổ sung |
| **Tổng** | **15** | **12** | **3** | |

Chọn nguồn lấy:

| Mã phân bổ | Đơn | Vị trí nguồn | Số lượng | Liên kết nhiệm vụ |
|---|---|---|---:|---|
| PB-A1 | DH-A | L01 | 7 | NV-A1 |
| PB-A2 | DH-A | L02 | 1 | NV-A2 |
| PB-B1 | DH-B | L02 | 4 | NV-B1 |
| **Tổng** | | | **12** | |

Ngay sau khi phương án được chấp nhận:

```text
L01: đủ điều kiện 7, đã phân bổ 7, khả dụng mới 0
L02: đủ điều kiện 5, đã phân bổ 5, khả dụng mới 0
Tổng số được phân bổ 12 không lớn hơn tổng đủ điều kiện 12
Nhu cầu chưa phân bổ của B = 7 - 4 = 3
```

Hàng vẫn có thể nằm tại vị trí nguồn. Số khả dụng bằng 0 không có nghĩa là kho không còn hàng vật lý, mà là không còn hàng nguồn được tự do cấp cho nhu cầu mới trong phạm vi này.

#### 3.5.2. Hai yêu cầu đồng thời phải có một quyết định nhất quán

Giả sử hai màn hình đều đang hiển thị “còn 12 hộp”. Người phụ trách A yêu cầu giữ 8 hộp, người phụ trách B yêu cầu giữ 7 hộp. Hai ảnh chụp màn hình không tạo ra 15 hộp thực tế.

Yêu cầu nghiệp vụ là tại thời điểm chấp nhận phân bổ, quyết định phải dựa trên cùng một trạng thái tồn có hiệu lực và không cấp cùng một lượng cho hai nhu cầu. Việc kiểm tra và ghi nhận quyền giữ hàng phải được bảo vệ như một quyết định thống nhất. Bài này không quy định hệ thống phải dùng kiểu khóa hoặc công nghệ cụ thể nào.

| Tình huống | Kết quả phải quan sát được |
|---|---|
| A và B được xét theo P17 | A nhận 8, B nhận 4; B còn mở 3 |
| Yêu cầu giữ 7 cho B được lập từ ảnh tồn cũ | Không xác nhận 7 một cách im lặng; trả kết quả phân bổ hợp lệ hoặc yêu cầu xét lại |
| Yêu cầu đã chấp nhận cho A được gửi lại cùng định danh | Trả lại kết quả cũ; không giữ thêm 8 |
| Có yêu cầu mới cho đơn C sau quyết định | Không còn lượng khả dụng để cấp từ 12 hộp này |
| Người vận hành đổi ý muốn ưu tiên B | Phải có quyết định điều chỉnh và dấu vết; không sửa lịch sử như thể A chưa từng được cấp |

BA cần lưu được mã quyết định, chính sách áp dụng, người phê duyệt, phiên bản dữ liệu được dùng, kết quả theo đơn và lý do phần thiếu. Nếu hai đơn bị xử lý trái P17 do cuộc đua giữa hai màn hình, đó vẫn là lỗi dù tổng cuối cùng không vượt 12.

#### 3.5.3. Khi nào được giải phóng phân bổ?

Một nhiệm vụ lấy bị hủy không tự chứng minh hàng đã trở lại khả dụng. Cần xác định hàng còn ở nguồn, đã ở khay gom hay đã chuyển khu đóng gói. Chỉ phần được kiểm chứng đủ điều kiện và được phép trả về nguồn khả dụng mới có thể cấp lại.

Ví dụ, NV-B1 đã lấy thực tế 2 hộp nhưng bản quét chưa đồng bộ. Nếu hủy nhiệm vụ rồi giải phóng cả 4 hộp ngay, hệ thống có thể cấp 2 hộp đang nằm trong khay B cho đơn khác. Quy tắc phải chặn thao tác giải phóng chưa rõ vị trí vật lý hoặc chuyển nó sang luồng kiểm tra có người chịu trách nhiệm.

### 3.6. Vòng 2: Tổ chức lấy và xác nhận theo bằng chứng

#### 3.6.1. Nhiệm vụ và ranh giới xác nhận

| Nhiệm vụ | Nguồn → đích | Kế hoạch | Điều kiện xác nhận |
|---|---|---:|---|
| NV-A1 | L01 → KHAY-A | 7 | Đúng SKU, vị trí, số lượng, khay của A và phân bổ PB-A1 |
| NV-A2 | L02 → KHAY-A | 1 | Đúng SKU, vị trí, số lượng, khay của A và phân bổ PB-A2 |
| NV-B1 | L02 → KHAY-B | 4 | Đúng SKU, vị trí, số lượng, khay của B và phân bổ PB-B1 |

Trong chính sách ghi nhận của bài, xác nhận lấy hợp lệ làm giảm lượng ở vị trí nguồn và tăng lượng đang được giữ trong khay của đơn. Tổng hàng vật lý toàn kho chưa giảm vì hàng chưa rời kho. Phần đã lấy không được quay lại số khả dụng để cấp cho đơn mới chỉ vì trạng thái phân bổ ở nguồn đã kết thúc.

Nếu người lấy quét đúng SKU nhưng sai khay, không được xác nhận thành công rồi kỳ vọng bộ phận đóng gói tự sửa. Lỗi này có thể khiến số lượng toàn kho vẫn cân nhưng hàng của hai đơn bị trao nhầm.

#### 3.6.2. Nhật ký đầu vào

Các bản ghi sau thuộc cùng đợt W17. `Mã sự kiện gốc` được giữ nguyên khi thiết bị gửi lại. Số lượng ở đây là lượng tăng thêm của lần xác nhận, không phải tổng lũy kế trên màn hình.

| Bản nhận | Mã sự kiện gốc | Nội dung | Số lượng | Tình trạng khi máy chủ nhận |
|---|---|---|---:|---|
| R01 | EV-A1 | Lấy NV-A1 vào KHAY-A | 7 | Hợp lệ, trực tuyến |
| R02 | EV-A2 | Lấy NV-A2 vào KHAY-A | 1 | Hợp lệ, trực tuyến |
| R03 | EV-B1 | Lấy lần đầu của NV-B1 vào KHAY-B | 2 | Hợp lệ, trực tuyến |
| R04 | EV-B1 | Gửi lại đúng bản EV-B1 do chưa nhận phản hồi | 2 | Bản lặp của R03 |
| R05 | EV-PB | Xác nhận nội dung kiện B có 4 hộp | 4 | Đến trước bản lấy ngoại tuyến EV-B2 |
| R06 | EV-B2 | Lấy phần cuối của NV-B1 vào KHAY-B | 2 | Phát sinh ngoại tuyến, đến muộn |
| R07 | EV-B2 | Thiết bị gửi lại bản EV-B2 | 2 | Bản lặp của R06 |

Giả định chứng cứ thiết bị xác nhận EV-B2 phát sinh trước EV-PB tại hiện trường; chỉ thứ tự truyền về bị đảo. Mã đợt, nhiệm vụ, khay và danh tính người thực hiện khớp. Không có bằng chứng thay hàng hoặc sai số lượng. Nếu thiếu những dữ kiện này, không được tự kết luận thông điệp muộn là hợp lệ.

#### 3.6.3. Quyết định xử lý từng bản nhận

| Bản nhận | Quyết định | Tác động số lượng được công nhận |
|---|---|---|
| R01 | Chấp nhận EV-A1 | A đã lấy 7 |
| R02 | Chấp nhận EV-A2 | A đã lấy đủ 8 |
| R03 | Chấp nhận EV-B1 | B đã lấy 2/4 |
| R04 | Nhận diện bản lặp, trả kết quả cũ | B vẫn 2/4, không thành 4/4 |
| R05 | Giữ chờ xác minh điều kiện trước; chưa cho bàn giao | Chưa công nhận kiện B đủ điều kiện xuất |
| R06 | Kiểm tra và chấp nhận EV-B2 nếu không xung đột | B đạt 4/4; có thể xét lại EV-PB |
| R07 | Nhận diện bản lặp | B vẫn 4/4, không thành 6/4 |

Khi EV-B2 đã được chấp nhận, EV-PB được xét lại với cùng định danh. Nếu nội dung kiện khớp bằng chứng, có thể công nhận đóng gói mà không tạo kiện thứ hai. Nếu chính sách hệ thống từ chối thay vì giữ chờ, thao tác xác nhận lại phải liên kết được bản bị từ chối và không tạo tác động lặp. Trong bài này, chọn cơ chế giữ chờ có trạng thái rõ ràng.

Không dùng cách “thông điệp cuối cùng thắng”. EV-PB đến trước không được bỏ qua điều kiện lấy đủ. EV-B2 đến sau cũng không được phép hạ kiện đang đóng gói về trạng thái đang lấy mà không xét quan hệ sự kiện. Thứ tự nhận, thứ tự nghiệp vụ và bằng chứng vật lý là ba điều cần đối chiếu riêng.

#### 3.6.4. Đối soát trong khoảng mất kết nối

Ngay sau R03, máy chủ đã công nhận A lấy 8 và B lấy 2, tổng 10. Sau khi người lấy hoàn tất thêm 2 hộp cho B ngoại tuyến nhưng trước khi R06 về:

| Góc nhìn | Hàng đủ điều kiện còn ở nguồn | Hàng đã lấy vào khay | Diễn giải |
|---|---:|---:|---|
| Sổ đã được máy chủ xác nhận | 2 | 10 | Còn 2 phân bổ cho B, không khả dụng cho đơn khác |
| Thực tế tại hiện trường | 0 | 12 | Hai hộp cuối ở KHAY-B, chờ đồng bộ chứng cứ |
| Sau khi EV-B2 được chấp nhận | 0 | 12 | Hai phía được đối chiếu; không phát sinh thêm hàng |

Đây là độ trễ ghi nhận có bằng chứng, chưa phải mất 2 hộp. Trong thời gian chờ, phải biết 2 hộp do ai giữ và ở đâu. Không tự tạo điều chỉnh tăng tồn nguồn để xóa chênh lệch, không cấp lại 2 hộp, không đóng kiện B là “đã sẵn sàng xuất” khi điều kiện chưa được xác minh.

Nếu thiết bị thất lạc hoặc số thực tế không khớp, trưởng ca phải mở ngoại lệ kiểm đếm và xác định trách nhiệm. Không nhập một bản quét giả để làm nhật ký đủ số.

### 3.7. Vòng 3: Đóng W17 nhưng giữ mở đúng phần nhu cầu

#### 3.7.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Chốt nhu cầu và tồn đủ điều kiện"] --> B{"Có chính sách phân bổ được duyệt?"}
    B -- Chưa --> C["Chặn cấp hàng và chuyển người quyết định"]
    B -- Có --> D["Phân bổ A 8 và B 4; ghi B còn mở 3"]
    D --> E["Thực hiện nhiệm vụ lấy theo vị trí và khay"]
    E --> F["Đối soát sự kiện lặp, muộn và ngoại tuyến"]
    F --> G{"Đã xác minh đủ 12 hộp được phân bổ?"}
    G -- Chưa --> H["Giữ nhiệm vụ hoặc ngoại lệ mở; chưa bàn giao phần liên quan"]
    H --> F
    G -- Rồi --> I["Kiểm đếm, xác nhận kiện và bảng kê bàn giao"]
    I --> J["Đóng W17; chuyển phần B còn thiếu sang người theo dõi"]
    J --> K["Theo dõi từng kiện, lần giao và COD riêng"]
```

#### 3.7.2. Những phép đối soát không được trộn mẫu số

Sau khi xử lý hết bảy bản nhận:

| Chỉ tiêu | A | B | Tổng |
|---|---:|---:|---:|
| Nhu cầu đơn ban đầu | 8 | 7 | 15 |
| Được giao lấy trong W17 | 8 | 4 | 12 |
| Đã lấy được xác minh | 8 | 4 | 12 |
| Thiếu so với nhiệm vụ được giao | 0 | 0 | 0 |
| Nhu cầu còn mở chưa được phân bổ | 0 | 3 | 3 |

Hai nhận định cùng đúng: “W17 đã lấy đủ 12/12” và “B mới được đáp ứng 4/7”. Nếu báo “thiếu khi lấy 3 hộp”, người kiểm kê có thể tìm kiếm một thất thoát không tồn tại. Nếu báo “B hoàn tất 100%” chỉ vì NV-B1 đạt 4/4, bộ phận chăm sóc khách có thể bỏ quên phần còn lại.

Các quan hệ cần kiểm chứng trong tình huống này:

```text
Nhu cầu 15 = lượng đã lấy theo kế hoạch 12 + nhu cầu chưa phân bổ 3
Kế hoạch lấy 12 = lượng lấy đã xác minh 12 + lượng chưa xử lý trong nhiệm vụ 0
Lượng lấy đã xác minh 12 = hàng đưa vào các kiện 12
Hàng vật lý toàn kho sau lấy, trước xuất = hàng gom/đóng gói 12 + hàng bị loại trừ 2 = 14
```

Phép đối soát cuối chỉ đúng vì bài không có phát sinh nhập, xuất, hư hỏng mới hoặc điều chuyển ra ngoài trong khoảng xét. Khi có phát sinh, phải đưa chúng vào sổ đối chiếu thay vì ép số về 14.

#### 3.7.3. Biên bản kết thúc đợt mẫu

| Mục | Kết quả cần ghi |
|---|---|
| Đợt | W17, theo chính sách P17 và quyết định phân bổ đã duyệt |
| Nhiệm vụ | NV-A1 7/7; NV-A2 1/1; NV-B1 4/4 |
| Ngoại lệ sự kiện | EV-B1 và EV-B2 bị gửi lặp nhưng chỉ tác động một lần; EV-PB đã được xét lại sau đối soát |
| Chênh lệch lấy so với phân bổ | 0 hộp |
| Tồn nguồn đủ điều kiện của phạm vi bài | 0 hộp; không còn phân bổ nguồn chưa xử lý |
| Phần chưa đáp ứng | DH-B còn 3 hộp, lý do thiếu tồn đủ điều kiện |
| Người theo dõi phần thiếu | Điều phối đơn hàng; phải lập kế hoạch bổ sung hoặc xin quyết định xử lý tiếp |
| Mốc cần phản hồi | Trước hạn cập nhật cam kết tiếp theo do điều phối xác nhận; không ghi “sẽ về hàng” khi chưa có kế hoạch |
| Điều kiện đóng W17 | Tất cả nhiệm vụ và ngoại lệ trong phạm vi đợt được đối soát; kiện khớp lượng lấy; có biên nhận bàn giao |
| Những gì chưa được kết luận | B đã được đáp ứng đủ; mọi kiện đã giao; COD đã thu và nộp đủ |

Không nên để “chờ hàng” làm một trạng thái không người nhận. Dù đợt đã đóng, hồ sơ phần thiếu phải có liên kết đến B, số lượng 3, nguyên nhân, người xử lý và mốc kiểm tra. Nếu sau này B hủy phần thiếu, phải ghi quyết định hủy 3 riêng, không sửa lịch sử thành B chỉ đặt 4.

### 3.8. Bàn giao từ kho sang vận chuyển

#### 3.8.1. Tách kiện và vận đơn minh bạch

Sau kiểm đếm, phương án đóng gói và vận chuyển giả định là:

| Đơn | Kiện | Nội dung | Vận đơn | COD được giao thu |
|---|---|---:|---|---:|
| DH-A | K-A1 | 5 hộp | VD-A1 | 500.000 đồng |
| DH-A | K-A2 | 3 hộp | VD-A2 | 300.000 đồng |
| DH-B | K-B1 | 4 hộp | VD-B1 | 400.000 đồng |
| **Tổng W17** | **3 kiện** | **12 hộp** | **3 vận đơn** | **1.200.000 đồng** |

Đây là quy ước một vận đơn cho mỗi kiện trong tình huống, không phải quy tắc bắt buộc của mọi doanh nghiệp. Trong một quy ước khác, một vận đơn có thể theo dõi nhiều kiện; BA vẫn phải truy được nội dung từng kiện và phần COD tương ứng.

Ba hộp còn thiếu của B chưa được đóng kiện, chưa bàn giao và chưa có khoản COD phải giao thu trong W17. Tổng giá trị yêu cầu ban đầu của B là 700.000 đồng, nhưng không được đẩy toàn bộ 700.000 đồng sang VD-B1 khi VD-B1 chỉ mang 4 hộp theo thỏa thuận chia giao của bài.

Bảng kê bàn giao tối thiểu cần mã đợt, đơn, kiện, vận đơn, số lượng, số tiền được giao thu, tình trạng niêm phong, bên giao, bên nhận và xác nhận bàn giao. Chỉ có bản quét “đã lấy” chưa xác định ai đang giữ kiện sau khi rời khu đóng gói.

#### 3.8.2. Kiểm tra giao một phần không làm sai kết quả kho

Giả sử vòng giao tiếp theo có kết quả:

| Vận đơn / kiện | Lần giao | Kết quả có bằng chứng | COD phát sinh phải thu theo kết quả |
|---|---|---|---:|
| VD-A1 / K-A1 | A1-LG1 | Người nhận nhận đủ 5 hộp; có bằng chứng giao hợp lệ | 500.000 đồng |
| VD-A2 / K-A2 | A2-LG1 | Giao không thành công; kiện còn do tuyến giao giữ theo biên nhận | 0 đồng trong lần này |
| VD-B1 / K-B1 | B1-LG1 | Người nhận nhận đủ 4 hộp; có bằng chứng giao hợp lệ | 400.000 đồng |

Sau các kết quả trên, A mới có 5/8 hộp giao thành công, còn 3 hộp đã lấy và đã xuất nhưng chưa giao thành công. B có 4/7 hộp giao thành công, còn 3 hộp chưa được phân bổ. Hai phần “còn 3” có số lượng bằng nhau nhưng ở những giai đoạn và người chịu trách nhiệm khác nhau.

Không ghi A còn thiếu lấy 3 vì K-A2 đã có đủ hàng và đã bàn giao. Cũng không ghi B đang giao 3 vì phần này chưa có kiện. Giao không thành công không tự có nghĩa là hàng đã hoàn nhập kho; khi hoàn về phải có bàn giao và quyết định tình trạng hàng riêng.

#### 3.8.3. Đối soát COD mà không đếm bản quét lặp thành tiền mới

Giả sử bằng chứng thu tiền cho hai kiện giao thành công xác nhận thực thu tổng cộng 900.000 đồng. Bản cập nhật giao thành công của VD-A1 bị gửi lại một lần với cùng mã sự kiện. Bảng kê phải nhận diện đây là cùng một lần giao và cùng khoản thu, không tăng nghĩa vụ thu lên 1.400.000 đồng.

Trong kỳ đối soát giả định, tuyến giao mới nộp về 880.000 đồng, có chứng từ hợp lệ. Không có phí được phép cấn trừ hoặc hoàn tiền trong kỳ.

| Chỉ tiêu | Số tiền | Ý nghĩa |
|---|---:|---|
| COD theo ba vận đơn đã xuất | 1.200.000 đồng | Tổng phạm vi được giao thu, chưa phải toàn bộ đã đến hạn thu theo giao thành công |
| COD phải thu theo kết quả giao thành công | 900.000 đồng | A1 500.000 + B1 400.000 |
| Thực thu có bằng chứng | 900.000 đồng | Khách đã nộp đủ cho phần giao thành công |
| Đã nộp về có chứng từ | 880.000 đồng | Tiền thực nhận trong kỳ |
| Còn phải nộp | 20.000 đồng | Ngoại lệ ở khâu nộp tiền, cần giao người đối soát |
| Phần COD gắn K-A2 chưa giao thành công | 300.000 đồng | Không tự quy thành thiếu tiền thu của lần giao thất bại |

Khoản 20.000 đồng không phải bằng chứng khách trả thiếu, bởi thực thu đã được xác nhận là 900.000 đồng. Nếu chỉ biết đã nộp 880.000 mà chưa có bằng chứng thực thu, chưa đủ dữ kiện để kết luận lệch ở khâu thu hay khâu nộp. Trạng thái giao thành công và trạng thái đã nộp đủ COD phải được theo dõi độc lập, có liên kết để truy trách nhiệm.

### 3.9. Vì sao chọn thiết kế này?

| Lựa chọn thiết kế | Lý do nghiệp vụ | Cách kiểm chứng đầu ra |
|---|---|---|
| Phân bổ theo P17 và kiểm tra ngưỡng chia giao trước khi tạo nhiệm vụ | Bấm nhanh hơn không được đảo cam kết ưu tiên; cấp B3 cũng chưa tạo được đợt giao đầu hợp lệ | Quyết định duyệt A8/B4, tổng 12; B còn mở 3 và không nhận thêm quyền giữ từ bản gửi lại |
| Giữ định danh gốc và xét điều kiện trước của sự kiện | Số lần truyền tin không phải số lần lấy; bản đóng gói đến sớm không chứng minh hàng đã lấy đủ | Bốn sự kiện lấy duy nhất tác động tổng 12; R04/R07 không tăng lượng; R05 chờ R06 được xác minh |
| Tách kết quả đợt, nhu cầu đơn, kiện và lần giao | Cùng số 3 có thể là nhu cầu chưa cấp của B hoặc hàng A đã xuất nhưng chưa giao; trách nhiệm xử lý khác nhau | Biên bản W17 hoàn tất 12/12 vẫn giữ B mở 3; K-A2 do tuyến giữ, không đẩy về thiếu lấy |
| Đối chiếu COD giao thu, phải thu, thực thu và đã nộp riêng | Tránh biến khoản chưa giao thành công thành nợ khách hoặc che chênh lệch nộp tiền | Bảng kê 1.200.000; phải thu/thực thu 900.000; đã nộp 880.000; còn phải nộp 20.000 đồng |

Nhánh biên quan trọng là R06 không đủ bằng chứng hoặc xung đột với nội dung kiện: không được dùng phép cân tổng 12 để tự chấp nhận. Giữ EV-PB chờ, chặn bàn giao K-B1, giao trưởng ca kiểm đếm KHAY-B và đối chiếu thiết bị/người thực hiện; chỉ xử lý tiếp sau kết luận có dấu vết. Khi đó chưa đủ điều kiện đóng W17 theo quy ước của bài, dù A đã lấy đủ 8. Đây là điểm kiểm soát vật lý, không phải yêu cầu lựa chọn một công nghệ đồng bộ cụ thể.

## 4. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

### 4.1. Bộ quy tắc rút ra từ tình huống

| Mã | Quy tắc | Bằng chứng kiểm tra |
|---|---|---|
| QT01 | Chỉ 12 hộp đủ điều kiện được xét phân bổ | Ảnh chốt tồn theo vị trí và tình trạng chất lượng |
| QT02 | Phân bổ phải tuân P17, không vượt tồn hợp lệ | Quyết định A8/B4 và lịch sử xét yêu cầu |
| QT03 | Đợt giao đầu của B không được cấp dưới ngưỡng 4 khi chưa đổi thỏa thuận | Điều kiện chia giao của B và phê duyệt nếu có |
| QT04 | Bản gửi lại cùng sự kiện không tăng lượng lấy | EV-B1, EV-B2 và kết quả xử lý từng bản nhận |
| QT05 | Chưa xác minh đủ lượng thì chưa cho bàn giao kiện liên quan | Quan hệ nhiệm vụ, nội dung kiện và trạng thái chờ EV-PB |
| QT06 | Đóng đợt không tự đóng phần chưa phân bổ | W17 hoàn tất, B vẫn còn nhu cầu mở 3 |
| QT07 | COD gắn với hàng và kết quả giao phù hợp | Bảng kê kiện, bằng chứng giao và sổ thu tiền |
| QT08 | Lệch COD phải phân loại thu hay nộp trước khi giao xử lý | Bằng chứng thực thu, chứng từ nộp và khoản đối chiếu |

### 4.2. Các ca nghiệm thu trọng tâm

**Ca 1: Hai yêu cầu cùng nhìn thấy lượng tồn cũ.** Cho trước A cần 8, B cần 7, tồn đủ điều kiện 12 và P17 đã duyệt. Khi hai yêu cầu được gửi gần nhau, kết quả cuối cùng là A8/B4, tổng giữ 12, B còn mở 3. Không có khoảng nào hai xác nhận có hiệu lực cùng cấp tổng 15, và người vận hành nhìn thấy lý do B chỉ được cấp 4.

**Ca 2: Gửi lặp EV-B1.** Cho trước NV-B1 có kế hoạch 4 và EV-B1 đã ghi nhận 2. Khi gửi lại cùng sự kiện với cùng nội dung, lượng đã lấy vẫn 2, phần nhiệm vụ còn lại vẫn 2 và nhật ký cho biết bản lặp không tạo tác động mới. Nếu cùng định danh nhưng nội dung khác, phải báo xung đột để kiểm tra, không coi là lặp hợp lệ.

**Ca 3: Xác nhận đóng gói đến trước bằng chứng lấy cuối.** Cho trước máy chủ mới xác minh B2/4. Khi EV-PB khai kiện B có 4 đến trước EV-B2, kiện bị chặn bàn giao và có lý do rõ ràng. Khi EV-B2 hợp lệ được chấp nhận, EV-PB được xét lại; chỉ một kiện B được công nhận, lượng lấy cuối là 4 và không mất dấu việc xử lý muộn.

**Ca 4: Đóng đợt sau đối soát.** Cho trước ba nhiệm vụ đã lấy đủ, ba kiện khớp tổng 12 và bàn giao có xác nhận. Khi đóng W17, đợt được ghi hoàn tất, nhưng dòng nhu cầu của B vẫn còn 3 chưa phân bổ cùng người theo dõi. Không có vận đơn hoặc COD mới cho 3 hộp này.

**Ca 5: Một trong hai kiện của A giao không thành công.** Cho trước K-A1 giao đủ và K-A2 không giao được. Khi tổng hợp đơn A, kết quả là giao thành công 5/8, không phải giao đủ 8/8. Số đã lấy trong W17 vẫn là 8 và kiện K-A2 vẫn có bên chịu trách nhiệm giữ hàng.

**Ca 6: Thu đủ nhưng nộp thiếu.** Cho trước COD phải thu 900.000, thực thu 900.000 và chứng từ nộp 880.000. Khi đối soát, ghi còn phải nộp 20.000 cho tuyến chịu trách nhiệm; không chuyển thành khoản khách còn nợ và không đổi kết quả giao thành công thành thất bại chỉ để cân tiền.

## 5. Biến thể để kiểm tra độ vững của phương án

Các biến thể dưới đây độc lập với nhau, không cộng dồn vào số liệu lời giải chính.

### 5.1. Biến thể A: B không cho phép giao một phần

Giữ tồn 12 và A được cấp đủ 8. Nếu B yêu cầu giao đủ 7 trong một lần, 4 hộp còn lại chưa đủ điều kiện cấp thành đợt giao cho B. Không được tự đổi B sang cho phép chia giao. Tùy chính sách đã duyệt, 4 hộp có thể được giữ chờ có hạn hoặc còn khả dụng cho nhu cầu khác; người học phải nêu rõ lựa chọn và người phê duyệt, không để khái niệm “để dành” không có trạng thái kiểm soát.

### 5.2. Biến thể B: Đếm thực tế L02 chỉ có 4 hộp

Đây là tình huống khác với nhật ký ngoại tuyến: sau kiểm đếm, tổng hàng đủ điều kiện thực tế chỉ còn 11, không phải 12. Kế hoạch 12 không còn khả thi. Phải chặn phần bị ảnh hưởng, xác định vị trí và nhiệm vụ nào chưa lấy, lập ngoại lệ chênh lệch 1 và xin quyết định phân bổ lại.

Nếu A vẫn phải nhận 8 thì B chỉ còn 3, dưới ngưỡng giao một phần 4. Không được xác nhận B4, không dùng hàng Q01 để bù và không giữ nguyên nhãn “sẵn sàng giao” cho B3. Một hướng là tạm dừng B, giữ riêng hàng đã lấy và xin phương án bổ sung hoặc thay đổi thỏa thuận. Nếu quyết định trả hàng của B về khả dụng, phải kiểm đếm và bàn giao vật lý trước khi giải phóng tương ứng.

### 5.3. Biến thể C: Khách B hủy phần 3 chưa được phân bổ

Nếu yêu cầu hủy có thẩm quyền được xác nhận, có thể đóng phần nhu cầu mở 3 theo lý do hủy. Không điều chỉnh số lấy của W17 từ 4 thành 7, không hoàn nhập 3 hộp chưa từng xuất và không tạo khoản hoàn COD cho phần chưa thu. Hồ sơ phải giữ được yêu cầu ban đầu 7, đã đáp ứng 4, hủy 3 và bằng chứng quyết định.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng tổng vật lý 14 để cấp cho A8/B6 | Bỏ qua Q01 và D01; nhiệm vụ được cấp không thể thực hiện bằng hàng hợp lệ | Chốt tồn theo vị trí và tình trạng; chỉ xét 12 hộp đủ điều kiện, ra phương án A8/B4 theo P17 |
| Cấp B7 vì yêu cầu B đến trước màn hình A | Lấy thứ tự truyền tin thay chính sách ưu tiên, dù tổng giữ có thể chưa vượt tồn | Kiểm tra quyết định trên cùng trạng thái tồn có hiệu lực và P17; ghi rõ A8/B4, lý do từ chối phần B vượt 4 |
| Cộng mọi bản nhận quét thành 16 hộp đã lấy | R04/R07 là gửi lại, không phải thao tác lấy mới; lượng lấy vượt phân bổ và gây bàn giao khống | Nhóm theo sự kiện gốc và đối chiếu nội dung; chỉ công nhận EV-A1, EV-A2, EV-B1, EV-B2, tổng 12 |
| Công nhận kiện B4 ngay khi R05 về | Xác nhận đóng gói đã đến trước bằng chứng lấy đủ; che khoảng thiếu chứng cứ ngoại tuyến | Giữ EV-PB chờ và chặn bàn giao; chỉ xét lại sau EV-B2 hợp lệ, kiểm tra vẫn chỉ có một kiện B |
| Hủy NV-B1 rồi giải phóng toàn bộ 4 khi 2 hộp đã nằm ở khay | Trạng thái hủy không trả hàng vật lý về nguồn; phần đang giữ có thể bị cấp lần hai | Xác minh lượng và người giữ từng phần, kiểm đếm/bàn giao về nguồn trước khi giải phóng lượng tương ứng |
| Đóng B vì nhiệm vụ lấy đạt 4/4 | Trộn mẫu số nhiệm vụ với nhu cầu 7 của đơn; bỏ quên phần chưa phân bổ | Đóng nhiệm vụ 4/4 nhưng giữ nhu cầu B mở 3, có nguyên nhân, người theo dõi và mốc phản hồi |
| Báo khách thiếu 320.000 vì 1.200.000 giao thu trừ 880.000 đã nộp | Trộn khoản chưa giao thành công với chênh lệch nộp tiền; giao sai trách nhiệm xử lý | Tách 300.000 gắn kiện A2 chưa giao và 20.000 còn phải nộp từ 900.000 thực thu; giữ chứng từ đối chiếu riêng |

## Bài thực hành

Bốn bài độc lập; không cộng dồn thay đổi của bài trước vào bài sau. Mọi mã và số liệu là dữ liệu giả định của từng bài.

### Bài 1: Lập bảng phân bổ và trạng thái

**Đầu vào:** L01 có 7 hộp đủ điều kiện, L02 có 5; Q01 có 1 hộp chờ chất lượng, D01 có 1 hộp hỏng. Chưa có phân bổ trước. A cần 8, B cần 7; chính sách đã duyệt cấp đủ A trước, B được chia giao với đợt đầu ít nhất 4. Chưa phát sinh lấy hoặc xuất hàng.

**Đầu ra yêu cầu:** Lập bảng phân bổ A/B và phần nhu cầu còn mở, kèm nguồn lấy ưu tiên L01 trước L02. Tính khả dụng mới từng vị trí nguồn sau phân bổ. Chọn và giải thích hai phát biểu sai trong bốn câu: “A đã giao đủ”; “B còn nhu cầu mở 3”; “khả dụng nguồn bằng 0”; “kho vật lý chỉ còn 2 hộp”.

### Bài 2: Xử lý nhật ký quét

**Đầu vào:** Kế hoạch lấy A8/B4. Máy chủ nhận lần lượt R01=EV-A1 lấy A7, R02=EV-A2 lấy A1, R03=EV-B1 lấy B2, R04=gửi lại EV-B1 cùng nội dung, R05=EV-PB khai kiện B4, R06=EV-B2 lấy B2, R07=gửi lại EV-B2 cùng nội dung. Mỗi lượng lấy là lượng tăng thêm. EV-B2 xảy ra trước EV-PB tại hiện trường, chỉ truyền về muộn; bằng chứng người, khay, nhiệm vụ và số lượng đều đã xác minh khớp. Không có xung đột khác.

**Đầu ra yêu cầu:** Tính kết quả sai nếu cộng mọi dòng lấy; tính lượng đúng và liệt kê các sự kiện lấy được tác động. Quyết định cho EV-PB tại R05 và sau R06, nêu lý do và điều kiện không tạo kiện thứ hai.

### Bài 3: Sửa báo cáo cuối ngày

**Đầu vào:** W17 đã lấy, đóng gói và bàn giao đủ 12/12. A đặt 8, tách K-A1=5 và K-A2=3; A1 giao đủ, A2 giao thất bại và tuyến còn giữ. B đặt 7, K-B1=4 đã giao đủ, còn 3 chưa phân bổ. Mỗi hộp 100.000 đồng, không trả trước/phí/giảm giá. Thực thu có chứng từ 900.000 đồng, đã nộp 880.000; không cấn trừ hoặc hoàn tiền. Báo cáo đang ghi: “W17 hoàn tất, cả A và B đã xong; COD thiếu 320.000 đồng do khách chưa trả”.

**Đầu ra yêu cầu:** Viết lại báo cáo theo ba trục hàng kho, giao nhận, tiền. Chỉ rõ hai phần “còn 3” do ai theo dõi và phân loại khoản 300.000 khác khoản 20.000 thế nào.

### Bài 4: Thiết kế xử lý thiếu thật và điều kiện mở lại

**Đầu vào:** Đợt độc lập W18 đã lập dự kiến A8/B4 từ L01=7 và L02=5. Trước khi lấy, kiểm đếm xác minh L02 thực tế chỉ có 4; không có sự kiện ngoại tuyến, không có hàng đang ở khay và không có nguồn thay thế. Q01 có 1 hộp chờ chất lượng, D01 có 1 hộp hỏng, đều bị loại trừ. A cần 8, B cần 7; chính sách vẫn cấp đủ A trước, B được giao đợt đầu ít nhất 4. Chưa có phê duyệt thay ngưỡng. Trưởng ca được xử lý chênh lệch; điều phối đơn theo dõi cam kết khách.

**Đầu ra yêu cầu:** Lập quyết định tạm chặn, phương án số lượng hợp lệ và hồ sơ trách nhiệm. Trong đáp án của mình, chọn rõ cách quản lý 3 hộp hợp lệ còn lại: giữ có kiểm soát cho B hoặc để khả dụng theo quyết định trưởng ca, không coi là kiện sẵn sàng xuất. Viết ba tiêu chí Given–When–Then cho chặn B3, không dùng Q01 bù và chỉ mở lại sau quyết định/đủ điều kiện.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** A nhận 8 gồm L01:7 và L02:1; B nhận L02:4, còn mở 3; tổng cấp 12. L01 và L02 đều có khả dụng mới 0, nhưng nguồn vẫn chứa 12 hộp trước khi lấy. Hai câu sai là “A đã giao đủ” và “kho vật lý chỉ còn 2 hộp”: phân bổ chưa chứng minh lấy hay giao; tổng vật lý vẫn 14 gồm 12 đủ điều kiện và 2 bị loại trừ. B4 đạt đúng ngưỡng giao đầu, không cần tự đổi thỏa thuận.

2. **Bài 2:** Cộng sai là `7 + 1 + 2 + 2 + 2 + 2 = 16`. Các tác động duy nhất là EV-A1:7, EV-A2:1, EV-B1:2, EV-B2:2, tổng 12. R04/R07 không thêm lượng vì là bản truyền lại cùng sự kiện và nội dung. Tại R05, B mới xác minh 2/4 nên EV-PB chờ, chưa được bàn giao. Sau R06 hợp lệ, B đạt 4/4; xét lại EV-PB với định danh cũ và nội dung kiện khớp bằng chứng thì công nhận một kiện B4. Không tạo xác nhận đóng gói mới không liên kết, vì việc xét lại không phải lần đóng kiện thứ hai.

3. **Bài 3:** Báo cáo đúng: “W17 hoàn tất lấy và bàn giao 12/12, ba kiện. A giao thành công 5/8; K-A2 chứa 3 hộp chưa giao thành công, tuyến giao giữ và điều phối giao nhận xử lý tiếp. B giao thành công 4/7; phần chưa phân bổ 3 do điều phối đơn hàng theo dõi bổ sung. COD giao thu 1.200.000; phải thu theo phần giao thành công 900.000, thực thu đủ 900.000, đã nộp 880.000, còn phải nộp 20.000 đồng.” Khoản 300.000 gắn K-A2 chưa giao thành công không phải bằng chứng khách thiếu tiền; khoản 20.000 là chênh lệch nộp từ tiền đã thu, cần người đối soát tuyến. Không có cơ sở quy 320.000 thành nợ của khách hoặc đổi số đã lấy của A xuống 5.

4. **Bài 4:** Chặn kế hoạch B4 và mở ngoại lệ chênh lệch L02 thiếu 1; trưởng ca xác nhận/ghi quyết định điều chỉnh số tồn và phân bổ, không xóa dấu vết dự kiến 12. Sau kiểm đếm, đủ điều kiện thực tế 11; A8 có thể lấy L01:7 và L02:1, còn L02:3. Chọn giữ 3 có kiểm soát cho B theo quyết định trưởng ca, ghi rõ là giữ chờ chưa phát hành nhiệm vụ/kiện giao đầu, không phải B đã được đáp ứng 3; B vẫn cần 7 chưa xuất. Ghi vị trí, người chịu trách nhiệm và mốc xét lại do điều phối xác nhận, không giữ vô thời hạn. Có thể chọn để 3 khả dụng nếu có quyết định rõ và giải phóng phân bổ cũ nhất quán; không được vừa giữ B vừa cho đơn khác dùng. Ba tiêu chí mẫu:
   - **Given** A8 đã được bảo đảm và chỉ còn 3 hợp lệ, **When** yêu cầu xác nhận B sẵn sàng xuất đợt đầu, **Then** từ chối vì dưới ngưỡng 4, không sinh kiện/vận đơn/COD cho B3.
   - **Given** Q01 vẫn chờ chất lượng và D01 hỏng, **When** đề nghị dùng một hộp loại trừ để ghép B4, **Then** chặn và giữ trạng thái hàng; chỉ có tồn hợp lệ sau quyết định chất lượng tương ứng mới được xét.
   - **Given** B đang giữ chờ 3 và chưa thay ngưỡng, **When** bổ sung một hộp đã xác minh đủ điều kiện và được trưởng ca phê duyệt phân bổ lại, **Then** chỉ mở nhiệm vụ B4 sau đối soát nguồn và quyền giữ không trùng; B còn nhu cầu 3 chưa phân bổ. Nếu chưa có hộp bổ sung hoặc thay đổi thỏa thuận được duyệt thì tiếp tục chặn, giao điều phối cập nhật cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Khi phân bổ đúng chính sách làm khả dụng nguồn bằng 0, có thể kết luận hàng đã rời kho không? Vì sao?
2. Một sự kiện gửi lại cùng định danh nhưng đổi số lượng có được trả kết quả cũ như bản lặp hợp lệ không?
3. Vì sao thời điểm máy chủ nhận thông điệp không đủ để quyết định thứ tự chuyển trạng thái nghiệp vụ?
4. Ai phải quyết định khi hai đơn có cùng hạn bàn giao nhưng chính sách chưa quy định tiêu chí tiếp theo?
5. Khi nào hủy nhiệm vụ lấy mới cho phép cấp lại phần hàng của nhiệm vụ đó cho đơn khác?
6. Nếu chỉ có chứng từ đã nộp tiền, chưa có bằng chứng thực thu, có thể kết luận khách trả thiếu hay tuyến nộp thiếu không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Khả dụng bằng 0 chỉ thể hiện không còn lượng nguồn tự do để cấp trong phạm vi xét. Hàng có thể còn tại nguồn do đã phân bổ hoặc đang ở khay; phải có bằng chứng lấy và bàn giao xuất tương ứng mới kết luận từng bước.
2. **Không.** Định danh trùng nhưng nội dung khác là xung đột cần xác minh, không phải truyền lại nguyên bản. Tự cộng lượng mới hoặc im lặng trả kết quả cũ đều có thể che sai khác giữa hiện trường và sổ.
3. **Vì thông điệp có thể truyền lại hoặc đến muộn do mất kết nối.** Phải xét sự kiện gốc, bằng chứng phát sinh và điều kiện trước; thời điểm nhận muộn không tự cho quyền ghi đè trạng thái đã có.
4. **Cấp có thẩm quyền theo chính sách của chủ hàng/trưởng ca phải bổ sung quyết định.** BA ghi điểm chặn, tiêu chí cần phê duyệt và dấu vết áp dụng, không tự chọn theo tên đơn hay người bấm nhanh vì đó là thay chính sách phân bổ.
5. **Sau khi xác định vị trí, số lượng, tình trạng và quyền sử dụng của phần hàng được giải phóng.** Nếu hàng đã vào khay, cần kiểm đếm và bàn giao vật lý về vị trí hợp lệ rồi cập nhật nhất quán. Nút hủy nhiệm vụ không tự di chuyển hàng hay xóa trách nhiệm giữ hàng.
6. **Chưa thể kết luận khâu lệch.** Cần đối chiếu khoản phải thu theo kết quả giao, bằng chứng thực thu và chứng từ nộp trong cùng phạm vi. Chênh lệch giữa kế hoạch giao thu và tiền đã nộp có thể gồm hàng chưa giao thành công, không mặc định là nợ khách hay tiền tuyến giữ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số lượng đã nêu rõ đang đo nhu cầu, tồn nguồn, phân bổ, đã lấy, đã đóng kiện hay đã giao.
- [ ] Hàng bị loại trừ không bị dùng để bù thiếu khi chưa có quyết định hợp lệ.
- [ ] Chính sách ưu tiên có người phê duyệt và được áp dụng cả khi yêu cầu đến đồng thời.
- [ ] Tổng phân bổ không vượt lượng đủ điều kiện; bản gửi lại không tạo giữ chỗ mới.
- [ ] Người lấy biết vị trí, SKU, lượng cần lấy và khay đích của từng nhiệm vụ.
- [ ] Bản quét lặp, đến muộn và ngoại tuyến có kết quả xử lý riêng, giữ được dấu vết.
- [ ] Chưa đủ bằng chứng thì phần hàng liên quan chưa được bàn giao, không được bù bằng bản quét giả.
- [ ] W17 được đóng theo nhiệm vụ đã giao; B vẫn được theo dõi phần nhu cầu mở 3.
- [ ] Mỗi kiện và vận đơn truy được về đúng phần hàng của đơn, cùng bên đang giữ hàng.
- [ ] Bằng chứng giao, thực thu và nộp COD được đối chiếu riêng trước khi kết luận lệch tiền.

Hoàn tất một đợt lấy hàng không có nghĩa là làm cho mọi dòng báo cáo cùng hiện chữ “xong”. Kết quả đáng tin cậy là biết chính xác 12 hộp đã đi đâu, vì sao 3 hộp của B còn mở, bằng chứng nào cho phép chuyển bước và ai chịu trách nhiệm cho phần hàng hoặc tiền còn chưa kết thúc.

## Tài liệu tham khảo

- [Microsoft Learn — Wave creation and processing](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/wave-processing): Tra cứu cách nhóm, xử lý và phát hành đợt để tạo công việc lấy hàng, giúp phân biệt phạm vi đợt với các bước hoàn tất đơn tiếp theo.
- [Microsoft Learn — Automatic rewaving of nonallocated shipment lines](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/auto-rewave-shipments): Tra cứu cách theo dõi dòng chưa được phân bổ và xét lại khi có tồn; không đồng nhất việc kết thúc một đợt với xóa nhu cầu chưa đáp ứng.
- [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): Tra cứu ý nghĩa sự kiện truy xuất theo đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ khi thiết kế nhật ký quét và bàn giao.

Các nguồn dùng để đối chiếu khái niệm vận hành và bằng chứng. Chính sách P17, ngưỡng chia giao, định danh sự kiện và quy tắc COD trong bài là giả định đã công bố, không phải chính sách mặc định hoặc yêu cầu bắt buộc của các nguồn.
