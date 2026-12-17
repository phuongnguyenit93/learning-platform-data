# Xử lý trễ chuyến làm mất kết nối với chuyến tiếp theo

> **Trọng tâm bài học:** Xác định từng kiện có kịp mốc đóng nhận của chuyến nối hay không, rồi chọn phương án dựa trên cả năng lực kho và ca phát phía sau. **Nguyên tắc cốt lõi:** Tách dự báo khỏi kết quả thực hiện; chỉ xác nhận đã bàn giao khi có chứng cứ hợp lệ, không dùng quyết định đổi chuyến để thay thế vị trí thật của hàng.

## Mục tiêu học tập

- Tính khoảng sẵn sàng và biên kết nối từ ETA, thời gian xử lý còn lại và mốc đóng nhận có hiệu lực.
- Khoanh tập kiện bị ảnh hưởng mà không kéo lùi kiện đã xuất hoặc tạo thêm lần giao thất bại.
- So sánh phương án thay thế theo năng lực, thẩm quyền, chi phí và khả năng vào ca phát tiếp theo.
- Thiết kế quy tắc đối soát quét trùng, sự kiện sai thứ tự và bảng kê ngoại tuyến cũ.
- Kiểm chứng tính nhất quán giữa phân bổ chuyến, bàn giao, bằng chứng giao một phần và bảng kê COD.

## Bài toán nghiệp vụ

Một chuyến xe đường trục đến muộn không chỉ làm chậm thời gian đến một kho. Nó có thể làm các kiện hàng không kịp chuyến nối, lỡ ca khai thác tại kho sau và cuối cùng không còn đáp ứng cam kết giao. Xử lý đúng cần trả lời đồng thời: kiện nào thực sự bị ảnh hưởng, hàng đang do ai giữ, còn phương án nào hợp lệ và khi nào phải thay đổi thông tin cho người gửi hoặc người nhận.

Trong bài này, **mất kết nối chuyến** là kiện không hoàn tất các điều kiện tiếp nhận lên chuyến kế tiếp trước mốc đóng nhận của chuyến đó. Khái niệm này khác với mất kết nối mạng của thiết bị quét. Mất mạng có thể làm hệ thống nhận dữ liệu muộn, nhưng không tự chứng minh rằng hàng đã lỡ chuyến.

Ví dụ: xe dự kiến vào kho B lúc 01:10, chuyến B–C đóng nhận lúc 02:00. ETA mới của xe là 01:50. Nếu cần tối thiểu 25 phút để dỡ, đối soát và chuyển hàng ra cửa xuất, kiện chỉ sẵn sàng lúc 02:15. Dù xe đến trước giờ chuyến B–C khởi hành, kết nối vẫn không khả thi theo quy trình hiện hành.

Mục tiêu của BA logistics không phải chỉ thêm một trạng thái “trễ”. Cần mô hình hóa điểm phát hiện, quyền quyết định, năng lực tiếp nhận, luồng bàn giao và chứng cứ đóng sự cố để vận hành có thể cứu kết nối hoặc đổi tuyến mà không mất dấu hàng.

## 1. Xác định đúng đối tượng bị ảnh hưởng

Không được dùng một mã duy nhất thay cho mọi đối tượng trong chuỗi vận chuyển.

| Đối tượng | Vai trò trong bài toán | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của người gửi, có thể gồm nhiều kiện | Một kiện lỡ chuyến không có nghĩa toàn bộ đơn đã lỡ chuyến |
| Kiện hàng | Đơn vị vật lý được quét và bàn giao tại các nút | Kiện cùng đơn không nhất thiết ở cùng vị trí hoặc trên cùng chuyến |
| Vận đơn | Hồ sơ vận chuyển, liên kết các kiện và cam kết dịch vụ theo mô hình của doanh nghiệp | Không mặc định quan hệ một vận đơn bằng một kiện |
| Chuyến | Lần vận hành cụ thể của phương tiện hoặc dịch vụ vận tải theo hành trình | Tuyến B–C có thể có nhiều chuyến; không thể đặt lại chỉ bằng mã tuyến |
| Chặng của kiện | Phần hành trình dự kiến hoặc thực hiện của một kiện trên một chuyến | Đổi chuyến tương lai không được sửa mất chặng đã thực hiện |
| Kết nối | Quan hệ giữa chặng đến và chặng đi tại một nút, với điều kiện thời gian và bàn giao | Xe đến bãi chưa có nghĩa kiện đã sẵn sàng nối chuyến |
| Lần giao | Một lần thực hiện giao tới người nhận cuối | Lỡ chuyến đường trục không phải một lần giao thất bại |

Ví dụ, đơn DH-81 có ba kiện K-81A, K-81B, K-81C cùng vận đơn VD-81. Nếu chỉ K-81C không kịp chuyến tiếp, hệ thống phải giữ được hai sự thật: hai kiện đã đi tiếp, một kiện đang chờ đổi chuyến. Nếu dùng trạng thái đơn hàng để điều khiển trực tiếp tất cả kiện, hệ thống dễ kéo lùi cả hai kiện đã xuất kho hoặc hứa giao đủ khi mới có một phần hàng.

Nên quản lý sự cố theo hai cấp:

- **Sự cố chuyến đến:** ghi nguyên nhân chung, ETA và người điều phối chịu trách nhiệm.
- **Ảnh hưởng từng kết nối hoặc từng nhóm kiện:** xác định chuyến nối, mốc đóng nhận, phương án xử lý và kết quả thực tế.

Một chuyến đến muộn có thể làm lỡ chuyến nối này nhưng vẫn kịp chuyến nối khác. Vì vậy không áp một kết luận chung cho tất cả hàng trên xe.

## 2. Mốc thời gian quyết định kết nối

### 2.1 Không chỉ so ETA với giờ khởi hành

Để đánh giá một kết nối, cần thống nhất ý nghĩa của các mốc:

- **Giờ đến kế hoạch:** lịch dự kiến trước khi phát sinh thay đổi.
- **ETA tại nút:** thời gian dự kiến xe đến điểm đã định nghĩa, ví dụ cổng kho B. ETA phải có nguồn và thời điểm tính.
- **Giờ đến thực tế:** sự kiện xe đến điểm đó, chưa thay thế bằng chứng dỡ hàng.
- **Giờ kiện sẵn sàng chuyển tiếp:** kiện đã được nhận, kiểm tra bắt buộc và đưa vào luồng xuất tiếp.
- **Mốc đóng nhận:** thời hạn kiện phải đạt điều kiện tiếp nhận của chuyến nối. Mốc này có thể sớm hơn giờ xe chạy.
- **Giờ khởi hành thực tế:** sự kiện chuyến rời nút, không phải bằng chứng rằng mọi kiện dự kiến đều ở trên xe.

BA phải hỏi rõ mốc đóng nhận đang áp dụng cho việc gì: hàng có mặt ở khu chờ, quét nhận tại cửa xuất, hoàn thành xếp xe hay chốt bảng kê? Hai bộ phận cùng dùng từ “cutoff” nhưng hiểu khác nhau sẽ tạo ra kết nối khả thi trên màn hình và bất khả thi tại sàn kho.

### 2.2 Công thức đánh giá vận hành

Một mô hình đơn giản, với cùng định nghĩa điểm bắt đầu và kết thúc, là:

```text
Thời điểm sẵn sàng dự kiến
  = ETA tại nút + Thời gian xử lý bắt buộc còn lại

Biên kết nối
  = Mốc đóng nhận đang có hiệu lực - Thời điểm sẵn sàng dự kiến
```

Nếu thời gian xử lý có khoảng biến động, nên tính khoảng sẵn sàng thay vì một con số có vẻ chắc chắn. Ví dụ ETA 01:40, xử lý từ 15 đến 30 phút, đóng nhận 02:00: hàng có thể sẵn sàng trong khoảng 01:55–02:10. Kết nối đang có rủi ro, chưa thể khẳng định toàn bộ hàng sẽ kịp hoặc toàn bộ hàng đã lỡ.

Doanh nghiệp có thể đặt biên an toàn, chẳng hạn 10 phút. Đây là **tham số chính sách của tình huống**, không phải chuẩn chung:

| Điều kiện | Nhận định phục vụ điều phối |
|---|---|
| Biên lớn hơn hoặc bằng biên an toàn | Dự kiến đủ điều kiện, tiếp tục theo dõi |
| Biên không âm nhưng nhỏ hơn biên an toàn | Có rủi ro, chuẩn bị phương án dự phòng |
| Biên âm | Dự báo không kịp theo kế hoạch hiện tại |
| Có bằng chứng kiện chưa được tiếp nhận khi cửa nhận đã đóng | Xác nhận không đạt kết nối đó |
| Dữ liệu quét thiếu hoặc chưa đồng bộ | Chưa đủ chứng cứ kết luận, cần đối soát |

