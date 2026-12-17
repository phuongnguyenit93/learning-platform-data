# Xác nhận nhận bao nguyên niêm phong và giới hạn của bằng chứng này

> **Trọng tâm bài học:** Xác nhận nhận bao phải chỉ rõ bao, lần bàn giao, bên đang giữ và phạm vi quan sát niêm phong; không biến số kiện khai báo thành số kiện thực kiểm. **Nguyên tắc cốt lõi:** Mỗi kết luận trạng thái phải dựa trên đúng bằng chứng của bước đó; nhận bao, kiểm nội dung, giao cuối và đối soát COD là các xác nhận khác nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tiếp quản bao, quan sát niêm phong, kiểm nội dung và xác nhận từng kiện bằng nguồn bằng chứng tương ứng.
2. Thiết kế bản ghi nhận bao liên kết đúng lần sử dụng, lần bàn giao và phiên bản bảng kê, giữ riêng giá trị dự kiến với giá trị quan sát.
3. Tính riêng số bao đã nhận, số kiện khai báo, số kiện thực kiểm và chênh lệch trong đúng phạm vi đã kiểm.
4. Xử lý quét trùng, nhận từng phần, nhận ngoại lệ, mất kết nối và cập nhật sai thứ tự mà không tạo chuyển giao lặp hoặc xóa lịch sử.
5. Viết quy tắc nghiệm thu chặn suy diễn từ nhận bao sang nhận đủ kiện, giao thành công hoặc đã thu đủ COD.

## 1. Quyết định nghiệp vụ nằm sau một chữ “đã nhận”

Khi chuyến xe đến kho, nhân viên có thể nhận một bao gom hàng mà chưa mở để kiểm đếm từng kiện bên trong. Bao có mã nhận dạng, có niêm phong và được ghi trong bảng kê bàn giao. Việc nhận bao theo cách này giúp dỡ tải nhanh, giữ nguyên đơn vị gom và xác định thời điểm bên nhận bắt đầu quản lý bao.

Tuy nhiên, **nhận một bao có niêm phong quan sát thấy nguyên vẹn không đồng nghĩa đã kiểm đếm, kiểm tra và nhận đủ từng kiện được khai trong bao**. Càng không thể từ đó kết luận người nhận cuối đã nhận hàng hay tiền thu hộ đã được đối soát.

Bài học tập trung vào cách phân tích sự kiện nhận bao tại kho đến: phải xác nhận điều gì, bằng chứng hỗ trợ kết luận đến đâu, quy tắc chuyển trạng thái nào phù hợp và cách xử lý khi dữ liệu hoặc thực tế không khớp. Phạm vi là hàng hóa thông thường trong luồng vận hành hợp lệ, không đi sâu vào cấu tạo thiết bị niêm phong hay công nghệ bảo mật.

### Ví dụ mở đầu

Bảng kê chuyến `CH-208` ghi bao `BAO-061`, niêm phong `NP-931`, chứa theo khai báo 12 kiện. Tại cửa nhận, nhân viên quét đúng mã bao, đối chiếu niêm phong và ghi nhận bề ngoài bao không có dấu hiệu bất thường trong phạm vi quan sát. Bao được chuyển vào khu chờ mở.

Kết luận có cơ sở ngay lúc này là:

> Kho đến đã tiếp nhận bao BAO-061 trong lần bàn giao xác định, với niêm phong mang số NP-931 được quan sát là nguyên vẹn tại thời điểm nhận. Bảng kê phiên bản được đối chiếu khai báo 12 kiện; số kiện thực nhận bên trong chưa được kiểm đếm.

Kết luận “kho đã nhận đủ 12 kiện tốt” là vượt quá bằng chứng. Nếu sau khi mở chỉ thấy 11 kiện, cần đối chiếu sự kiện mở bao, quét kiện và lịch sử đóng bao; không sửa ngược bản ghi nhận bao thành “đã thấy đủ 12”.

## 2. Phân biệt các đối tượng trước khi mô tả trạng thái

| Đối tượng | Vai trò trong nghiệp vụ | Không được đánh đồng với |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại cần thực hiện; có thể được tách hoặc gộp theo quy trình | Một bao hoặc một lần quét |
| Kiện hàng | Đơn vị hàng vật lý được nhận dạng và xử lý trong luồng khai thác | Một dòng số lượng khai trên bảng kê |
| Vận đơn | Mã/chứng từ theo dõi dịch vụ vận chuyển theo mô hình doanh nghiệp | Bằng chứng mọi kiện liên quan đều đã đến |
| Bao gom | Đơn vị chứa hoặc gom nhiều kiện phục vụ bàn giao, trung chuyển | Tập kiện đã được kiểm chứng thực tế ở mọi chặng |
| Niêm phong | Dấu kiểm soát việc đóng/mở tại vị trí được quy định | Bằng chứng tuyệt đối về số lượng và chất lượng bên trong |
| Chuyến, chặng | Bối cảnh vận chuyển của lần đến kho | Một định danh đủ để phân biệt mọi lần bàn giao |
| Lần bàn giao | Một giao dịch chuyển giao vật lý giữa hai bên, có phạm vi rõ | Toàn bộ chuyến nếu mới bàn giao một phần |
| Lần giao cuối | Một nỗ lực giao đến người nhận cuối, có kết quả riêng | Việc kho nhận bao từ xe trung chuyển |

Quan hệ giữa đơn hàng, vận đơn và kiện phải theo mô hình thực tế của doanh nghiệp. Ví dụ trong bài giả định một vận đơn có thể gồm nhiều kiện; xác nhận một kiện không tự hoàn tất cả vận đơn. Một bao có thể chứa kiện của nhiều vận đơn khác nhau.

Một bao cũng có thể được tái sử dụng ở chặng sau. Vì thế, không nên chỉ dùng mã bao làm khóa duy nhất cho mọi lần nhận trong suốt vòng đời. Cần nhận dạng được **lần sử dụng bao, lần đóng bao hoặc lần bàn giao cụ thể**, đồng thời gắn đúng niêm phong và chặng đang xét.

### “Nguyên niêm phong” là một kết quả quan sát có phạm vi

Cần mô tả tiêu chí nhân viên được phép kiểm tra: số niêm phong có đọc được và khớp bảng kê không, niêm phong có còn gắn tại vị trí quy định không, có dấu hiệu rách, đứt, lỏng hoặc can thiệp được phát hiện không, vỏ bao có bất thường không. Một niêm phong nhìn còn nguyên không loại trừ mọi hình thức bất thường và không chứng minh lịch sử trước đó chưa từng bị can thiệp.

Tách ít nhất ba thuộc tính:

- **Tình trạng quan sát:** nguyên vẹn, có bất thường, không đủ điều kiện quan sát.
- **Kết quả đối chiếu số:** khớp, khác số, không đọc được hoặc thiếu nguồn đối chiếu.
- **Kết quả nhận diện bao:** đúng bao, chưa xác định hoặc khác bao khai báo.

Niêm phong nguyên vẹn nhưng khác số vẫn là ngoại lệ. Không gom hai kết quả thành một ô “đạt”.

## 3. Bằng chứng nhận bao chứng minh được đến đâu?

Một bản ghi đáng tin cậy phải gắn phát biểu với đối tượng, địa điểm, người xác nhận và thời điểm. Giá trị của từng thành phần không giống nhau.