“Dự báo không kịp” và “đã lỡ” phải tách biệt. Dự báo cho phép hành động sớm; xác nhận phản ánh kết quả thực hiện. Nếu sau đó người có thẩm quyền gia hạn đóng nhận và kho tiếp nhận kiện hợp lệ, dự báo trước đó không được biến thành bằng chứng kiện đã lỡ.

### 2.3 Những yếu tố phải được cấu hình rõ

Thời gian xử lý không chỉ là thời gian dỡ cả xe. Nó phụ thuộc cửa nhận, nhân lực, thứ tự dỡ, đối soát bảng kê, kiểm tra bất thường và đường chuyển đến cửa xuất. Hàng đã dỡ trước có thể kịp chuyến trong khi phần còn lại không kịp.

Chỉ dùng thời gian còn lại của các bước chưa thực hiện. Không cộng lại toàn bộ thời gian dỡ xe cho kiện đã được quét nhận và đang ở khu xuất. Đồng thời không bỏ qua bước kiểm tra bắt buộc chỉ để làm cho phép tính “kịp”. Mọi thay đổi luồng khai thác phải thuộc phương án vận hành đã được cho phép.

Lưu thời gian cùng múi giờ hoặc độ lệch múi giờ, đặc biệt khi chuyến đi qua ngày mới hoặc qua các vùng giờ khác nhau. Thời gian thiết bị ghi nhận và thời gian máy chủ nhận sự kiện đều cần thiết khi có mất mạng.

## 3. Phát hiện sớm và khoanh đúng phạm vi

### 3.1 Nguồn tín hiệu

Tín hiệu có thể đến từ ETA cập nhật, lái xe báo điều phối, sự kiện rời kho trước chậm, xe chưa đến quá mốc dự kiến hoặc lượng hàng tồn ở cửa xuất. Nguồn nào cũng cần thể hiện độ mới và khả năng xác minh.

Một cảnh báo hữu ích cần hiển thị ít nhất:

- Chuyến đến, nút trung chuyển và ETA gần nhất, kèm thời điểm cập nhật.
- Chuyến nối cụ thể và phiên bản mốc đóng nhận.
- Danh sách kiện dự kiến nối chuyến, tách kiện đã nhận, chưa nhận và đang thiếu chứng cứ.
- Biên kết nối, số kiện có rủi ro, số kiện dự báo không kịp.
- Cam kết giao có thể bị ảnh hưởng và thời hạn phải quyết định.
- Người đang xử lý để tránh nhiều điều phối viên cùng đổi chuyến một nhóm hàng.

Không chỉ cảnh báo “xe trễ 40 phút”. Trễ 40 phút nhưng còn ba giờ đệm khác hoàn toàn trễ 10 phút khi chỉ còn 5 phút để đóng nhận.

### 3.2 Danh sách ảnh hưởng là một ảnh chụp có phiên bản

Lấy danh sách từ bảng kê chuyến đến, quan hệ kiện–chặng và kế hoạch chuyến nối. Sau đó đối chiếu quét nhận và quét xuất mới nhất. Ghi thời điểm chốt danh sách để người điều phối biết quyết định dựa trên dữ liệu nào.

Một kiện cần được loại khỏi nhóm chờ đổi chuyến nếu đã có bằng chứng xuất hợp lệ trên chuyến nối. Một kiện xuất trên bảng kê nhưng chưa có chứng cứ nhận thực tế không được mặc định đang an toàn trong kho. Nếu có lệch bảng kê, tạo ngoại lệ đối soát bên cạnh sự cố trễ chuyến; hai vấn đề có thể liên quan nhưng không đồng nghĩa.

Khi dữ liệu mới làm thay đổi phạm vi, cập nhật chênh lệch và yêu cầu xem lại các quyết định chưa thực hiện. Không mở lại toàn bộ sự cố hoặc gửi lặp cùng một cảnh báo cho từng bản tin ETA không đáng kể.

## 4. Quy trình xử lý từ cảnh báo đến đóng sự cố

| Bước | Chủ trì | Đầu vào và quyết định | Kết quả cần lưu |
|---|---|---|---|
| 1. Phát hiện | Điều phối vận tải hoặc quy tắc cảnh báo | ETA, thời gian xử lý, mốc đóng nhận | Cảnh báo và tập kiện có nguy cơ |
| 2. Xác minh | Điều phối cùng kho trung chuyển | Nguồn ETA, vị trí hàng, khả năng tiếp nhận | Phạm vi đã kiểm tra, dữ kiện còn thiếu |
| 3. Đánh giá cứu kết nối | Kho trung chuyển và điều phối chuyến đi | Có thể xử lý kịp không, tác động đến chuyến đi | Quyết định giữ kế hoạch, gia hạn có phép hoặc đổi chuyến |
| 4. Chốt phương án thay thế | Người có thẩm quyền điều phối | Năng lực chuyến khác, cam kết dịch vụ, chi phí, luồng kho | Phương án được duyệt và thời hạn hiệu lực |
| 5. Thực hiện | Kho, đơn vị vận tải liên quan | Lệnh điều phối và danh sách kiện phiên bản mới | Quét chuyển khu, bảng kê, bàn giao thực tế |
| 6. Cập nhật ảnh hưởng giao | Chăm sóc khách hàng hoặc bộ phận chịu cam kết | Dự kiến đến kho phát, ca phát, điều kiện giao đủ hoặc giao phần | Dự kiến mới và lịch sử thông báo |
| 7. Đối soát, đóng | Chủ sự cố | Chứng cứ đi tiếp, kiện còn tồn, chênh lệch chi phí | Kết luận từng kiện và nguyên nhân đã phân loại |

Sơ đồ dưới đây áp dụng cho từng nhóm kiện có cùng kết nối và cùng điều kiện xử lý; không chuyển cả xe sang cùng một kết luận khi các kiện có chứng cứ khác nhau.

```mermaid
flowchart TD
    A["Nhận ETA và phiên bản mốc đóng nhận"] --> B["Đối chiếu quét và khoanh tập kiện"]
    B --> C["Tính thời điểm sẵn sàng còn lại"]
    C --> D{"Kết nối hiện tại còn khả thi?"}
    D -->|Có| E["Giữ kế hoạch và theo dõi nhận nối thực tế"]
    D -->|Không hoặc chưa chắc| F["Xác minh với kho và người có quyền gia hạn"]
    F --> G{"Cứu kết nối hợp lệ và được duyệt?"}
    G -->|Có| E
    G -->|Không| H["So sánh chuyến thay thế và ca phát sau"]
    H --> I["Kiểm tra lại chỗ, phiên bản và phê duyệt"]
    I --> J{"Phương án đã có hiệu lực?"}
    J -->|Chưa| K["Giữ người chịu trách nhiệm và mốc đánh giá lại"]
    K --> H
    J -->|Rồi| L["Phát bảng kê mới và thực hiện bàn giao"]
    E --> M["Đối soát bằng chứng theo từng kiện"]
    L --> M
    M --> N{"Mọi kiện đã đi tiếp hoặc có bên nhận ngoại lệ?"}
    N -->|Chưa| K
    N -->|Rồi| O["Chốt kết quả, chuyển ảnh hưởng giao và COD cho bên xử lý"]
```

### 4.1 Cứu kết nối không có nghĩa tùy ý giữ xe

Có thể cân nhắc ưu tiên cửa dỡ, luồng chuyển tiếp nhanh đã được phép hoặc gia hạn đóng nhận trong phạm vi thẩm quyền. Việc giữ chuyến đi phải xét cả hàng đã ở trên chuyến đó và các kết nối phía sau. Cứu 10 kiện nhưng làm hàng trăm kiện khác lỡ ca sau không tự động là phương án tốt.

Trước khi gia hạn cần xác nhận:

1. Người nào có quyền duyệt và giới hạn gia hạn là bao nhiêu?
2. Kho có thực sự hoàn tất nhận và xếp trong khoảng gia hạn không?
3. Chuyến đi còn đáp ứng các ràng buộc vận hành, sức chứa và lịch sau không?
4. Nếu ETA tiếp tục xấu đi thì thời điểm dừng chờ là khi nào?
5. Phương án dự phòng còn giữ chỗ đến lúc nào?