| Bằng chứng | Hỗ trợ kết luận | Chưa đủ để kết luận |
|---|---|---|
| Quét mã bao tại khu nhận, gắn đúng lần bàn giao | Có thao tác nhận dạng mã bao trong bối cảnh được ghi nhận | Bao đã được bên nhận kiểm tra và chấp nhận giữ nếu quy trình chưa có bước xác nhận |
| Đối chiếu số niêm phong, ghi kết quả quan sát | Số và tình trạng quan sát tại thời điểm kiểm tra | Bao chứa đúng hàng, đủ kiện hoặc chưa từng bị can thiệp trước đó |
| Ảnh bao và niêm phong gắn đúng sự kiện | Có hình ảnh tình trạng nhìn thấy, hỗ trợ xử lý tranh chấp/chênh lệch | Kiểm tra toàn bộ mặt khuất, chất lượng hàng bên trong hoặc thời điểm chụp nếu thiếu liên kết đáng tin |
| Bảng kê đã chốt phiên bản | Danh sách và số lượng mà bên giao khai báo cho lần bàn giao | Các kiện ấy đều hiện diện bên trong bao lúc nhận |
| Xác nhận của người giao và người nhận theo quy trình | Hai bên xác nhận nội dung và phạm vi được ghi rõ | Hai bên đã kiểm tra nội dung không hề được mở ra kiểm |
| Quét từng kiện khi mở bao | Các mã kiện thực tế được nhận dạng trong lần mở và điều kiện ghi nhận đó | Hàng bên trong từng kiện nguyên vẹn hoặc số tiền COD đã thu đúng |
| Kết quả cân bao | Một số đo tại thời điểm, với thiết bị và cách cân xác định | Chính xác số kiện hoặc danh tính kiện bên trong |

Không có một ảnh riêng lẻ nào tự thay thế toàn bộ nhật ký bàn giao. Ảnh cần liên kết được với mã bao, niêm phong, sự kiện và người thực hiện; mức độ đủ dùng phải phù hợp quy trình. Nếu ảnh thiếu, mờ hoặc sai đối tượng, hệ thống không được biểu diễn như bằng chứng hoàn chỉnh.

### Giới hạn liên quan đến trách nhiệm

Chứng từ cần phân biệt **người đang giữ bao**, **phạm vi đã kiểm tra** và **kết luận về nguyên nhân sai lệch**. Ba điều này có liên hệ nhưng không đồng nhất.

Quy tắc nhận trách nhiệm, thời hạn lập biên bản và bên có thẩm quyền kết luận phải dựa trên thỏa thuận, quy trình được doanh nghiệp phê duyệt. BA không tự đặt quy tắc “đã ký nhận bao là chịu mọi thiếu hụt bên trong” hoặc “nguyên niêm phong thì bên nhận không có trách nhiệm”. Sự kiện nhận bao là một mốc trong chuỗi chứng cứ, không tự nó giải quyết mọi tranh chấp.

## 4. Điểm kiểm soát từ xe đến khu chờ mở bao

```mermaid
flowchart TD
    A["Nhận diện chuyến, chặng và lần bàn giao"] --> B["Đối chiếu bảng kê đã chốt phiên bản"]
    B --> C["Nhận diện bao, quan sát vỏ và niêm phong"]
    C --> D{"Đủ điều kiện nhận bình thường?"}
    D -->|Có| E["Xác nhận nhận bao, chưa kiểm nội dung"]
    D -->|Không| F["Ghi ngoại lệ và quyết định theo thẩm quyền"]
    F --> G{"Được phép tiếp quản giữ riêng?"}
    G -->|Có| H["Ghi đã tiếp quản có ngoại lệ"]
    G -->|Không| I["Ghi chưa nhận, bên đang giữ và hướng xử lý"]
    E --> J["Ghi vị trí, người giữ và chứng từ bàn giao"]
    H --> J
    J --> K["Chờ mở theo quyền và quy trình"]
    K --> L["Mở, quét kiện, đối chiếu và ghi chênh lệch"]
```

Sơ đồ không bắt buộc mọi ngoại lệ phải bị từ chối dỡ. Có trường hợp bao đã được đưa xuống và kho đang giữ thực tế để chờ xác minh. Khi đó cần ghi “đã tiếp quản vật lý, đang giữ ngoại lệ”, thay vì bỏ trống hệ thống vì chưa thể xác nhận đạt điều kiện. Quyền cho nhận, giữ riêng, từ chối hoặc lập biên bản phụ thuộc loại ngoại lệ và quy trình.

### Các bước cần mô tả rõ

1. **Chốt phạm vi:** lần bàn giao nào, từ ai sang ai, những bao nào dự kiến được giao. Chọn đúng phiên bản bảng kê đã được hai bên dùng; không chỉ lấy bản mới nhất không rõ lịch sử.
2. **Quan sát và đối chiếu:** mã bao, mã niêm phong, tình trạng vỏ bao và các dấu hiệu bắt buộc. Ghi giá trị nhìn thấy, không tự điền số dự kiến vào ô số quan sát như thể đã kiểm tra.
3. **Quyết định nhận:** xác nhận nhận bình thường, nhận có ngoại lệ hoặc chưa nhận. Quét mã chỉ là đầu vào nếu thao tác xác nhận chưa hoàn tất.
4. **Ghi ranh giới quản lý:** địa điểm, thời điểm, người giao, người nhận và phạm vi ký/xác nhận. Nếu nhận từng đợt, mỗi đợt phải biết bao nào đã được giao thực tế.
5. **Đặt vào đúng khu:** khu chờ mở, khu giữ ngoại lệ hoặc vị trí khác đã được phê duyệt. Việc di chuyển tiếp cần để lại dấu vết.
6. **Mở và đối chiếu nội dung ở bước sau:** ghi ai mở, khi nào, tình trạng ngay trước mở, danh sách kiện tìm thấy, kết quả đối chiếu và chênh lệch.

Nếu chỉ kiểm vỏ bao và số niêm phong thì không được để giao diện mặc định đánh dấu đã kiểm nội dung. Nếu nhân viên vừa là người nhận vừa mở bao ngay, hai hành động vẫn cần phân biệt để truy vết đúng bằng chứng.

## 5. Dữ liệu tối thiểu cho một xác nhận có thể kiểm chứng

Các trường dưới đây là mô hình tham khảo, không phải yêu cầu lắp đủ công nghệ mới. Mục tiêu là để vận hành trả lời được “ai nhận cái gì, đã kiểm gì và còn chưa biết gì”.

| Nhóm | Nội dung nên lưu | Lý do nghiệp vụ |
|---|---|---|
| Định danh giao dịch | Mã sự kiện, mã lần bàn giao, chuyến/chặng, điểm giao và điểm nhận | Phân biệt sự kiện mới với gửi lại, phân biệt các lần sử dụng bao |
| Đơn vị gom | Mã bao và lần đóng/lần sử dụng đang xét | Không trộn lịch sử hai lần dùng cùng một bao |
| Niêm phong | Số dự kiến, số quan sát, kết quả đối chiếu, tình trạng quan sát | Giữ khác biệt giữa dữ liệu khai báo và thực tế nhìn thấy |
| Tình trạng bao | Kết quả kiểm tra theo tiêu chí, ghi chú bất thường | Không để “nguyên niêm phong” che mất vỏ bao bị rách |
| Nguồn khai báo | Mã và phiên bản bảng kê, số kiện khai, danh sách mã kiện nếu có | Biết số lượng là khai báo của phiên bản nào |
| Tiếp quản | Bên giao, bên nhận, người thao tác, vai trò xác nhận, vị trí lưu giữ | Truy vết ranh giới bàn giao và người đang giữ |
| Thời gian | Thời điểm quan sát/nhận, thời điểm hệ thống tiếp nhận; thông tin lệch giờ nếu có | Xử lý offline và cập nhật sai thứ tự |
| Phạm vi xác nhận | Đã nhận bao; chưa mở/chưa kiểm đếm; nhận ngoại lệ nếu có | Chặn suy diễn thành nhận đủ kiện |
| Chứng cứ | Liên kết ảnh/chứng từ, nội dung xác nhận, liên kết biên bản ngoại lệ | Xem lại căn cứ thay vì chỉ nhìn trạng thái tổng |
| Đối chiếu sau mở | Mã sự kiện mở, kiện thực tế, thiếu/thừa/sai mã và trạng thái xử lý | Kết nối nhận bao với kết quả kiểm nội dung mà không ghi đè lịch sử |