Lưu cả mốc đóng nhận cũ và mới, lý do, người duyệt và thời điểm hiệu lực. Không lùi thời điểm sự kiện để làm cho một lần nhận quá hạn trông như đúng hạn. Gia hạn không miễn kiểm tra, chứng từ hoặc giới hạn an toàn đã áp dụng.

### 4.2 Khi không cứu được kết nối

Có thể chọn chuyến sau cùng tuyến, chuyến qua nút khác hoặc phương án vận tải thay thế đã được phép. Mỗi phương án phải tính đến thời gian dỡ–nhận ở nút sau, lịch phân loại và ca phát cuối. Xe đến sớm hơn không có nghĩa người nhận được giao sớm hơn nếu vẫn lỡ cùng một ca khai thác.

Nếu chưa có phương án, cần một trạng thái chờ có chủ sở hữu và mốc đánh giá lại. “Đang xử lý” vô thời hạn làm kiện biến mất khỏi hàng chờ vận hành.

## 5. Quy tắc chọn và chốt phương án thay thế

### 5.1 Điều kiện hợp lệ trước khi so sánh

Một phương án chỉ được đưa vào so sánh khi:

- Nhận đúng loại hàng thông thường và dịch vụ đang xét.
- Có đường đi và nút bàn giao nằm trong phạm vi được phép.
- Kiện có thể đến điểm nhận trước mốc đóng nhận tương ứng.
- Còn năng lực theo các chiều doanh nghiệp quản lý: số kiện, khối lượng, thể tích hoặc vị trí xếp.
- Có bộ phận nhận bàn giao và bằng chứng nhận theo quy trình.
- Không vi phạm yêu cầu giữ chung kiện, giao đủ hoặc giới hạn đổi tuyến đã thỏa thuận.

Sức chứa phải tính cả chỗ đã giữ cho công việc khác. Không chỉ nhìn chỗ vật lý còn trống rồi phân lại cho nhiều người điều phối.

### 5.2 So sánh theo kết quả cuối chuỗi

| Tiêu chí | Câu hỏi BA cần làm rõ |
|---|---|
| Cam kết dịch vụ | Phương án nào còn giữ được thời hạn giao đã hứa? |
| Mức độ chậm | Nếu đều trễ, thời gian giao dự kiến chênh bao nhiêu? |
| Rủi ro kết nối sau | Có tạo một điểm nghẽn tương tự ở nút tiếp theo không? |
| Tác động hàng khác | Có làm trễ chuyến hoặc chiếm chỗ của nhóm đã được phân bổ không? |
| Chi phí tăng thêm | Ai có quyền duyệt, căn cứ phí nào đã được xác nhận? |
| Khả năng thực thi | Kho có đủ người, cửa và thời gian để chuyển nhóm hàng không? |
| Chứng cứ và trách nhiệm | Ai nhận giữ hàng ở từng bước, chứng từ nào phải đổi? |

Không dùng một quy tắc ngầm “luôn chọn chuyến sớm nhất”. Nếu dịch vụ hoặc khách hàng có ưu tiên, phải xác định căn cứ, giới hạn và cách giải thích cho các trường hợp còn lại. Không tự tạo lời hứa giao mới chỉ từ ETA đến kho trung chuyển.

### 5.3 Giữ chỗ và chuyển kế hoạch phải nhất quán

Về nghiệp vụ, việc chốt lại cần đạt kết quả nhất quán:

1. Kiểm tra lại phiên bản kế hoạch kiện và khả năng tiếp nhận của chuyến mới.
2. Giữ chỗ có thời hạn cho đúng danh sách kiện và lượng tải.
3. Duyệt phương án theo hạn mức.
4. Xác nhận chỗ trên chuyến mới và thay thế phân bổ chưa thực hiện của chuyến cũ.
5. Phát hành bảng kê, chỉ dẫn khu chờ và yêu cầu bàn giao mới.
6. Gỡ giữ chỗ dự phòng không còn dùng; ghi nhật ký quyết định.

BA không cần áp đặt kỹ thuật lưu trữ, nhưng phải yêu cầu: không tồn tại hai phân bổ **đã xác nhận và còn hiệu lực cho cùng chặng tiếp theo của cùng kiện**. Lịch sử phân bổ cũ vẫn được giữ. Nếu một bước thất bại, hệ thống phải cho thấy phương án nào đã có hiệu lực, chỗ nào còn giữ và ai cần xử lý, thay vì báo thành công chung chung.

Tái kiểm tra ngay trước khi chốt. Trong lúc người điều phối xem màn hình, kiện có thể đã được quét lên chuyến cũ hoặc chỗ ở chuyến mới đã bị người khác lấy. Lúc đó không được tự động ghi đè sự thật mới.

## 6. Trạng thái phải phản ánh đúng ý nghĩa nghiệp vụ

Các nhãn dưới đây là mô hình minh họa, cần ánh xạ với bộ trạng thái thực tế của doanh nghiệp.

| Lớp thông tin | Ví dụ nhãn | Chứng cứ hoặc điều kiện chuyển |
|---|---|---|
| Chuyến đến | Dự kiến trễ, đã đến, đang dỡ, đã bàn giao xong | ETA hoặc sự kiện vận hành tương ứng |
| Kết nối của kiện | Có rủi ro, dự báo không kịp, đã được nhận nối, đã lỡ, đã đổi kế hoạch | Tính toán rủi ro tách với quét nhận và mốc đóng nhận |
| Vị trí và người giữ kiện | Trên chuyến đến, tại khu chờ B, đã bàn giao chuyến đi | Sự kiện nhận–giao và đối soát ngoại lệ |
| Phương án xử lý | Đề xuất, giữ chỗ, đã duyệt, có hiệu lực, bị thay thế | Quyết định, phiên bản và kết quả xác nhận năng lực |
| Cam kết giao | Chưa thấy ảnh hưởng, có nguy cơ vi phạm, dự kiến vi phạm, kết quả thực tế | Kế hoạch cuối chuỗi hoặc chứng cứ giao thực tế |

Một kiện có thể đồng thời “tại kho B”, “đã lỡ kết nối cũ” và “đã có kế hoạch chuyến sau”. Đây không phải ba trạng thái cạnh tranh của cùng một trường. Nếu nén chúng vào một chuỗi trạng thái duy nhất, hệ thống khó phân biệt hàng đã đổi tuyến nhưng chưa bàn giao với hàng thực sự đã đi.

Các bất biến cần bảo vệ:

- Không chuyển sang “đã xuất chuyến mới” chỉ vì phương án đã được duyệt.
- Không tạo “giao thất bại” hoặc tăng số lần giao vì trễ đường trục.
- Không chuyển thành “hoàn hàng” chỉ vì không kịp chuyến nối.
- Không làm mất quét nhận thực tế khi hủy phân bổ dự kiến.
- Không đánh dấu sự cố xong nếu vẫn có kiện chưa rõ vị trí hoặc chưa có người tiếp nhận xử lý.
- Không đổi cam kết ban đầu để che vi phạm; lưu riêng cam kết gốc, dự kiến mới và kết quả thực tế.

Có thể đóng phần điều phối sau khi mọi kiện đã có phương án có hiệu lực, nhưng khi đó phải gọi rõ là **hoàn tất lập phương án**, không phải **hoàn tất vận chuyển qua sự cố**. Phần theo dõi thực hiện tiếp tục đến khi có bằng chứng đi tiếp hoặc được chuyển cho một quy trình ngoại lệ có người nhận trách nhiệm.

## 7. Nhật ký quét, quét trùng và dữ liệu đến sai thứ tự

### 7.1 Nhật ký sự kiện là căn cứ, không chỉ màn hình trạng thái cuối

Mỗi sự kiện quét phục vụ đối soát nên có mã sự kiện, mã kiện, loại thao tác, nút, chuyến liên quan, người hoặc thiết bị thực hiện, thời điểm phát sinh và thời điểm hệ thống nhận. Với thay đổi kế hoạch, cần liên kết phiên bản bảng kê hoặc lệnh điều phối mà người thao tác đang dùng.

Nhật ký gốc giúp giải thích một kiện bị ghi “lỡ chuyến” do nhận muộn thật hay do thiết bị đồng bộ muộn. Sửa sai bằng sự kiện điều chỉnh có lý do và người duyệt; không xóa dấu vết ban đầu.

### 7.2 Quét trùng không được chiếm hai chỗ

Thiết bị có thể gửi lại cùng sự kiện sau khi mất mạng. Hệ thống phải nhận diện bản gửi lại theo mã sự kiện ổn định hoặc quy tắc đối soát được thống nhất, không cộng thêm kiện, tải trọng hay số lần bàn giao.

Hai bản quét giống mã kiện nhưng khác thời điểm không tự động là bản trùng. Đó có thể là quét lại để xác nhận vị trí hoặc một hành vi xếp sai chuyến. Nếu kiện đã xác nhận lên chuyến X mà lại bị quét lên chuyến Y cho cùng chặng, phải chặn hoặc đưa vào ngoại lệ, không âm thầm chọn sự kiện đến sau.

### 7.3 Sự kiện đến muộn không được kéo lùi trạng thái thật

Ví dụ, máy chủ nhận sự kiện “đã xuất B” lúc 02:20, rồi lúc 02:25 mới nhận sự kiện “đã vào khu nhận B” phát sinh lúc 01:50. Trạng thái vị trí không được quay lại khu nhận chỉ vì bản tin nhận sau. Sự kiện cũ vẫn cần bổ sung vào lịch sử và có thể thay đổi kết luận về thời gian xử lý.

Nếu bản quét nhận nối phát sinh trước đóng nhận nhưng đồng bộ sau, cần kiểm tra độ tin cậy thời gian thiết bị, bảng kê đã chốt và chứng cứ xếp thực tế. Không tự công nhận đúng hạn chỉ bằng đồng hồ thiết bị; cũng không tự kết luận muộn theo giờ máy chủ nhận. Khi thiếu chứng cứ, giữ ngoại lệ chờ xác minh với chủ sở hữu rõ ràng.

### 7.4 Mất mạng trong lúc đổi chuyến

Khi kho dùng bảng kê hoặc dữ liệu đã tải trước, BA phải xác định thao tác nào được phép tiếp tục ngoại tuyến. Cần giữ mã sự kiện để gửi lại, danh sách công việc cùng phiên bản và cách nhận biết lệnh đổi chuyến chưa đồng bộ.

Nếu kế hoạch đã đổi nhưng máy quét còn giữ chuyến cũ, không được coi một lần quét ngoại tuyến là đủ để xác nhận phân bổ mới trên máy chủ. Khi kết nối lại, phát hiện xung đột, đối chiếu hàng thực tế và sửa bảng kê theo thẩm quyền. Không yêu cầu nhân viên quét giả một thao tác bàn giao chưa xảy ra để làm sạch dữ liệu.

## 8. Sản phẩm mẫu: chỉ một phần kiện kịp chuyến

### 8.1 Dữ kiện giả định

Đây là ví dụ học tập độc lập, không phải lịch vận tải hay chính sách của một doanh nghiệp cụ thể. Mọi thời điểm cùng ngày D và cùng múi giờ.

- Chuyến T-AB đi từ A đến B, giờ đến kế hoạch 01:00, mang 120 kiện cần nối chuyến T-BC1.
- T-BC1 đóng nhận lúc 01:50, khởi hành kế hoạch 02:10. Quy ước đóng nhận là kiện đã được quét tiếp nhận tại cửa xuất và đủ điều kiện lên chuyến.
- Lúc 00:35, ETA mới của T-AB là 01:35. Thời gian đến khi sẵn sàng được ước tính 20–35 phút; biên an toàn cấu hình là 10 phút.
- Kho và điều phối xác minh không được gia hạn T-BC1 do ràng buộc vận hành phía sau.
- Thực tế xe vào B lúc 01:33. Kho xử lý được 40 kiện và quét tiếp nhận hợp lệ vào T-BC1 trước 01:50. Có đủ bằng chứng xếp và bảng kê xuất cho 40 kiện này.
- 80 kiện còn lại hoàn tất tiếp nhận tại B lúc 02:00, do kho B giữ. Kho xác nhận có thể đưa nhóm này ra cửa xuất và hoàn tất điều kiện tiếp nhận chuyến thay thế trước 02:30.
- Chuyến sau T-BC2 đóng nhận 04:00, khởi hành 04:30, dự kiến đến C lúc 08:30; còn chỗ đã xác minh cho 100 kiện và đủ tải trọng, thể tích cho nhóm đang xét.
- Tại C, thời gian cần để sẵn sàng phân cho tuyến phát là 45 phút. Ca phát đóng nhận lúc 09:00, ca kế tiếp lúc 13:00.
- Một chuyến tăng cường T-BCX đã được phép khai thác, đóng nhận tại B lúc 03:00, khởi hành 03:30 và dự kiến đến C lúc 07:45; còn chỗ phù hợp cho 30 kiện. Mức phí tăng thêm cần người có thẩm quyền duyệt, ví dụ này không giả định phí bằng không.

### 8.2 Đánh giá lúc phát hiện

Tại 00:35, thời điểm sẵn sàng dự kiến là 01:55–02:10, muộn hơn mốc 01:50 từ 5 đến 20 phút. Cảnh báo phải là dự báo không kịp theo kế hoạch, kèm khoảng ước tính. Chưa được kết luận 120 kiện đã lỡ vì xử lý thực tế có thể khác nhau giữa từng kiện.

Kho chuẩn bị khả năng tiếp nhận nhóm đến muộn, điều phối xem chuyến thay thế và giữ phương án trong thời hạn phù hợp. Không thay bảng kê xuất của toàn bộ 120 kiện chỉ từ dự báo.

### 8.3 Kết luận sau đóng nhận

Sau khi đối chiếu chứng cứ:

- 40 kiện đã đạt kết nối T-BC1; không đưa chúng vào nhóm đổi chuyến.
- 80 kiện không đạt kết nối cũ và đã có xác nhận tiếp nhận tại B.
- Tổng 40 + 80 = 120, không còn kiện chưa phân loại trong phạm vi ví dụ.

Nếu còn một kiện không có quét nhận B và cũng không có quét xuất, tổng phải có thêm nhóm “chưa xác minh”, không ép kiện đó vào nhóm 80 chỉ để đủ số. Bảng kê dự kiến không thay thế xác nhận vị trí thực tế.

### 8.4 Không chỉ nhìn giờ xe đến C

Với T-BC2, 08:30 + 45 phút = 09:15, muộn hơn mốc ca phát 09:00 là 15 phút. Hàng phải chờ ca 13:00 theo dữ kiện hiện có.

Với T-BCX, 07:45 + 45 phút = 08:30, sớm hơn mốc 09:00 là 30 phút. Phương án này có khả năng giữ ca phát sớm, nhưng chưa chứng minh chắc chắn giao đúng hẹn tại người nhận. Cần kiểm tra kế hoạch tuyến phát và thời hạn giao từng vận đơn.

Nếu có 30 kiện đủ điều kiện ưu tiên và được duyệt phí tăng cường, có thể phân 30 kiện sang T-BCX và 50 kiện sang T-BC2. Đây là một phương án giả định có điều kiện, không phải quyết định tự động. Khi chưa có duyệt phí, không báo 30 kiện đã được cứu ca.

Các phép đối soát khi phương án được xác nhận:

```text
Kiện nối chuyến cũ:          40
Kiện chuyển sang tăng cường: 30
Kiện chuyển sang chuyến sau: 50
Tổng:                      120

Chỗ T-BCX còn lại: 30 - 30 = 0 kiện
Chỗ T-BC2 còn lại: 100 - 50 = 50 kiện
```

Số chỗ còn lại trên chỉ đúng tại thời điểm chốt với các phân bổ khác không đổi. Các chiều tải trọng và thể tích vẫn phải được kiểm tra riêng, không suy ra từ số kiện.

### 8.5 Đơn nhiều kiện và điều kiện giao một phần

Giả sử trong nhóm ảnh hưởng có đơn DH-81 gồm ba kiện cùng vận đơn VD-81. Hai kiện đã đi T-BC1, một kiện còn ở B. Trước khi ưu tiên một kiện hoặc quyết định giao phần đã đến C, cần kiểm tra dịch vụ có cho phép tách không:

- Nếu yêu cầu giao đủ bộ, kho phát phải biết điều kiện chờ đủ, không tạo lần giao cho hai kiện trước chỉ vì chúng đến sớm.
- Nếu được phép giao một phần, mỗi lần giao phải ghi danh sách kiện thực giao, thời điểm, kết quả và bằng chứng giao tương ứng.
- Trạng thái tổng hợp của vận đơn thể hiện còn thiếu kiện; không coi bằng chứng giao hai kiện là bằng chứng giao đủ ba kiện.