Nếu bảng kê chỉ cho số lượng tổng mà không có danh sách mã kiện, phải nói rõ mức đối chiếu chỉ đến tổng số. Đếm đủ 12 kiện chưa chứng minh đó là đúng 12 kiện cần có. Ngược lại, có danh sách mã nhưng chỉ quét được 11 mã thì một kiện còn lại đang **chưa được xác nhận**, chưa mặc nhiên là đã mất.

### Tách số lượng để tránh báo cáo sai

Ví dụ nên thể hiện:

```text
Đơn vị gom đã nhận:               1 bao
Tình trạng niêm phong:           Khớp số, quan sát nguyên vẹn
Số kiện theo bảng kê v7:         12 kiện khai báo
Số kiện thực kiểm trong bao:     Chưa kiểm đếm
Số kiện đã đối chiếu đạt:        Chưa xác định
```

Không dùng `0` cho “chưa kiểm” nếu số 0 sẽ được hiểu là đã kiểm và không tìm thấy kiện nào. Nên có trạng thái kiểm đếm riêng; giá trị chưa biết phải khác kết quả kiểm đếm bằng không.

## 6. Quy tắc trạng thái: ghi đúng mức bằng chứng

Tên trạng thái sau đây chỉ nhằm minh họa. Khi áp dụng cần ánh xạ sang mô hình của hệ thống đang phân tích.

### 6.1. Tách các chiều trạng thái

- **Tiếp quản vật lý của bao:** dự kiến đến → đã có mặt chờ nhận → đã tiếp quản → đã bàn giao tiếp.
- **Kiểm tra niêm phong/vỏ bao:** chưa kiểm → đạt phạm vi quan sát hoặc có ngoại lệ/chưa kết luận.
- **Kiểm nội dung:** chưa mở → đang kiểm → kiểm xong có/không có chênh lệch.
- **Xử lý ngoại lệ:** không có → đang mở vụ việc → đã có kết luận xử lý.

Một bao có thể đồng thời “đã tiếp quản”, “khác số niêm phong” và “chưa kiểm nội dung”. Mô hình này trung thực hơn việc ép mọi thứ vào một trạng thái “thành công/thất bại”.

### 6.2. Một số quy tắc chuyển cụ thể

| Tình huống | Được ghi nhận/chuyển | Không được tự động làm |
|---|---|---|
| Bao đúng, niêm phong khớp và đạt quan sát, đã có xác nhận tiếp quản | Bao đã nhận chưa kiểm nội dung; cập nhật bên giữ | Đánh dấu từng kiện đã được quét thực nhận |
| Mới quét mã, chưa kiểm/xác nhận tiếp quản | Nhật ký quét hoặc chờ hoàn tất nhận | Tạo xác nhận nhận đủ chỉ từ một lần quét |
| Bao đúng nhưng niêm phong khác số | Ngoại lệ khác niêm phong; nhận giữ riêng nếu được phép | Sửa số dự kiến theo số quan sát để làm mất chênh lệch |
| Bao đã nhận, mở ra và đối chiếu đủ mã kiện | Hoàn tất kiểm nội dung trong phạm vi kiểm; xác nhận từng kiện phù hợp | Suy ra hàng bên trong từng kiện không hỏng nếu chưa kiểm |
| Mở ra thiếu một mã kiện so với bảng kê | Ghi chênh lệch chưa xác nhận/thiếu theo kết quả kiểm; mở xử lý | Tự gán kiện thiếu cho kho nhận hoặc tự đóng vụ việc |
| Bao chưa nhận trong lần bàn giao một phần | Bao đó còn chờ bàn giao, theo trạng thái thực tế | Hoàn tất cả chuyến hoặc mọi bao trong bảng kê |

### 6.3. Trạng thái của các kiện bên trong

Có doanh nghiệp cho phép hiển thị vị trí suy ra của kiện theo bao cha. Khi đó nên phân biệt:

- “Theo bảng kê v7, kiện thuộc bao đã đến kho K2”.
- “Kiện đã được quét thực nhận tại kho K2”.

Hai phát biểu có nguồn bằng chứng khác nhau. Nếu hệ thống dùng nhận bao để cập nhật suy ra cho các kiện, phải lưu nguồn `theo_bao`, phiên bản danh sách chứa và mức độ chưa kiểm chứng, không tạo nhật ký quét giả cho từng kiện. Số liệu năng suất quét, số kiện thực kiểm và thời gian xử lý không được lấy các bản ghi suy ra như thao tác vật lý có thật.

**Ranh giới bắt buộc:** nhận bao ở kho không phải bằng chứng giao hàng cho người nhận cuối. Không tạo POD giao cuối, không hoàn tất lần giao, không chuyển vận đơn sang “giao thành công” chỉ vì bao được nhận. Tương tự, một lần giao thành công ở chặng cuối cần bằng chứng riêng và không được phát lại mù quáng thành sự kiện nhận kho.

## 7. Quét trùng, offline và cập nhật sai thứ tự

### 7.1. Quét trùng không được nhân đôi tiếp nhận

Cần phân biệt hai loại:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại vì chưa nhận được phản hồi. Dùng mã sự kiện ổn định để kết quả nghiệp vụ chỉ được ghi nhận một lần.
- **Hai sự kiện quét độc lập cùng bao:** hai nhân viên hoặc hai thiết bị cùng quét. Chúng có thể có mã sự kiện khác nhau; vẫn cần kiểm tra cùng bao, lần sử dụng và lần bàn giao để tránh xác nhận tiếp quản hai lần.

Hệ thống có thể giữ các lần quét hợp lệ để kiểm tra nhật ký, nhưng số bao nhận và giao dịch chuyển bên giữ chỉ tăng một lần. Không xóa toàn bộ lượt quét lặp vì chúng có thể phản ánh thao tác hoặc lỗi vận hành cần phân tích.

Không khử trùng chỉ bằng mã bao vĩnh viễn. Cùng bao được nhận ở chặng tiếp theo hoặc trong lần sử dụng mới là giao dịch khác. Nếu hai yêu cầu đồng thời mâu thuẫn về nơi nhận hoặc người giữ, phải chặn xung đột hoặc đưa vào xử lý, không chấp nhận cả hai như hai lần nhận bình thường.

### 7.2. Mất kết nối không làm biến mất trách nhiệm giữ hàng

Nếu quy trình cho phép nhận ngoại tuyến, chứng từ/thiết bị tại chỗ phải ghi được phạm vi nhận và bằng chứng bắt buộc. Giao diện cần phân biệt:

```text
Đã ghi nhận tại thiết bị, chờ đồng bộ
Đã được hệ thống trung tâm tiếp nhận
Bị từ chối hoặc có xung đột khi đối chiếu
```

Hàng có thể đã ở kho trong lúc trung tâm chưa biết. Vì vậy phải có cách tra cứu/đối chiếu lô chờ đồng bộ, hạn chế bàn giao tiếp thiếu dấu vết và quy định người giải quyết xung đột. Nếu không đủ điều kiện nhận offline, chuyển sang thủ tục dự phòng đã phê duyệt, không giả lập thành công trên hệ thống.

### 7.3. Thời điểm nhận khác thời điểm tải dữ liệu lên

Ví dụ bao được nhận lúc 08:10, mở lúc 08:25; nhật ký mở lên trung tâm lúc 08:26 nhưng nhật ký nhận offline đến 08:40 mới đồng bộ. Đây là sai thứ tự dữ liệu đến, không nhất thiết là sai thứ tự vận hành.

Quy tắc cần nêu:

1. Giữ cả thời gian thực hiện do thiết bị/chứng từ ghi và thời gian trung tâm nhận dữ liệu; đánh dấu độ tin cậy nếu đồng hồ thiết bị chưa được bảo đảm.
2. Dựa vào định danh bao/lần sử dụng, liên kết sự kiện và điều kiện nghiệp vụ để kiểm tra chuỗi, không chỉ lấy bản ghi đến cuối cùng làm trạng thái mới nhất.
3. Nếu sự kiện mở chưa có tiền đề nhận, đưa vào trạng thái chờ liên kết hoặc ngoại lệ theo quy trình. Không âm thầm bỏ dữ liệu.
4. Khi sự kiện nhận đến muộn nhưng hợp lệ, bổ sung đúng lịch sử; không lùi bao từ “đã mở” về “chưa mở”.
5. Nếu nhận ở hai kho có mâu thuẫn không thể giải thích bằng dữ liệu chậm, yêu cầu xác minh. Thời gian thiết bị đơn thuần không đủ để tự chọn bên đúng.

## 8. Ngoại lệ dễ bị chữ “nguyên niêm phong” che khuất

| Ngoại lệ | Cách phân tích/xử lý cần có |
|---|---|
| Niêm phong còn gắn nhưng số không khớp | Lưu hai số riêng; kiểm tra lịch sử thay niêm phong được phép và liên kết chứng từ; chưa có căn cứ thì giữ ngoại lệ |
| Bao rách nhưng niêm phong có vẻ nguyên | Không xác nhận bao bình thường; ghi riêng tình trạng vỏ bao, chụp bằng chứng phù hợp và phân luồng kiểm tra |
| Mã bao mờ/không đọc được | Dùng phương thức nhận diện thay thế được phép, có người xác nhận và lưu dấu vết; không chọn ngẫu nhiên một bao trên bảng kê |
| Một bao không nằm trong bảng kê | Ghi bao ngoài kê/nhận chưa khớp chuyến theo quy trình; không đưa vào tổng “đúng kê” |
| Thiếu một bao khi kết thúc dỡ | Phân biệt chưa xuống xe, chưa tìm thấy, chưa bàn giao và đã xác nhận thiếu; không suy từ thiếu lượt quét sang mất hàng ngay |
| Thay niêm phong giữa chặng có biên bản | Liên kết niêm phong cũ, mới, thời điểm, lý do, người thực hiện và phê duyệt; giữ lịch sử thay, không sửa đè số gốc |
| Bao có nhiều niêm phong theo quy trình | Kiểm đủ các vị trí/số cần thiết; không dùng một niêm phong đạt để đại diện toàn bộ |
| Cần mở khẩn để kiểm tra bất thường | Tạo sự kiện mở có căn cứ, người có quyền và bằng chứng trước/sau; không mô tả như bao chưa từng được mở |
| Nhận rồi phát hiện chọn nhầm lần bàn giao | Thực hiện hiệu chỉnh có lý do, người có quyền và liên kết bản gốc; xem ảnh hưởng đến bên giữ và các sự kiện sau trước khi áp dụng |

Đối với hiệu chỉnh, mục tiêu là sửa cách ghi nhận sai chứ không thay đổi quá khứ vật lý. Không xóa xác nhận cũ rồi tạo lại một bản “sạch” làm mất căn cứ điều tra. Nếu bao đã mở, đã tách kiện hoặc đã chuyển tiếp, cần xử lý ảnh hưởng dây chuyền theo phạm vi được duyệt.

## 9. Sản phẩm mẫu: nhận ba bao nhưng mới kiểm hai bao

Đây là dữ liệu giả định để học, độc lập với mọi hệ thống thực tế.

### 9.1. Dữ kiện lúc nhận chuyến

Chuyến `CH-208` từ kho K1 đến K2, lần bàn giao `BG-208-01`, dùng bảng kê `BK-208` phiên bản 7 đã chốt:

| Bao | Niêm phong dự kiến | Số kiện khai báo |
|---|---|---:|
| BAO-061 | NP-931 | 12 |
| BAO-062 | NP-932 | 8 |
| BAO-063 | NP-933 | 10 |
| **Tổng** | | **30** |

Giả định bảng kê có danh sách mã kiện duy nhất cho từng bao; ba danh sách không trùng nhau. K2 nhận BAO-061 và BAO-062 lúc 08:10, kiểm tra đạt phạm vi quan sát. BAO-063 vẫn ở trên xe, chưa chuyển sang bên nhận. Nhân viên quét BAO-061 hai lần vì thiết bị phản hồi chậm.

**Kết quả đúng tại 08:10:**

- Đã nhận 2/3 bao, không phải 3 lượt quét tương đương 3 bao.
- Hai bao đã nhận có tổng 20 kiện theo khai báo. Số kiện thực kiểm bên trong vẫn chưa xác định.
- BAO-063 có 10 kiện khai báo vẫn chưa được K2 xác nhận nhận bao.
- Lần bàn giao chưa hoàn tất theo phạm vi ba bao. Không đánh dấu 30 kiện thực nhận.

Lúc 08:20, BAO-063 được đưa xuống. Niêm phong quan sát mang số NP-939, nhìn nguyên vẹn nhưng khác NP-933 trên bảng kê. K2 được phép tiếp quản để giữ riêng, ghi biên bản và chờ xác minh, chưa mở.

**Kết quả đúng tại 08:20:** K2 đang giữ thực tế 3 bao; 2 bao đạt kiểm tra nhận bình thường, 1 bao nhận có ngoại lệ khác số niêm phong. Có thể kết thúc phần dỡ/chuyển giao vật lý khi quy trình cho phép và hai bên xác nhận đủ phạm vi, nhưng không đóng xử lý ngoại lệ hoặc ghi cả ba bao “nguyên niêm phong khớp kê”.

### 9.2. Đối chiếu sau mở

Từ 08:25, K2 mở hai bao bình thường:

- BAO-061: tìm thấy và đối chiếu đúng 11 mã trong 12 mã dự kiến; không có kiện thừa. Một mã chưa tìm thấy, ghi nhận chênh lệch để xử lý.
- BAO-062: tìm thấy và đối chiếu đúng đủ 8 mã; không có kiện thừa.
- BAO-063: tiếp tục giữ riêng, chưa mở và chưa kiểm đếm nội dung.

Báo cáo lúc này phải tách:

| Chỉ tiêu | Kết quả |
|---|---:|
| Bao K2 đang giữ | 3 bao |
| Bao đã mở và kiểm xong | 2 bao |
| Bao chưa kiểm nội dung | 1 bao |
| Kiện dự kiến trong hai bao đã kiểm | 20 kiện |
| Kiện thực kiểm, khớp mã trong hai bao đã kiểm | 19 kiện |
| Mã kiện chênh lệch chưa tìm thấy trong hai bao đã kiểm | 1 mã |
| Kiện theo khai báo của bao chưa mở | 10 kiện, chưa xác nhận thực tế |

Không báo “K2 nhận thực tế 29 kiện” bằng phép cộng 19 kiện đã kiểm với 10 kiện chưa mở. Cũng không báo thiếu 11 kiện bằng cách lấy 30 trừ 19, vì 10 kiện thuộc phạm vi chưa kiểm. Kết luận đúng là **chênh lệch một mã trong phạm vi hai bao đã kiểm; nội dung bao còn lại chưa xác định**.

Tình trạng niêm phong lúc 08:10 của BAO-061 vẫn giữ nguyên như đã ghi. Kết quả kiểm sau mở bổ sung một sự kiện mới, không chứng minh ngay thiếu hụt xảy ra ở K1, trên xe hay tại K2. Cần đối chiếu lịch sử đóng bao, quét mã, các lần bàn giao, thời điểm mở và điều kiện kiểm tra trước khi kết luận nguyên nhân.