Nếu vận đơn có COD, chỉ thu theo phân bổ và thỏa thuận đã được xác nhận. Ví dụ COD toàn vận đơn là 900.000 đồng nhưng chưa có quy tắc phân bổ cho lần giao một phần, nhân viên không được tự chia đều hoặc thu toàn bộ rồi để lần sau thu lại. Cần chốt số phải thu của từng lần giao theo thẩm quyền trước khi phát sinh thu. Bảng kê COD phải cho thấy số phải thu, đã thu, đã nộp và chênh lệch; không xóa khoản chênh lệch bằng việc đổi chuyến.

### 8.6 Bộ đầu ra nghiệp vụ và nhánh hoàn tất minh họa

Để minh họa đến hết phạm vi xử lý trung chuyển, **riêng nhánh này** bổ sung giả định: lúc 02:10 người có thẩm quyền duyệt phí và danh sách 30 kiện ưu tiên được phép tách; chỗ trên cả hai chuyến còn hiệu lực khi xác nhận. Không có hàng thiếu hoặc hư hỏng. Tại 02:25, 30 kiện hoàn tất nhận nối T-BCX; tại 02:28, 50 kiện hoàn tất nhận nối T-BC2. Các lần nhận có chứng cứ xếp và bảng kê khớp; sau đó hai chuyến rời B đúng giờ kế hoạch và có bàn giao hợp lệ. Đây là kết quả giả định để lập mẫu, không phải sự kiện đã có sẵn ở mục 8.1.

**Phiếu quyết định SC-120, phiên bản 2** phải cho ra các nhóm rời nhau sau; bản triển khai phải đính kèm danh sách mã kiện cụ thể, không chỉ lưu số lượng:

| Nhóm và số kiện | Quyết định có hiệu lực | Chứng cứ và người giữ hàng | Kết quả cuối phạm vi trung chuyển |
|---|---|---|---|
| G1: 40 kiện | Giữ T-BC1, không lập phân bổ thay thế | Nhận nối trước 01:50, chứng cứ xếp và bảng kê xuất khớp như mục 8.1 | Đạt kết nối cũ; không nhập lại hàng chờ đổi chuyến |
| GX: 30 kiện | Thay phân bổ chưa thực hiện T-BC1 bằng T-BCX; gắn phê duyệt 02:10 | Kho B giữ đến lúc bàn giao; nhận nối 02:25; bảng kê T-BCX và chứng cứ rời B lúc 03:30 | Đã đi tiếp trên T-BCX; dự kiến sẵn sàng ở C lúc 08:30, còn phải kiểm chứng thực tế |
| G2: 50 kiện | Thay phân bổ chưa thực hiện T-BC1 bằng T-BC2 | Kho B giữ đến lúc bàn giao; nhận nối 02:28; bảng kê T-BC2 và chứng cứ rời B lúc 04:30 | Đã đi tiếp trên T-BC2; dự kiến sẵn sàng ở C lúc 09:15, chuyển kế hoạch sang ca 13:00 |

Khi chốt, phiếu ghi `40 + 30 + 50 = 120`, không có kiện thuộc hai nhóm; chỗ còn lại lần lượt là 0 trên T-BCX và 50 trên T-BC2 với giả định các phân bổ khác không đổi. Phiên bản 2 tham chiếu bảng kê cũ, rút đúng 80 phân bổ chưa thực hiện, giữ nguyên lịch sử 40 kiện đã xuất và chỉ phát bảng kê mới cho GX, G2. Phí tăng thêm tham chiếu hồ sơ duyệt, không ghi số tiền chưa có căn cứ.

**Bộ tiêu chí Given–When–Then bàn giao cho đội kiểm thử:**

| Mã | Given — điều kiện | When — hành động | Then — đầu ra bắt buộc |
|---|---|---|---|
| AC-01 | ETA 01:35, xử lý 20–35 phút, đóng nhận 01:50 | Tính cảnh báo lúc 00:35 | Sẵn sàng 01:55–02:10, biên âm 5–20 phút; chỉ ghi dự báo không kịp |
| AC-02 | 40 kiện đã có bằng chứng T-BC1, 80 kiện được nhận B lúc 02:00 | Chốt tập cần đổi | Tập có đúng 80 kiện; vị trí và chuyến thực hiện của 40 kiện không đổi |
| AC-03 | Danh sách ưu tiên, phê duyệt và chỗ của nhánh này còn hợp lệ | Xác nhận phiên bản 2 | GX có 30 kiện, G2 có 50 kiện, không có phân bổ tiếp theo trùng; chỉ là kế hoạch trước bàn giao |
| AC-04 | Đã có đủ chứng cứ nhận nối, xếp và rời B theo nhánh minh họa | Đối soát từng bảng kê | Ghi đã đi tiếp cho đúng nhóm và người nhận trách nhiệm; không ghi đã giao người nhận |
| AC-05 | Kế hoạch C và quy tắc giao đủ/phần của từng vận đơn đã được xác nhận | Bàn giao ảnh hưởng cho kho C và bộ phận chăm sóc khách hàng | Gửi đúng danh sách, ca dự kiến và giới hạn chắc chắn; giữ cam kết gốc để đo ảnh hưởng |
| AC-06 | VD-81 chưa có phân bổ COD cho lần giao phần | Chuẩn bị phát hai kiện đến trước | Không tự tạo khoản thu; chuyển yêu cầu xác định số phải thu cho bên có quyền, không đánh dấu đã giao đủ |

Chủ sự cố có thể kết thúc **theo dõi thực hiện trung chuyển tại B** khi đối soát đủ ba nhóm và bên nhận đã tiếp nhận công việc còn lại. Phiếu chuyển tiếp cho kho C ghi rõ hai mốc sẵn sàng chỉ là dự kiến; việc giao cuối và COD tiếp tục theo chứng cứ tương ứng. Nếu chưa có bên nhận việc giao đủ/phần hoặc phân bổ COD của VD-81, ghi công việc còn mở, người xử lý và hạn cập nhật; không tuyên bố hoàn tất toàn hành trình.

Ba lựa chọn thiết kế quan trọng:

1. **Danh sách theo kiện, tổng hợp theo vận đơn:** cứu đúng 80 kiện thay vì đổi cả 120; kho C vẫn nhận biết bộ ba kiện VD-81 có thể đến khác chuyến.
2. **Phiên bản quyết định tách khỏi chứng cứ:** duyệt lúc 02:10 không biến thành quét xuất; bộ phận chăm sóc khách hàng không báo đã rời kho khi hàng vẫn do B giữ.
3. **Đánh giá ca phát sau thay vì giờ xe đến:** chuyến 08:30 có vẻ đủ sớm nhưng xử lý 45 phút khiến lỡ 09:00; giữ được ca với GX vẫn không đồng nghĩa đã giữ được hạn giao từng người nhận.

**Nhánh ngoại lệ độc lập:** nếu chỗ T-BCX hết hạn trước 02:10 và không giữ lại được, không dùng duyệt phí để khôi phục chỗ. Nếu sau khi kiểm tra lại T-BC2 vẫn đủ tải cho cả 80 kiện và được phép tách theo kế hoạch này, lập phương án mới cho 80 kiện trên T-BC2, còn 20 chỗ; tất cả 80 dự kiến vào ca 13:00. Hủy giữ chỗ dư và cập nhật ảnh hưởng đã báo. Nhánh này thay thế, không cộng vào kết quả 30/50 ở trên; nếu chưa xác nhận lại được chỗ thì 80 kiện vẫn ở hàng chờ có người chịu trách nhiệm.

## 9. Dữ liệu tối thiểu để vận hành và kiểm toán

| Nhóm dữ liệu | Trường hoặc quan hệ quan trọng | Tác dụng nghiệp vụ |
|---|---|---|
| Sự cố | Mã sự cố, chuyến đến, nút, nguyên nhân, người xử lý, thời điểm mở | Có đầu mối và nhóm được các ảnh hưởng chung |
| Dự báo | ETA, nguồn, thời điểm tính, khoảng xử lý, độ mới | Hiểu căn cứ cảnh báo và khi nào phải tính lại |
| Kết nối | Kiện, chặng đến, chuyến nối, mốc đóng nhận và phiên bản | Truy vết một kiện lỡ kết nối nào |
| Chứng cứ | Sự kiện quét, thời điểm phát sinh/nhận, vị trí, người giữ, bảng kê | Phân biệt đã đến, đã nhận và đã xuất |
| Phương án | Chuyến thay thế, danh sách kiện, chỗ giữ và hạn giữ, thời gian dự kiến | Tránh phân bổ vượt năng lực hoặc dùng giữ chỗ đã hết hạn |
| Phê duyệt | Người duyệt, phạm vi, chi phí, lý do, thời điểm | Kiểm soát gia hạn, ưu tiên và phát sinh chi phí |
| Thực hiện | Bảng kê mới, hủy hoặc thay thế bảng kê cũ, quét bàn giao | Đối chiếu quyết định với hàng thực tế |
| Ảnh hưởng giao | Cam kết gốc, dự kiến mới, ca phát, điều kiện giao đủ/phần | Không biến dự báo thành lời hứa không có căn cứ |
| Liên hệ | Đối tượng cần báo, nội dung, phiên bản dự kiến, thời điểm gửi | Tránh thông báo trùng hoặc mâu thuẫn |
| Kết thúc | Kết quả từng kiện, ngoại lệ chuyển tiếp, người nhận trách nhiệm | Không đóng sự cố khi hàng còn chưa rõ hướng xử lý |