### 9.3. Liên hệ vận đơn, lần giao và COD

Giả sử một trong 19 kiện đã quét thuộc vận đơn `VD-501`, dự kiến thu hộ 600.000 đồng khi giao cuối. Số này là nghĩa vụ thu theo dữ liệu nghiệp vụ, không phải tiền kho K2 đã thu hoặc đã nhận bàn giao.

- Nhận bao chứa kiện không làm `VD-501` thành giao thành công.
- Việc quét được kiện không chứng minh đã thu 600.000 đồng.
- Nếu sau này giao một phần vận đơn nhiều kiện, quy tắc kết quả lần giao và số COD phải bám chính sách được phê duyệt cho phạm vi đã giao; không lấy sự kiện nhận bao làm căn cứ duy nhất.
- Muốn xác nhận dòng tiền cần bằng chứng thu, bảng kê COD và đối soát bàn giao tiền riêng. Nếu bảng kê thu ghi 600.000 đồng nhưng tiền đối soát chỉ 550.000 đồng thì chênh 50.000 đồng thuộc luồng đối soát COD, không được xóa bằng cách xác nhận lại bao là nguyên niêm phong.

### 9.4. Bộ quy tắc đầu ra hoàn chỉnh cho BG-208-01

Bảng dưới là sản phẩm đặc tả cho ca này, kết hợp đầu vào cụ thể, quyết định và bằng chứng cần lưu. Điều kiện mở bao ngoại lệ và đóng vụ việc phải theo phê duyệt vận hành; bài chưa giả định đã có kết quả xác minh cho BAO-063.

| Mã | Điều kiện và sự kiện của ca | Kết quả phải lưu/hiển thị | Điều không được phát sinh |
|---|---|---|---|
| R-01 | 08:10 nhận BAO-061, BAO-062; quan sát đạt, khớp NP-931 và NP-932 với BK-208 v7 | Hai xác nhận tiếp quản gắn BG-208-01, người nhận, vị trí và thời điểm; 20 kiện khai báo, nội dung chưa kiểm | Không ghi 20 kiện thực nhận và không hoàn tất BG có ba bao |
| R-02 | BAO-061 bị quét thêm trong cùng lần bàn giao/lần sử dụng | Giữ nhật ký lượt quét; tổng vẫn 2 bao đã nhận, chỉ một chuyển giao cho BAO-061 | Không tăng tổng nhận lên 3 và không ghi hai lần đổi bên giữ |
| R-03 | 08:20 nhận giữ riêng BAO-063 theo quyền; quan sát NP-939 khác dự kiến NP-933 | Tổng đang giữ 3 bao; 2 bình thường, 1 ngoại lệ; lưu cả hai số và biên bản liên kết | Không sửa NP-933 thành NP-939 để làm khớp kê; không tự kết luận nội dung |
| R-04 | Sau 08:25 kiểm BAO-061 có 11 mã khớp, BAO-062 có 8 mã khớp, không có thừa | Hai bao kiểm xong; 19 mã khớp trên 20 mã dự kiến đã kiểm, 1 mã chưa tìm thấy; BAO-063 chưa kiểm | Không cộng 10 kiện khai của bao chưa mở thành 29 kiện thực kiểm; không kết luận thiếu 11 kiện |
| R-05 | Bàn giao vật lý đã đủ phạm vi, nhưng còn ngoại lệ niêm phong và chênh nội dung | Chỉ hoàn tất mốc bàn giao vật lý nếu đủ xác nhận theo quy trình; hai vấn đề còn mở với người nhận xử lý | Không dùng hoàn tất dỡ để đóng ngoại lệ hoặc quy trách nhiệm thiếu hàng |
| R-06 | Kiện của VD-501 đã quét tại K2, COD dự kiến 600.000 đồng | Ghi nhận kiện tại kho; kết quả lần giao cuối và đối soát tiền tiếp tục dựa trên chứng từ riêng | Không tạo POD, tiền thu hay giao thành công từ sự kiện nhận kho |

Đầu ra cuối ca là ảnh chụp nghiệp vụ có thể kiểm thử: **3 bao đang giữ; 2 bao đã kiểm, 1 bao chưa kiểm; 19 mã khớp, 1 mã chênh trong phạm vi 20 mã đã kiểm; 10 kiện chỉ là khai báo của bao còn lại**. Có hai nhánh xử lý độc lập: ngoại lệ số niêm phong của BAO-063 và chênh mã kiện của BAO-061. Chưa có dữ kiện để kết luận nguyên nhân hoặc bên chịu trách nhiệm cho hai nhánh này.

### 9.5. Vì sao chọn thiết kế này?

1. **Tách các chiều thay vì một nhãn thành công:** tiếp quản đủ ba bao không làm kết quả quan sát của BAO-063 đạt. Người điều phối thấy hàng đang ở đâu, còn người xử lý ngoại lệ vẫn thấy việc chưa xong.
2. **Đối chiếu theo phạm vi đã kiểm và mã kiện:** mẫu số để đánh giá chênh lệch là 20 mã trong hai bao đã kiểm, không phải 30 mã cả chuyến. Danh sách mã giúp phát hiện sai kiện mà phép đếm tổng không phát hiện được.
3. **Giữ lịch sử và nguồn khai báo:** niêm phong dự kiến, số quan sát và BK-208 v7 phải cùng tồn tại. Ghi đè sẽ làm mất căn cứ giải thích tại sao lúc nhận có ngoại lệ.
4. **Tách kho, giao cuối và COD:** các bộ phận dùng bằng chứng khác nhau. Một quét nhận kho không được làm phát sinh kết quả giao cuối hoặc tiền đã thu, tránh báo cáo và đối soát sai.

## 10. Câu hỏi BA cần chốt với vận hành

Những câu hỏi dưới đây nhằm xác định chính sách cụ thể cho bài toán nhận bao, không thay cho một bài học BA tổng quát.

1. Khi nào sự giữ hàng chuyển sang kho đến: lúc dỡ xuống, quét nhận, ký bàn giao hay một mốc khác? Nếu các mốc khác nhau, hệ thống ghi thế nào để không bỏ trống thực tế giữ hàng?
2. “Nguyên niêm phong” bao gồm các tiêu chí quan sát nào? Kiểm vỏ bao có phải tiêu chí độc lập? Trường hợp không đọc được số phải đi luồng nào?
3. Ai có quyền nhận có ngoại lệ, ai cho mở bao, ai được hiệu chỉnh? Trường hợp người giao không cùng xác nhận có thủ tục dự phòng nào?
4. Bảng kê nào là nguồn đối chiếu đã chốt? Nếu sửa bảng kê sau bàn giao thì chênh lệch giữa các phiên bản được xác nhận ra sao?
5. Bao có tái sử dụng không? Hệ thống nhận diện mỗi lần đóng và thay niêm phong như thế nào?
6. Nhận bao có cập nhật suy ra vị trí của kiện không? Báo cáo nào được dùng số suy ra, báo cáo nào bắt buộc dựa trên quét kiện thực tế?
7. Nhận từng phần chuyến được phép đến đâu? Điều kiện hoàn tất dỡ, hoàn tất bàn giao và hoàn tất kiểm nội dung có được tách riêng không?
8. Ngoại tuyến được phép trong những điều kiện nào? Bằng chứng nào phải có tại chỗ, ai xử lý khi dữ liệu đồng bộ mâu thuẫn?
9. Khi mở bao thiếu/thừa/sai mã, thời hạn lập chênh lệch và người nhận xử lý được quy định ra sao? Bằng chứng nào cần giữ để đối chiếu giữa các chặng?
10. Lưu bằng chứng bao lâu, ai được xem và ai được sửa? Ảnh/chứng từ chỉ nên chứa thông tin cần thiết, tránh thu thêm dữ liệu người nhận cuối không phục vụ việc nhận bao.