Không sao chép dữ liệu cá nhân không cần thiết vào ghi chú sự cố. Để điều phối chuyển chuyến thường chỉ cần mã kiện, nút, dịch vụ và ràng buộc; thông tin người nhận chỉ hiển thị cho vai trò cần xử lý giao hoặc liên hệ.

## 10. Bàn giao trách nhiệm, thông báo và đối soát cuối chuỗi

### Bàn giao vật lý không đồng nhất với đổi kế hoạch

Điều phối chịu trách nhiệm chốt đường đi, nhưng người giữ kiện chỉ thay đổi khi có bàn giao thực tế theo quy trình. Khi xe đến B nhưng chưa dỡ, không tự ghi kho B đã nhận đủ. Khi kho nhận có thiếu, hư hỏng hoặc sai kiện, phải ghi ngoại lệ và xác định trách nhiệm tiếp nhận; trễ chuyến không được che khuất chênh lệch đó.

Bảng kê thay thế cần tham chiếu bản cũ và chỉ rõ kiện nào bị rút, kiện nào giữ lại. Khi bảng kê đã chốt, việc chỉnh sửa phải theo quyền và có lịch sử. Không tái sử dụng mã bảng kê cũ với danh sách âm thầm thay đổi vì đội bốc xếp có thể đang làm theo bản đã in.

### Thông báo phải giúp bên nhận hành động

Thông tin nội bộ cho kho tiếp theo cần gồm nhóm kiện, chuyến mới, thời gian dự kiến, thay đổi ca tiếp nhận và điều kiện tách hoặc giữ bộ. Thông tin cho bộ phận chăm sóc khách hàng cần gồm ảnh hưởng cam kết, mức độ chắc chắn, phương án và thời điểm cập nhật tiếp theo.

Không phải mọi lần ETA thay đổi đều cần gửi cho người nhận cuối. BA cần xác định ngưỡng ảnh hưởng, đối tượng được nhận thông báo và cách gộp theo vận đơn hoặc đơn hàng. Nếu trước đó đã gửi dự kiến giao, cập nhật phải chỉ rõ phần thay đổi, không gửi các giờ khác nhau đồng thời cho từng kiện mà không giải thích giao một phần.

Thông báo “đã đổi chuyến” chỉ phản ánh kế hoạch nếu chưa có quét xuất. Khi có bằng chứng thực hiện mới có thể báo hàng đã rời kho trên chuyến mới. Mốc cập nhật tiếp theo phải có người chịu trách nhiệm, nhất là khi chưa thể đưa ra dự kiến giao đáng tin cậy.

### Giao hàng và COD là hai dòng đối soát liên quan nhưng khác nhau

Nếu sự cố làm tách ngày giao, bằng chứng giao hàng phải gắn đúng kiện và lần giao, còn bảng kê COD gắn đúng khoản thu. Một kiện đi tiếp thành công không chứng minh đã giao; có bằng chứng giao không chứng minh tiền đã nộp đủ.

Khi có lệch COD, ghi rõ số tiền và nguồn chứng cứ, giao cho bộ phận đối soát xử lý. Không đổi “giao một phần” thành “giao đủ” để khép số, không đánh dấu đã thu chỉ dựa vào trạng thái chuyến và không bù trừ không có căn cứ giữa các vận đơn.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây dùng để kiểm tra quy tắc, màn hình điều phối và dữ liệu đối soát cùng nhau, không chỉ kiểm tra có hiện một nhãn trạng thái.

| Tình huống | Kết quả cần nghiệm thu |
|---|---|
| ETA sớm hơn giờ khởi hành nhưng kiện sẵn sàng sau đóng nhận | Cảnh báo dựa trên mốc đóng nhận và thời gian xử lý; không coi kết nối là khả thi chỉ vì xe chưa chạy |
| ETA thay đổi khi cửa nhận chưa đóng | Có thể điều chỉnh mức rủi ro; không tự ghi đã lỡ hoặc tăng số lần giao |
| Một phần kiện kịp chuyến, phần còn lại không kịp | Giữ nguyên chứng cứ và phân bổ của phần đã đi; chỉ đổi kế hoạch nhóm còn lại |
| Hai điều phối viên cùng chọn chỗ cuối của chuyến mới | Chỉ một phân bổ được xác nhận trong năng lực còn lại; bên còn lại nhận kết quả xung đột rõ ràng |
| Giữ chỗ đã hết hạn trước khi duyệt | Không chốt bằng năng lực cũ; kiểm tra lại hoặc yêu cầu chọn phương án khác |
| Đã duyệt đổi chuyến nhưng chưa bàn giao hàng | Hiển thị kế hoạch mới và vị trí thật riêng biệt; chưa báo đã xuất |
| Thiết bị gửi lại cùng sự kiện quét | Chỉ ghi nhận một tác động nghiệp vụ, không tăng kiện, tải hoặc khoản thu |
| Hai quét xếp cùng kiện lên hai chuyến khác nhau | Phát hiện xung đột; không cho hai chặng tiếp theo cùng có hiệu lực |
| Quét vào khu nhận đến sau quét xuất do đồng bộ chậm | Giữ lịch sử đúng thời điểm phát sinh; không kéo lùi vị trí hiện tại một cách máy móc |
| Quét ngoại tuyến sử dụng bảng kê cũ | Nhận diện sai phiên bản, đối soát hàng thực tế và quyết định xử lý; không tự sửa như thể thao tác theo lệnh mới |
| Có bằng chứng nhận nối muộn đồng bộ nhưng phát sinh trước đóng nhận | Chờ kiểm tra chứng cứ và độ tin cậy thời gian; không chỉ dùng giờ nhận bản tin để kết luận |
| Vận đơn có ba kiện, chỉ hai kiện đến kho phát | Tôn trọng điều kiện giao đủ/phần; không hiển thị đã giao đủ từ bằng chứng hai kiện |
| Giao phần có COD nhưng chưa chốt phân bổ | Không tự chia tiền hoặc cho thu trùng; chuyển việc xác định số phải thu đúng thẩm quyền |
| Có lệch tiền giữa bằng chứng thu và bảng kê nộp | Giữ ngoại lệ đối soát với số tiền, chủ xử lý; không tự xóa khi sự cố chuyến kết thúc |
| Kiện chưa rõ vị trí khi các kiện khác đã đi tiếp | Không đóng hoàn tất toàn bộ; thể hiện kiện chưa xác minh và đầu mối tiếp nhận ngoại lệ |

Một bài kiểm thử đầy đủ nên kiểm cả tổng số kiện, năng lực còn lại, lịch sử phân bổ, người giữ hàng và thông tin thông báo. Nếu giao diện đúng nhưng bảng kê vẫn chứa kiện trên cả hai chuyến, nghiệp vụ chưa đạt.

## 12. Theo dõi hiệu quả mà không tạo động cơ làm sai dữ liệu

Các chỉ số nên phân biệt kết quả dự báo và kết quả thực tế:

- **Tỷ lệ kiện lỡ kết nối:** số kiện không đạt kết nối trên số kiện thuộc tập kế hoạch được chốt ở mốc đo đã định. Báo riêng thay đổi kế hoạch trước mốc để không xóa mẫu số bằng cách đổi chuyến.
- **Độ sớm phát hiện:** khoảng thời gian từ cảnh báo có thể hành động đến mốc quyết định hoặc đóng nhận, dùng cùng quy ước đo giữa các kho.
- **Thời gian chốt phương án:** từ lúc xác nhận cần đổi kế hoạch đến khi phương án có hiệu lực. Tách thời gian chờ phê duyệt và chờ xác nhận năng lực nếu cần xử lý điểm nghẽn.
- **Tỷ lệ cứu kết nối thực tế:** nhóm cảnh báo đã được nhận nối hợp lệ, không phải số kiện chỉ được chuyển trạng thái sang “đã xử lý”.
- **Ảnh hưởng cam kết giao và chi phí tăng thêm:** so kết quả giao với cam kết gốc, đồng thời ghi chi phí đã xác nhận của phương án.
- **Chênh lệch bàn giao và dữ liệu:** kiện thiếu chứng cứ, phân bổ trùng, sự kiện đến muộn hoặc sai phiên bản sau đổi chuyến.