Kết quả phân tích nên là các quy tắc và ví dụ có thể kiểm thử, không chỉ một câu “hệ thống hỗ trợ nhận bao nguyên niêm phong”. Đặc biệt, các ngưỡng cân sai lệch, thời hạn đối chiếu hoặc yêu cầu ảnh phải lấy từ chính sách đã thống nhất; không tự tạo con số chung cho mọi kho.

## 11. Tiêu chí nghiệm thu cho chức năng nhận bao

Các tiêu chí sau cần được điều chỉnh theo quy trình đã chốt. Chúng kiểm tra kết quả vận hành, không quy định một giải pháp triển khai duy nhất.

| Mã | Điều kiện và thao tác | Kết quả cần thấy |
|---|---|---|
| AC-01 | Đúng bao/lần bàn giao, số niêm phong khớp, kiểm tra đạt, xác nhận nhận | Tăng một bao đã tiếp quản; hiện chưa kiểm nội dung; lưu người, thời gian và nguồn bảng kê |
| AC-02 | Một sự kiện gửi lại nhiều lần vì mất phản hồi | Trả cùng kết quả nghiệp vụ, không tăng số bao và không tạo chuyển giao lặp |
| AC-03 | Hai mã sự kiện khác nhau cùng xác nhận một bao trong cùng lần bàn giao | Chỉ một xác nhận tiếp quản có hiệu lực; lượt lặp được nhận diện, xung đột có đường xử lý |
| AC-04 | Bao có niêm phong nhìn nguyên nhưng khác số | Không nhận bình thường như khớp kê; giữ số dự kiến và quan sát; yêu cầu luồng ngoại lệ theo quyền |
| AC-05 | Niêm phong khớp nhưng vỏ bao rách | Không tự đạt kiểm tra tổng; lưu bất thường vỏ bao và phân luồng phù hợp |
| AC-06 | Nhận 2/3 bao, một bao được quét hai lần | Tổng nhận là 2 bao; bao chưa giao không đổi thành đã nhận; lần bàn giao vẫn thể hiện phạm vi còn lại |
| AC-07 | Đã nhận bao khai 12 kiện nhưng chưa mở | Không hiển thị 12 kiện như đã thực kiểm; không tạo 12 bản ghi quét kiện giả |
| AC-08 | Mở bao và chỉ đối chiếu được 11/12 mã, không có thừa | Ghi 11 mã khớp, 1 mã chênh lệch trong phạm vi kiểm; giữ lịch sử nhận niêm phong trước đó |
| AC-09 | Sự kiện mở tới trung tâm trước sự kiện nhận offline | Có chờ liên kết/ngoại lệ; sau khi nhận hợp lệ đồng bộ không lùi trạng thái đã mở và không mất mốc thời gian gốc |
| AC-10 | Chưa đồng bộ hoặc có xung đột | Người dùng phân biệt được chờ đồng bộ, đã xác nhận trung tâm và cần xử lý; không chỉ có nhãn thành công chung |
| AC-11 | Cùng mã bao xuất hiện trong một lần sử dụng hợp lệ mới | Không bị khử trùng nhầm với giao dịch cũ; lịch sử hai lần sử dụng được phân biệt |
| AC-12 | Nhận bao chứa kiện có COD | Không tự ghi tiền đã thu, không hoàn tất lần giao cuối; đối soát COD giữ bằng chứng và trạng thái riêng |
| AC-13 | Người không có quyền yêu cầu mở bao ngoại lệ hoặc sửa kết quả nhận | Không áp dụng thay đổi trái quyền; ghi nhận yêu cầu bị chặn theo cơ chế kiểm soát |
| AC-14 | Hiệu chỉnh liên kết nhầm sau khi đã mở bao | Giữ bản gốc, lý do và người duyệt; xác định ảnh hưởng đến các sự kiện sau, không xóa lịch sử âm thầm |

Ngoài các kịch bản đơn lẻ, cần thử đường đi trọn vẹn từ nhận từng phần, nhận ngoại lệ, mở kiểm, đến đóng chênh lệch. Một chức năng có thể đúng ở màn hình nhận nhưng sai ở báo cáo cuối nếu cộng lẫn số kiện khai với số kiện thực kiểm.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhận bao khai 12 kiện rồi đánh dấu 12 kiện đã quét | Trộn khai báo với quan sát; báo cáo thực kiểm và năng suất tăng giả | Lưu 12 ở số khai báo, để số thực kiểm chưa xác định; chỉ tạo sự kiện quét kiện khi có thao tác thật |
| Chọn “nguyên niêm phong” dù số quan sát khác bảng kê | Gộp tình trạng nhìn thấy với kết quả khớp số; ngoại lệ biến mất | Lưu riêng NP-933 dự kiến và NP-939 quan sát; chuyển luồng khác số dù tình trạng nhìn thấy đạt |
| Đếm lượt quét thành số bao hoặc khử trùng mã bao suốt đời | Thiếu khóa sự kiện và phạm vi lần sử dụng; đếm thừa lần này hoặc bỏ sót lần nhận mới | Gửi lại cùng mã sự kiện chỉ có một hiệu lực; kiểm tra trùng tiếp quản theo bao, lần sử dụng, lần bàn giao; giữ các lượt quét để tra cứu |
| Lấy bản ghi đến cuối cùng làm trạng thái mới nhất | Không phân biệt thời điểm thao tác với thời điểm nhận dữ liệu; nhật ký nhận đến muộn có thể làm bao đã mở quay về chưa mở | Giữ hai thời điểm, liên kết nhận–mở cùng đối tượng; chờ tiền đề khi cần và chỉ cập nhật lịch sử hợp lệ, không lùi mốc mở |
| Cộng 19 kiện đã kiểm với 10 kiện khai thành 29 kiện thực nhận | Không tách phạm vi kiểm; người điều phối tưởng toàn bộ hàng đã được xác minh | Báo riêng 19 mã khớp trong 20 mã đã kiểm và 10 kiện khai báo chưa kiểm; không tổng hợp thành một số thực kiểm |
| Xóa bản ghi nhận cũ khi phát hiện thiếu hoặc chọn nhầm lần bàn giao | Muốn làm hồ sơ “sạch”; mất chuỗi căn cứ và ảnh hưởng tới các bước sau | Tạo hiệu chỉnh có lý do, quyền duyệt, liên kết bản gốc và đánh giá ảnh hưởng; giữ sự kiện quan sát ban đầu |
| Dùng chữ ký nhận bao để quy trách nhiệm thiếu hàng hoặc hoàn tất COD | Mở rộng phạm vi xác nhận vượt nội dung đã kiểm; tranh chấp và chênh tiền không được xử lý đúng | Ghi rõ nhận bao chưa kiểm nội dung; dùng chuỗi đóng–nhận–mở để xác minh thiếu, dùng POD và chứng từ thu/đối soát riêng cho giao cuối và COD |

## Bài thực hành

Các bài độc lập, dùng hàng hóa thông thường và quy trình bàn giao hợp lệ. Không cộng dữ liệu giữa các bài.

### Bài 1. Tách số khai báo và số thực kiểm

**Đầu vào:** BG-510-01 có ba bao C, D, E lần lượt khai 5, 7, 4 kiện. Kho mới nhận C và D; mã bao, số niêm phong, vỏ bao đạt kiểm tra theo quy trình; cả hai chưa mở. E vẫn thuộc bên giao. Có đủ xác nhận tiếp quản cho C và D.

**Yêu cầu đầu ra:** Viết một bảng chỉ tiêu gồm số bao nhận, số bao còn chờ, số kiện khai báo của bao đã nhận, số kiện thực kiểm và kết quả hoàn tất BG. Thêm một câu xác nhận đúng phạm vi, không dùng số 0 thay “chưa kiểm”.