Cần chốt đơn vị đo là kiện, vận đơn hay đơn hàng và không trộn chúng trong cùng tỷ lệ. Tách nguyên nhân chuyến đến trễ, nghẽn khai thác kho, dữ liệu đến chậm và quyết định điều phối muộn. Một chuyến đến đúng giờ nhưng kho không kịp chuyển tiếp không nên bị báo như lỗi vận tải đường trục.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| So ETA 01:50 với giờ xe chạy 02:10 rồi kết luận kịp | Bỏ qua xử lý 25 phút và đóng nhận 02:00; kho nhận kế hoạch không thực hiện được | Tính sẵn sàng 02:15 rồi so với 02:00: biên âm 15 phút; đưa vào dự báo không kịp |
| Đánh dấu cả đơn lỡ chuyến khi một kiện chưa nhận nối | Dùng đơn làm đơn vị vận hành; kéo lùi kiện đã đi hoặc làm sai điều kiện giao đủ | Chốt tập mã kiện và chứng cứ từng kiện; tổng hợp đơn/vận đơn thành còn thiếu, không sửa lịch sử phần đã đi |
| Duyệt phí xong là xác nhận chuyến thay thế dù giữ chỗ đã hết hạn | Nhầm quyền duyệt với năng lực nhận hàng; có thể vượt chỗ hoặc mất cả phương án dự phòng | Kiểm tra lại hạn giữ và năng lực lúc chốt; không còn chỗ thì chọn phương án khác và giải phóng giữ chỗ dư |
| Hiển thị đã rời B ngay khi phát lệnh đổi chuyến | Trộn kế hoạch với bàn giao vật lý; kho sau và khách hàng chờ hàng chưa xuất | Hiển thị riêng phương án có hiệu lực, vị trí và người giữ; chỉ ghi đã xuất khi quét, bảng kê và chứng cứ rời nút đạt quy trình |
| Cộng hai lượt gửi cùng mã sự kiện thành hai kiện hoặc chọn bản tin đến sau làm vị trí cuối | Không đối soát mã sự kiện và thời điểm phát sinh; sai tải, sai tồn và kéo lùi hàng | Bản gửi lại chỉ có một tác động; sự kiện cũ bổ sung lịch sử, xung đột hai chuyến chuyển xác minh thay vì tự ghi đè |
| Máy quét ngoại tuyến dùng bảng kê cũ nhưng hệ thống tự gắn lần quét vào chuyến mới | Bỏ qua phiên bản người thao tác đã dùng; bảng kê số hóa khác hàng thực tế | Giữ nguyên chứng cứ và phiên bản cũ, yêu cầu kho xác minh kiện đang ở đâu, điều chỉnh có quyền; không tạo quét giả |
| Thu toàn bộ COD cho lần giao phần rồi tiếp tục để nguyên khoản phải thu lần sau | Không có phân bổ thu được duyệt; phát sinh thu trùng hoặc che lệch nộp | Chốt khoản phải thu từng lần, gắn biên nhận với bằng chứng giao; đối chiếu phải thu–đã thu–đã nộp, chuyển lệch cho chủ đối soát |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ví dụ mục 8. Chỉ xét hàng thông thường; các mốc trong mỗi bài cùng ngày, cùng múi giờ trừ khi ghi rõ khác ngày.

1. **Tính khoảng kết nối.** Tại kho M, ETA chuyến đến là 10:15; xử lý bắt buộc còn 20–30 phút. Chuyến nối đóng nhận lúc 10:40, xe chạy 11:00, biên an toàn 10 phút. Quy ước sẵn sàng đúng 10:40 vẫn đạt mốc đóng nhận. Hãy tính khoảng sẵn sàng, khoảng biên kết nối và viết một cảnh báo hai câu thể hiện đúng mức chắc chắn; nêu dữ liệu cần xác minh tiếp.

2. **Đối soát phạm vi và quét đến muộn.** Chuyến Q–R1 đóng nhận 11:00, có kế hoạch 12 kiện K01–K12. K01–K08 có đủ nhận nối lúc 10:55, xếp và rời Q lúc 11:15. K09–K11 được nhận tại kho Q lúc 11:05, xác minh không lên Q–R1. K12 chưa có quét hoặc kiểm tra vật lý. Lúc 11:20 nhận thêm quét vào Q của K03 phát sinh 10:40 và bản gửi lại đúng mã sự kiện xuất của K04. Hãy lập ba nhóm kết quả với số lượng, tác động của hai bản tin và quyết định có được đóng toàn bộ sự cố hay không.

3. **Chọn phương án khi giữ chỗ hết hạn.** Có 18 kiện tại B, được phép tách, dự kiến sẵn sàng 15:20. Chuyến S đóng nhận 15:30, đến C lúc 17:00; giữ 8 chỗ hết hạn 15:10. Phí S được duyệt lúc 15:12 nhưng chưa có xác nhận giữ lại chỗ. Chuyến L đóng nhận 16:20, đến C lúc 18:00; tại thời điểm chốt đã xác nhận đủ 20 chỗ và đủ tải cho nhóm này. C cần xử lý 30 phút, đóng nhận ca phát 17:45 và ca sau 20:00. Đầu ra: so hai ca phát dự kiến, đề xuất phân bổ có thể xác nhận ngay và số chỗ L còn lại; chỉ ra điều kiện để cân nhắc lại S. Chưa có chứng cứ xếp hoặc xuất của hai chuyến.

4. **Tổng hợp bàn giao, giao phần và COD.** VD-300 gồm QA, QB, QC, COD 900.000 đồng; được duyệt giao phần với lần 1 phải thu 600.000 đồng, lần 2 phải thu 300.000 đồng. QA, QB đã đi tiếp, được giao trong lần 1 với bằng chứng giao và biên nhận thu 600.000 đồng; bảng kê nộp ghi 550.000 đồng. QC đã xác nhận còn ở B sau khi lỡ kết nối, mới có kế hoạch chuyến sau, chưa quét xuất. Hệ thống nhận lại đúng mã sự kiện bằng chứng giao lần 1 và nhận muộn quét QA vào B phát sinh từ ngày trước. Hãy lập bảng kết quả kiện, số lần giao đã thực hiện và sổ đối chiếu tiền; nêu người cần nhận ngoại lệ, viết ba tiêu chí Given–When–Then để chống kết luận sai khi đóng phần trung chuyển.

<details>
<summary>Đáp án gợi ý Bài thực hành — 4/4 bài</summary>

1. Sẵn sàng 10:35–10:45, biên từ âm 5 đến dương 5 phút. Ví dụ cảnh báo: “Kết nối có rủi ro vì khoảng sẵn sàng 10:35–10:45 cắt qua mốc đóng nhận 10:40, chưa đạt biên an toàn 10 phút. Chưa xác nhận kiện nào đã lỡ; cần kho cập nhật bước xử lý còn lại và quét nhận nối.” Giờ chạy 11:00 không thay thế mốc 10:40; các kiện trong khoảng này chưa có bảo đảm kịp.

2. Nhóm đạt kết nối: K01–K08, 8 kiện; nhóm xác nhận lỡ và do Q giữ: K09–K11, 3 kiện; nhóm chưa xác minh: K12, 1 kiện. Tổng `8 + 3 + 1 = 12`. Quét cũ của K03 bổ sung lịch sử, không đưa về Q; bản gửi lại K04 không cộng kiện hay thêm bàn giao. Chưa được đóng hoàn tất toàn bộ khi chưa rõ vị trí K12; giao kho Q xác minh với đầu mối chuyến đến và thời hạn phản hồi. Có thể chuyển quy trình ngoại lệ nếu bên nhận trách nhiệm xác nhận, nhưng vẫn phải thể hiện K12 chưa được giải quyết.