### Bài 2. Chọn quyết định nhận có ngoại lệ

**Đầu vào:** BG-620-01 dự kiến nhận bao F, bảng kê v2 ghi niêm phong S-202, 6 mã kiện. Tại kho đọc được S-209, quan sát niêm phong còn nguyên, vỏ bao không thấy bất thường. Bảng quyền cho phép ca trưởng nhận giữ riêng nhưng chỉ quản lý kho được duyệt mở; ca trưởng đã đồng ý nhận giữ riêng. Chưa có chứng từ giải thích khác số.

**Yêu cầu đầu ra:** Ghi ba chiều kết quả nhận diện/đối chiếu/tình trạng; mô tả quyết định tiếp quản, trạng thái nội dung, bằng chứng bắt buộc để tra cứu và người có quyền cho mở. Viết hai tiêu chí Given–When–Then: một cho nhận giữ riêng, một cho yêu cầu mở của nhân viên chưa có quyền.

### Bài 3. Xử lý trùng và dữ liệu đến sai thứ tự

**Đầu vào:** Bao G ở lần sử dụng U-03, BG-730-01 được nhận offline bằng sự kiện R-31 lúc 10:00; nhận đã đủ bằng chứng theo quy trình offline được duyệt. O-32 là sự kiện mở lúc 10:15, đối chiếu đúng 4/4 mã. Trung tâm nhận O-32 lúc 10:16, nhận R-31 lúc 10:30, rồi nhận lại cùng R-31 lúc 10:31. Một lượt quét R-33 độc lập lúc 10:02 cũng xác nhận cùng bao/lần sử dụng/BG, không khác kết quả quan sát; R-33 tới trung tâm lúc 10:32. Thời gian thực hiện trong đề được xác minh tin cậy.

**Yêu cầu đầu ra:** Lập bảng quyết định xử lý O-32, R-31, bản gửi lại R-31 và R-33; nêu số lần chuyển giao có hiệu lực, trạng thái cuối, hai loại thời điểm cần giữ và lý do không được lùi bao về chưa mở.

### Bài 4. Kiểm nội dung và giới hạn kết luận

**Đầu vào:** Kho N nhận hai bao trong lần bàn giao BG-409-02, bảng kê phiên bản 3 có danh sách mã kiện:

- Bao A khai 9 kiện, niêm phong dự kiến S-101.
- Bao B khai 6 kiện, niêm phong dự kiến S-102.
- Nhân viên quét A hai lần, ghi số S-101 khớp và tình trạng quan sát đạt; xác nhận đã tiếp quản A.
- B có niêm phong quan sát S-108 nhìn nguyên vẹn. Theo quyền được giao, kho tiếp quản B để giữ riêng, ghi ngoại lệ, chưa mở.
- Khi mở A, tìm thấy đúng 8 mã trong danh sách của A và 1 kiện mã X không thuộc danh sách của A hoặc B. Không có mã trùng trong 9 kiện nhìn thấy.
- Thiết bị mất kết nối lúc nhận; dữ liệu mở A lên trung tâm trước dữ liệu nhận A. Chưa có kết quả điều tra về kiện X và mã dự kiến chưa tìm thấy.

**Yêu cầu đầu ra:** Lập báo cáo ngắn trả lời đủ năm điểm sau:

- Kho đang giữ mấy bao; bao nào nhận bình thường, bao nào nhận ngoại lệ?
- Có thể nói A đủ 9 kiện theo kê không? Tách số kiện thực kiểm, số mã khớp, mã thiếu/chưa tìm thấy và kiện ngoài kê.
- Có thể kết luận tổng số kiện thực tế của cả hai bao là 15 không?
- Xử lý lượt quét trùng và thứ tự đồng bộ ra sao?
- Bằng chứng đủ để xác định bên làm sai nội dung A hoặc hoàn tất giao cuối cho vận đơn liên quan không?

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Bảng đúng: đã nhận **2 bao**, còn chờ **1 bao E**, số kiện khai báo của C và D là **12**, số thực kiểm **chưa xác định**, BG **chưa hoàn tất theo phạm vi ba bao**. Câu xác nhận: “Kho đã tiếp quản C và D, đã đối chiếu bao/niêm phong theo quy trình; 12 kiện là khai báo, chưa mở kiểm nội dung; E chưa bàn giao.” Không ghi thực kiểm bằng 0 vì 0 sẽ ngụ ý đã kiểm và không thấy kiện nào.

**Bài 2.** Nhận diện: đúng bao F; đối chiếu: S-209 khác S-202; quan sát: niêm phong nguyên vẹn, vỏ bao không thấy bất thường trong phạm vi kiểm. Kho đã tiếp quản có ngoại lệ, giữ riêng; nội dung chưa mở/chưa kiểm, 6 kiện vẫn là khai báo. Hồ sơ phải gắn F với lần sử dụng/BG-620-01, bảng kê v2, hai số niêm phong, kết quả quan sát, người giao/nhận, ca trưởng phê duyệt, thời điểm, vị trí và chứng cứ/biên bản theo quy trình. Chỉ quản lý kho có quyền duyệt mở theo dữ kiện đề.

- Given bao F đúng nhưng S-209 khác S-202 và ca trưởng cho nhận giữ riêng; When xác nhận tiếp quản; Then ghi một bao đang giữ có ngoại lệ khác số, giữ cả hai số, chưa kiểm nội dung, không nhận bình thường. Vì quyền nhận giữ riêng không làm khác số trở thành khớp.
- Given F còn chờ duyệt mở và nhân viên không có quyền yêu cầu mở; When nhân viên gửi thao tác mở; Then không cấp phép/không ghi đã mở, giữ trạng thái chờ và ghi yêu cầu bị chặn theo cơ chế kiểm soát. Vì thẩm quyền nhận không thay thế thẩm quyền mở.

**Bài 3.** Quyết định xử lý:

| Dữ liệu đến | Xử lý nghiệp vụ |
|---|---|
| O-32 đến 10:16 | Giữ sự kiện mở, chờ liên kết tiền đề nhận theo quy trình; không bỏ dữ liệu và không tự bịa bản nhận |
| R-31 đến 10:30 | Kiểm tra bằng chứng offline và liên kết chuỗi nhận 10:00 → mở 10:15; một tiếp quản có hiệu lực, nội dung kiểm đủ 4/4 |
| R-31 gửi lại 10:31 | Trả lại kết quả sự kiện cũ; không tăng số bao hoặc tạo chuyển giao mới |
| R-33 đến 10:32, cùng phạm vi nhận | Lưu lượt quét, nhận diện trùng tiếp quản; không tạo lần đổi bên giữ thứ hai |

Cuối cùng có **một chuyển giao có hiệu lực**, G đã tiếp quản và đã mở, kiểm khớp 4/4. Giữ thời điểm thực hiện và thời điểm trung tâm tiếp nhận cho từng sự kiện; không gán 10:30 làm giờ nhận vật lý. Dữ liệu nhận đến muộn chỉ bổ sung tiền đề lịch sử, không phủ định sự kiện mở hợp lệ đã xảy ra sau đó. Nếu xuất hiện mâu thuẫn quan sát, vị trí hoặc thời gian ngoài dữ kiện đề, cần mở xử lý xung đột thay vì coi là lượt trùng vô hại.

**Bài 4.** Báo cáo đủ năm điểm:

- Kho đang giữ **2 bao**. A nhận bình thường trong phạm vi kiểm vỏ/niêm phong đã thực hiện; B nhận có ngoại lệ khác số niêm phong. Hai lượt quét A không tạo thành hai bao.
- Không thể nói A đúng đủ theo kê: A có **9 kiện thực kiểm**, **8 mã khớp**, **1 mã dự kiến chưa tìm thấy** và **1 kiện ngoài kê X**. Đủ tổng số không đồng nghĩa đúng nội dung. Chưa được gán X vào B hoặc sửa danh sách A để làm khớp.
- Không thể kết luận cả hai bao có 15 kiện thực tế đã kiểm. B khai 6 kiện nhưng chưa mở; chỉ biết 9 kiện đã thực kiểm ở A và 6 kiện khai báo chưa kiểm ở B, không cộng hai mức bằng chứng.
- Xác nhận tiếp quản A chỉ có hiệu lực một lần trong đúng lần sử dụng/BG. Giữ dấu vết quét, cho sự kiện mở chờ liên kết nếu nhận chưa tới; khi nhận hợp lệ đồng bộ thì ghép chuỗi mà không lùi A về chưa mở. Nếu thời gian hoặc vị trí mâu thuẫn thì xác minh.
- Chưa đủ để xác định bên làm sai. Cần chuỗi chứng cứ đóng, bàn giao và mở bao để tìm nguyên nhân; nhận kho không thay thế POD giao cuối, kết quả từng lần giao hoặc chứng từ COD.

</details>

## Câu hỏi tự kiểm tra

1. “Niêm phong quan sát nguyên vẹn” và “số niêm phong khớp bảng kê” là một kết quả hay hai kết quả độc lập? Vì sao?
2. Một ảnh niêm phong rõ nét nhưng không gắn mã bao/lần bàn giao có đủ thay nhật ký bàn giao không?
3. Vì sao bao đã nhận nhưng chưa mở cần số kiện thực kiểm là chưa xác định thay vì bằng 0?
4. Vị trí kiện suy ra theo bao khác quét thực nhận từng kiện ở điểm nào? Có được tính hai loại như nhau trong năng suất quét không?
5. Khi thấy chênh lệch sau mở, vì sao không sửa bản ghi nhận ban đầu thành “niêm phong có vấn đề” nếu lúc nhận đã ghi quan sát đạt?
6. Kiện đã quét tại kho có COD dự kiến 600.000 đồng; bảng kê tiền sau giao ghi 600.000 đồng nhưng đối soát thực có 550.000 đồng. Có thể dùng nhận bao để đóng chênh 50.000 đồng không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Hai kết quả độc lập.** Tình trạng quan sát mô tả cái nhìn thấy; khớp số là đối chiếu giá trị quan sát với nguồn khai báo. Niêm phong có thể nguyên vẹn nhưng khác số nên vẫn phải xử lý ngoại lệ.
2. **Không đủ.** Ảnh chỉ có ích khi liên kết đáng tin với đúng đối tượng và sự kiện; thiếu liên kết không chứng minh ai nhận bao nào và trong phạm vi nào. Cần bổ sung nguồn liên kết, không tự coi ảnh là chứng từ bàn giao hoàn chỉnh.
3. **Vì chưa có phép kiểm.** Số 0 là một kết quả định lượng, còn chưa xác định thể hiện chưa kiểm nội dung. Gộp hai giá trị làm báo cáo tưởng kho đã mở bao mà không thấy hàng.
4. **Vị trí suy ra dựa trên quan hệ chứa khai báo; quét kiện là nhận dạng kiện tại bước thực hiện.** Phải gắn nguồn theo bao và phiên bản bảng kê cho dữ liệu suy ra. Không tính nó như lượt quét thực, nếu không sẽ báo sai bằng chứng và năng suất.
5. **Vì hai quan sát thuộc hai thời điểm và phạm vi khác nhau.** Chênh nội dung là bằng chứng mới, không tự chứng minh quan sát ban đầu sai hoặc bên nào gây thiếu. Giữ bản nhận gốc, bổ sung sự kiện mở và vụ việc; nếu thật sự nhập sai thì hiệu chỉnh có lý do và dấu vết.
6. **Không.** Nhận kho không chứng minh tiền đã thu hay tiền đã bàn giao. Giữ chênh COD 50.000 đồng ở luồng đối soát, kiểm chứng bằng chứng thu và bàn giao tiền; không xóa chênh bằng xác nhận lại bao hoặc sửa kết quả nhận hàng.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận nhận gắn đúng mã bao, lần sử dụng, lần bàn giao và phiên bản bảng kê đã chốt.
- [ ] Lưu riêng số niêm phong dự kiến, số quan sát, kết quả khớp số và tình trạng quan sát; ca khác số không đạt như khớp số.
- [ ] Kiểm vỏ bao là điều kiện riêng; niêm phong đạt không che mất bất thường vỏ bao.
- [ ] Nhãn xác nhận nêu rõ phạm vi đã kiểm, người nhận, thời điểm và vị trí/bên đang giữ; quét chưa xác nhận không tự thành tiếp quản.
- [ ] Nhận 2/3 bao không hoàn tất cả phạm vi BG; báo cáo cho thấy rõ bao chưa bàn giao.
- [ ] Số kiện khai báo, số thực kiểm, số mã khớp, mã chưa tìm thấy và kiện ngoài kê không bị cộng lẫn; chưa kiểm khác 0.
- [ ] Gửi lại cùng sự kiện và hai lượt quét độc lập cùng phạm vi không làm tăng hai lần số bao hoặc chuyển giao; lần sử dụng mới vẫn nhận được.
- [ ] Ngoại tuyến phân biệt chờ đồng bộ, được trung tâm xác nhận và xung đột; có bằng chứng tại chỗ theo thủ tục được phép.
- [ ] Sự kiện mở đến trước nhận được giữ để liên kết; nhận đến muộn không làm bao đã mở quay về chưa mở và giữ cả hai loại thời điểm.
- [ ] Nhận ngoại lệ, duyệt mở và hiệu chỉnh tuân thủ từng quyền; sửa sai giữ bản gốc, lý do, người duyệt và đánh giá ảnh hưởng sau đó.
- [ ] Nhận bao/quét kiện không tạo POD, kết quả giao cuối hoặc tiền COD đã thu; chênh COD có luồng đối soát riêng.
- [ ] Chứng cứ xem lại được đúng sự kiện, chỉ người có quyền được truy cập; thiếu bằng chứng hoặc chưa xác minh không bị biến thành kết luận trách nhiệm.

## Kết luận

Xác nhận nhận bao nguyên niêm phong là một **xác nhận có giới hạn**: bao nào đã được chuyển giao, ai đang giữ, đã quan sát gì và dựa trên bảng kê nào. Thiết kế đúng phải giữ riêng số liệu khai báo, quan sát niêm phong, tiếp quản vật lý và kiểm nội dung. Khi bằng chứng chưa đủ, trạng thái “chưa kiểm” hoặc “đang có ngoại lệ” chính xác và hữu ích hơn một chữ “đã nhận đủ” không có căn cứ.


## Tài liệu tham khảo

Các chuẩn dưới đây dùng để tra cứu cách mô hình hóa truy vết và phạm vi sự kiện, không thay quy trình nhận bao, thỏa thuận trách nhiệm hoặc tiêu chí quan sát do doanh nghiệp phê duyệt. Tại cổng chính thức GS1 Standards, tra theo đúng tên chuẩn và phiên bản doanh nghiệp áp dụng.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy vết, đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để tách nhận bao khỏi mở/kiểm kiện; sự kiện truy vết không tự bảo đảm nội dung chưa quan sát.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/standards): Tra bộ từ vựng chuẩn cho bước nghiệp vụ và tình trạng trong sự kiện EPCIS; hỗ trợ ánh xạ nhận, mở/tách đơn vị gom và ngoại lệ mà không gộp mọi kết quả thành “thành công”.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra các sự kiện theo dõi trọng yếu và dữ liệu cần thu thập theo chuỗi cung ứng, dùng rà soát thông tin bàn giao và tính liên tục của căn cứ qua các bên giữ hàng.