3. Nếu S còn hợp lệ, sẵn sàng tại C là 17:30, trước 17:45 là 15 phút. L sẵn sàng 18:30, lỡ ca 17:45 nên dự kiến ca 20:00. Hiện chỉ có thể xác nhận kế hoạch 18 kiện trên L với chỗ đã kiểm tra, còn `20 − 18 = 2` chỗ; chưa được ghi đã xuất. Duyệt phí 15:12 không làm sống lại giữ chỗ S hết hạn 15:10. Chỉ xét lại S khi tái xác nhận chỗ, khả năng nhận trước 15:30 và cập nhật phân bổ nhất quán trước thực hiện; giữ đủ chỗ L cho phần còn lại. Giữ được ca phát vẫn chưa đủ kết luận giờ giao người nhận.

4. Bảng kết quả kiện: QA và QB đã giao có bằng chứng trong cùng lần 1; QC còn tại B, đã có kế hoạch mới nhưng chưa xuất, chưa giao. Vận đơn là giao một phần, có **1 lần giao đã thực hiện**, không phát sinh lần giao mới vì QC lỡ chuyến. Sổ tiền: tổng phải thu 900.000; phần phải thu lần 1 là 600.000, đã thu 600.000, đã nộp 550.000, lệch nộp thiếu 50.000; lần 2 còn phải thu 300.000 và chưa thu. Không gộp 300.000 chưa đến lần thu thành thiếu nộp. Bản gửi lại bằng chứng giao không thêm lần giao hoặc thêm khoản thu; quét cũ QA không kéo vị trí về B. Kho B/điều phối tiếp tục theo dõi bàn giao QC; bộ phận đối soát cùng người thu/nộp nhận ngoại lệ 50.000 với biên nhận và bảng kê. Ba tiêu chí có thể viết như sau:

   - **Given** QA đã giao và nhật ký chứa mã sự kiện giao, **When** gửi lại cùng sự kiện cùng quét vào B ngày trước, **Then** vẫn một tác động giao, không cộng tiền và không kéo QA về B, vì không có bàn giao mới.
   - **Given** QC mới có kế hoạch thay thế, **When** chốt kết quả điều phối, **Then** hiển thị QC còn do B giữ và công việc theo dõi xuất vẫn mở, vì kế hoạch không phải chứng cứ rời kho.
   - **Given** biên nhận lần 1 là 600.000 và nộp 550.000, **When** chuyển trách nhiệm xử lý sự cố, **Then** giữ ngoại lệ 50.000 có người nhận, giữ khoản phải thu lần 2 là 300.000 và không đánh dấu đã giao đủ, vì kết quả kiện và tiền phải được đối soát riêng.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng dữ kiện của ví dụ ở mục 8, xét độc lập các câu sau:

1. Vì sao lúc 00:35 chưa được đánh dấu 120 kiện là “đã lỡ chuyến” dù khoảng sẵn sàng dự kiến đều sau 01:50?
2. Với 80 kiện còn tại B lúc 02:00, T-BC2 có giữ được ca phát 09:00 không? Chỉ ra phép tính và giới hạn của kết luận.
3. Nếu giữ chỗ 30 kiện trên T-BCX hết hạn trước khi được duyệt phí, hệ thống cần làm gì?
4. Sau khi 40 kiện được xác nhận đi T-BC1, máy chủ nhận lại một bản quét nhận B cũ của một trong 40 kiện. Có đưa kiện đó vào nhóm 80 để đổi chuyến không?
5. Với VD-81, đâu là bằng chứng đủ để nói đã giao đủ và đâu là căn cứ để thu COD khi giao một phần?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra — 5/5 câu</summary>

1. Đây là dự báo dựa trên ETA và thời gian xử lý, chưa phải kết quả tiếp nhận. Thực tế có 40 kiện xử lý nhanh hơn dự báo và đạt kết nối. Cần cảnh báo để hành động nhưng giữ riêng kết luận thực hiện.
2. Không, theo dữ kiện hiện có: 08:30 + 45 phút = 09:15, sau đóng nhận ca 09:00. Kết luận này về khả năng vào ca phát, không tự quyết định giờ giao cuối cùng hoặc mức vi phạm cam kết của từng vận đơn.
3. Kiểm tra lại năng lực và giữ chỗ hoặc chọn phương án mới trước khi chốt. Phê duyệt chi phí không làm sống lại một giữ chỗ đã hết hạn.
4. Không. Phải xét mã sự kiện, thời điểm phát sinh và chứng cứ xuất hợp lệ; bản tin cũ không đảo ngược hành trình đã xác nhận.
5. Cần bằng chứng giao hợp lệ bao phủ đủ ba kiện theo quy trình, không chỉ trạng thái chuyến hoặc bằng chứng hai kiện. COD của lần giao phần phải theo phân bổ đã được cho phép và đối chiếu trên bảng kê, không tự chia đều từ tổng 900.000 đồng.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa điểm ETA, điều kiện đóng nhận, múi giờ và biên an toàn đã được kho và điều phối thống nhất.
- [ ] Phép tính dùng đúng thời gian xử lý còn lại, kiểm tra cả khoảng biến động và trường hợp đúng bằng mốc đóng nhận.
- [ ] Danh sách ảnh hưởng có mã kiện, chuyến nối và phiên bản; tổng các nhóm đạt, lỡ và chưa xác minh khớp tập gốc.
- [ ] Thử một phần kiện đã xuất: chỉ phần chưa thực hiện được đổi phân bổ, không tăng số lần giao thất bại.
- [ ] Thử chốt đồng thời và hết hạn giữ chỗ: không vượt năng lực theo số kiện, khối lượng, thể tích; không có hai phân bổ tiếp theo cùng hiệu lực.
- [ ] Gia hạn hoặc duyệt phí lưu người có quyền, lý do và thời điểm hiệu lực; không sửa lùi dấu thời gian quét.
- [ ] Phát lại cùng mã sự kiện không tăng kiện, tải, lần bàn giao hoặc khoản thu; quét cũ không kéo lùi vị trí đã xác minh.
- [ ] Thử bảng kê ngoại tuyến cũ và quét hai chuyến: giữ chứng cứ, chỉ rõ xung đột và người xử lý trước khi xác nhận kết quả.
- [ ] Bảng kê mới tham chiếu bản cũ, khớp quét xếp và người nhận bàn giao; lệnh đã duyệt chưa được hiển thị là đã xuất.
- [ ] Ca phát dự kiến đã tính cả xử lý tại kho sau; thông báo giữ cam kết gốc và không hứa giao đủ khi mới có chứng cứ một phần.
- [ ] Trường hợp giao phần kiểm đủ danh sách kiện, bằng chứng giao và phân bổ COD; thiếu nộp vẫn có ngoại lệ riêng, không tự bù trừ.
- [ ] Chỉ kết thúc đúng phạm vi đã đối soát; mọi kiện chưa rõ vị trí hoặc việc giao/COD còn mở có bên nhận trách nhiệm và hạn cập nhật.

## Kết luận

Xử lý trễ chuyến là quản lý một chuỗi quyết định có thời hạn, không phải đổi một nhãn trạng thái. Cần phát hiện theo khả năng sẵn sàng trước đóng nhận, chốt phạm vi ở mức kiện, chọn phương án theo ảnh hưởng toàn hành trình và giữ nhất quán giữa kế hoạch, năng lực, bảng kê và bàn giao thật. Khi dữ liệu quét đến muộn, giao một phần hoặc phát sinh lệch COD, chứng cứ và trách nhiệm phải tiếp tục được giữ riêng cho từng nghiệp vụ, không bị xóa bởi việc “đã đổi chuyến”.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy vết, thời gian sự kiện và ngữ cảnh bước nghiệp vụ để đặc tả nhật ký nhận–xuất khi đồng bộ chậm hoặc đổi chuyến.
2. [GS1 — Global Traceability Standard, tra trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra cứu yêu cầu ghi nhận các sự kiện theo dõi quan trọng và dữ liệu cần thiết qua các bên bàn giao, giúp kiểm tra một kiện còn thiếu chứng cứ ở đâu.
3. [UNECE/UN/CEFACT — Multi-Modal Transport Reference Data Model (MMT RDM), tra trong tài liệu UN/CEFACT](https://unece.org/trade/uncefact): Đối chiếu ngữ nghĩa lô hàng, chặng vận chuyển, bên tham gia và dữ liệu vận tải khi xây mô hình chuyển chuyến, bảng kê và trách nhiệm tiếp nhận.

Các nguồn chuẩn hóa dữ liệu và truy vết, không ấn định biên an toàn, quyền giữ xe, thời gian xử lý kho hoặc quy tắc thu COD của ví dụ. Những tham số này phải được doanh nghiệp xác nhận và quản lý phiên bản trước khi áp dụng.
