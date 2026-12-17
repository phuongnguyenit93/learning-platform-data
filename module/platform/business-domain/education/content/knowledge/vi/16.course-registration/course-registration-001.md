# Trạng thái dự kiến, gửi đăng ký và được xác nhận

> **Trọng tâm:** Phân biệt lựa chọn dự kiến, yêu cầu đã tiếp nhận và cam kết tham gia lớp đã được xác nhận bằng bằng chứng nghiệp vụ. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi điều kiện học vụ và suất lớp được kiểm tra tại lúc chấp thuận theo đúng cơ sở, chương trình của khóa và phiên bản chính sách; thông báo gửi thành công không thay thế quyết định cấp chỗ.

Trong giao dịch đăng ký học phần, ba thông báo “đã thêm vào kế hoạch”, “đã nhận yêu cầu” và “đăng ký thành công” tạo ra ba kỳ vọng khác nhau. Nếu hệ thống dùng chung một nhãn “đã đăng ký”, sinh viên có thể tưởng mình đã có chỗ trong lớp dù yêu cầu vẫn đang được kiểm tra hoặc chỉ nằm trong danh sách chờ.

Bài học này phân tích các mốc nghiệp vụ đó: sinh viên đang định học gì, cơ sở đào tạo đã nhận yêu cầu nào, và cam kết nào thực sự được ghi nhận. Các quy tắc về tín chỉ, tiên quyết, học lại hay ưu tiên suất học dưới đây đều thuộc tình huống giả định, không phải quy định chung của mọi trường.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi giải thích một giao dịch cụ thể.
2. Xác định cam kết và bằng chứng tương ứng với ba mốc dự kiến, đã gửi và được xác nhận.
3. Kiểm chứng tiên quyết, lịch, hạn mức tín chỉ và suất lớp theo chương trình áp dụng cho khóa tại một cơ sở và phiên bản chính sách xác định.
4. Xử lý tranh suất cuối, gửi lại yêu cầu và nâng danh sách chờ mà không tạo trùng đăng ký hay vượt hạn mức.
5. Lập bộ kết quả nghiệm thu cho các nhánh học lại, phúc khảo và công nhận tín chỉ, không đánh đồng đăng ký học với đăng ký thi.

## 1. Xác định đúng đối tượng trước khi đặt trạng thái

Một học phần có thể được mở thành nhiều lớp trong một kỳ. Một sinh viên có thể gửi nhiều yêu cầu trong quá trình chọn lớp, nhưng không vì vậy mà có nhiều kết quả học tập cho cùng một lần học.

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ trong bài |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình; có mã, số tín chỉ, điều kiện học | CS201, Cấu trúc dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có lịch, sức chứa và trạng thái mở | CS201-01, kỳ HK1-2027 |
| Kỳ học | Khoảng tổ chức đào tạo và xét khối lượng đăng ký | HK1-2027 |
| Mục dự kiến | Lựa chọn sinh viên lưu để chuẩn bị; chưa tạo cam kết cấp chỗ | Dự kiến chọn CS201-01 |
| Lần đăng ký | Lần thực hiện nghiệp vụ đăng ký có mã, thời điểm gửi và kết quả xác định | Yêu cầu DK-801 gửi cho CS201-01 |
| Bản ghi tham gia lớp | Quan hệ sinh viên với lớp đã được chấp thuận; có vòng đời học và rút/hủy riêng | Sinh viên A có tên trong CS201-01 |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy chế thi | Lần thi kết thúc học phần của A |

Trong mô hình minh họa, **mỗi lần đăng ký được cấp mã khi yêu cầu được gửi**. Gửi lại do mất kết nối với cùng mã chống trùng không tạo lần đăng ký mới. Nếu sinh viên nhận kết quả từ chối, sửa lựa chọn rồi chủ động gửi một yêu cầu mới, đó là một lần đăng ký khác.

Có cơ sở đào tạo chỉ dùng thuật ngữ “lần đăng ký” cho lần đã được chấp thuận. Khi làm việc thực tế phải thống nhất cách gọi và mã định danh, không suy ra ý nghĩa chỉ từ tên bảng hay nhãn màn hình.

Hai phân biệt quan trọng:

- **Đăng ký học lại** tạo quan hệ học với lớp ở kỳ tương ứng theo chính sách áp dụng. Nó không tự tạo một lần thi, không tự sửa điểm cũ và không mặc nhiên được tính thêm tín chỉ tốt nghiệp.
- **Đăng ký thi lại** có thể chỉ tạo lần thi cho kết quả học đã có, nếu cơ sở đào tạo cho phép. Không được tự động chuyển nó thành đăng ký học lại.

## 2. Ba mốc chính và mức cam kết

| Mốc | Hệ thống đã cam kết điều gì? | Chưa được hiểu là gì? | Cách diễn đạt rõ |
|---|---|---|---|
| Dự kiến | Đã lưu lựa chọn vào kế hoạch của sinh viên | Có chỗ; đã đạt mọi điều kiện; đã phát sinh khoản phải thu | “Đã lưu dự kiến. Chưa giữ chỗ.” |
| Đã gửi đăng ký | Đã tiếp nhận yêu cầu có mã để xử lý | Đã được chấp thuận; đã vào danh sách lớp | “Đã nhận DK-801. Đang kiểm tra.” |
| Được xác nhận | Đã chấp thuận đăng ký và ghi nhận quan hệ với lớp theo chính sách áp dụng | Đã thanh toán; đủ điều kiện thi; đã hoàn thành học phần | “Đã xác nhận CS201-01, HK1-2027.” |

### 2.1. Dự kiến phục vụ chuẩn bị

Sinh viên có thể thêm nhiều phương án, đổi lớp và xem lịch dự kiến. Hệ thống có thể cảnh báo trùng lịch, thiếu tiên quyết hoặc lớp gần đầy để hỗ trợ lựa chọn.

Những kiểm tra này chỉ có giá trị tại thời điểm xem. Điểm có thể được công bố sau đó, một lớp có thể đổi lịch hoặc người khác có thể lấy suất cuối. Vì vậy:

- Lưu dự kiến không làm tăng số sinh viên đã được nhận vào lớp.
- Không được trừ sức chứa chỉ vì sinh viên xem lớp hoặc thêm vào kế hoạch.
- Không được đưa tên từ kế hoạch vào danh sách lớp chính thức.
- Nếu cơ sở có cơ chế giữ chỗ tạm thời, phải có trạng thái, thời hạn và quy tắc giải phóng riêng. Không ngầm coi mọi dự kiến là giữ chỗ.

### 2.2. Đã gửi chứng minh việc tiếp nhận, không chứng minh việc chấp thuận

Sau khi gửi, sinh viên cần nhận được mã yêu cầu, nội dung đã gửi và thời điểm tiếp nhận. Hệ thống có thể xử lý ngay hoặc xử lý sau, nhưng ý nghĩa tiếp nhận vẫn khác ý nghĩa xác nhận.

Trong thời gian chờ:

- Cho phép tra cứu kết quả bằng mã yêu cầu.
- Không hiển thị “thành công” nếu chưa biết kết quả chấp thuận.
- Không để sinh viên sửa nội dung một yêu cầu đang được xử lý mà không lưu vết.
- Nếu hỗ trợ rút yêu cầu, phải phân biệt rút trước khi xử lý với rút khỏi lớp sau khi đã xác nhận.

Thời gian chờ ngắn không phải lý do bỏ qua sự phân biệt này. Một giao diện có thể chuyển từ dự kiến sang xác nhận gần như tức thì, nhưng vẫn phải thể hiện đúng kết quả nếu phản hồi bị gián đoạn.

### 2.3. Được xác nhận là kết quả nghiệp vụ đã được ghi nhận

Ở mốc xác nhận, hệ thống phải đồng thời có bằng chứng rằng:

1. Yêu cầu áp dụng đúng sinh viên, lớp học phần và kỳ học.
2. Các điều kiện bắt buộc đã được kiểm tra bằng dữ liệu và chính sách hợp lệ.
3. Có chỗ theo quy tắc phân bổ của lớp.
4. Quan hệ sinh viên với lớp được ghi nhận bền vững, không trùng.
5. Việc tiêu thụ một suất và việc ghi nhận sinh viên vào lớp không mâu thuẫn nhau.

Một email thông báo được gửi thành công không phải bằng chứng đủ cho cả năm điều trên. Nguồn xác nhận là kết quả giao dịch và bản ghi nghiệp vụ, còn email chỉ là kênh thông báo.

## 3. Tách kết quả yêu cầu khỏi trạng thái tham gia lớp

Ba mốc chính chưa đủ để mô tả mọi kết quả. Có yêu cầu bị từ chối, vào danh sách chờ hoặc được sinh viên rút lại.

Để tránh một trường trạng thái phải gánh quá nhiều ý nghĩa, có thể tách như sau:

| Phạm vi | Trạng thái minh họa | Diễn giải |
|---|---|---|
| Yêu cầu đăng ký | Đã tiếp nhận, đang xử lý, đã chấp thuận, bị từ chối, đã rút yêu cầu | Trả lời “yêu cầu này đã được giải quyết thế nào?” |
| Danh sách chờ | Đang chờ, đã được nâng lên đăng ký, đã rời danh sách, hết hiệu lực | Trả lời “sinh viên có còn được xét khi xuất hiện suất không?” |
| Quan hệ với lớp | Đã xác nhận, đã rút khỏi lớp, bị hủy theo quyết định | Trả lời “sinh viên có đang được ghi nhận học lớp này không?” |
| Nghĩa vụ học phí | Chưa xác lập, đã ghi nhận khoản phải thu, đã thanh toán hoặc trạng thái khác theo chính sách | Trả lời câu hỏi về tài chính, không thay trạng thái học tập |

Một yêu cầu đã chấp thuận vẫn giữ kết quả lịch sử đó khi sinh viên rút khỏi lớp về sau. Thay đổi nằm ở quan hệ tham gia lớp và giao dịch rút tương ứng. Cách này giữ được câu trả lời cho cả “đã từng được nhận chưa?” và “hiện còn học lớp này không?”.

Luồng nhìn từ sinh viên:

```mermaid
flowchart TD
    D["Dự kiến, chưa giữ chỗ"] -->|Gửi và được tiếp nhận| S["Đã gửi, có mã yêu cầu"]
    S --> K["Kiểm tra học vụ, lịch, hạn mức và suất"]
    S -->|Rút hợp lệ trước khi giải quyết| Q["Đã rút yêu cầu"]
    K -->|Không đạt điều kiện| T["Bị từ chối, có lý do"]
    K -->|Đủ điều kiện nhưng hết chỗ và đồng ý chờ| W["Danh sách chờ, chưa có chỗ"]
    K -->|Đạt mọi điều kiện và được cấp suất| C["Được xác nhận, có quan hệ với lớp"]
    W -->|Có suất và đến lượt xét lại| K
    C -->|Giao dịch rút hoặc hủy được chấp thuận| R["Quan hệ với lớp đã rút hoặc bị hủy"]
```

Sơ đồ có tám nút, mô tả góc nhìn tổng hợp của sinh viên chứ không gộp mọi nút vào một trường trạng thái. Khi không đủ điều kiện hoặc không đồng ý chờ, yêu cầu phải nhận kết quả rõ ràng; không được treo vô hạn ở trạng thái đang xử lý.

Danh sách chờ không đi thẳng thành xác nhận chỉ vì bộ đếm chỗ trống tăng. Việc nâng từ danh sách chờ phải kiểm tra lại điều kiện tại lúc cấp chỗ.

## 4. Bộ dữ kiện dùng để kiểm chứng

Dùng cơ sở giả định **Học viện Minh Họa**, mã **HV-MH**. Đây là dữ liệu học tập do bài đặt ra.

### 4.1. Chương trình và chính sách

| Nội dung | Phiên bản và quy tắc của tình huống |
|---|---|
| Chương trình áp dụng | CNTT-K25-v1 dành cho khóa tuyển sinh K25 |
| Kỳ đăng ký | HK1-2027 của HV-MH |
| Chính sách đăng ký | DK-HV-MH-v3, có hiệu lực trong đợt đăng ký đang xét |
| Giới hạn khối lượng | Tối đa 20 tín chỉ đang được xác nhận trong kỳ; mục dự kiến và mục chờ không chiếm hạn mức |
| Tiên quyết CS201 | CS101 phải có kết quả chính thức từ 5,0 trở lên, hoặc có quyết định công nhận tương đương còn hiệu lực đáp ứng CS101 |
| Điểm đang phúc khảo | Dùng kết quả chính thức hiện có cho đến khi quyết định điều chỉnh có hiệu lực; đơn phúc khảo chưa có kết quả không thay điểm |
| Học lại | Cho phép người chưa đạt CS201 đăng ký học lại; người đã đạt không thuộc diện học lại của tình huống này |
| Trùng lịch | Không nhận hai lớp có buổi học bắt buộc giao nhau; xét cả ngày, giờ và các tuần thực học |
| Suất lớp | Cấp theo thứ tự giao dịch được chấp thuận; không dùng thời điểm bấm nút trên thiết bị để phân xử |
| Danh sách chờ | Sinh viên phải đồng ý tham gia; không giữ chỗ hay tạo học phí; khi cấp chỗ phải kiểm tra lại điều kiện |
| Học phí | Xác nhận đăng ký tạo căn cứ ghi nhận khoản phải thu theo biểu phí riêng; không yêu cầu đã thanh toán mới xác nhận trong ví dụ này |

Việc DK-HV-MH-v3 áp dụng cho đợt đăng ký và CNTT-K25-v1 áp dụng cho khóa là **hai quyết định hiệu lực khác nhau**. Không được lấy chương trình mới nhất của toàn trường thay cho chương trình đã được gán cho sinh viên.

Nếu trường thay chính sách giữa đợt, cần quyết định chuyển tiếp: yêu cầu đã tiếp nhận tiếp tục dùng bản cũ hay chuyển sang bản mới. Không tự hồi tố quy định mới lên kết quả đã xác nhận.

### 4.2. Lớp và sinh viên

- CS201 có 3 tín chỉ. Lớp **CS201-01** thuộc HK1-2027, sức chứa 30, hiện có 29 đăng ký đang hiệu lực.
- CS201-01 học thứ Ba, 09:00–11:00, các tuần 1–15 của kỳ, theo lịch và múi giờ của HV-MH.
- Sinh viên **An** thuộc K25, có 16 tín chỉ đã xác nhận; CS101 chính thức 6,0; chưa đạt CS201. Lịch đã xác nhận của An có một lớp thứ Ba 13:00–15:00.
- Sinh viên **Bình** thuộc K25, có 17 tín chỉ đã xác nhận; có quyết định CN-17 đã duyệt, công nhận kết quả bên ngoài tương đương CS101 theo CNTT-K25-v1; chưa đạt CS201. Bình không có buổi học bắt buộc giao với CS201-01.
- Cả hai đang đủ trạng thái học vụ để đăng ký, trong thời gian được phép, không có lệnh chặn và chưa có đăng ký CS201 khác trong kỳ.

An và Bình đều có thể đạt điều kiện cá nhân: An có 19 tín chỉ nếu được nhận, Bình có 20. Tuy nhiên chỉ còn một suất, nên không thể đồng thời xác nhận cả hai vào CS201-01 nếu sức chứa không được người có thẩm quyền thay đổi.

## 5. Sản phẩm mẫu: một giao dịch đăng ký từ đầu đến cuối

### Bước 1: Lưu dự kiến

An thêm CS201-01 vào kế hoạch. Hệ thống cho xem:

- Lớp, học phần, kỳ và 3 tín chỉ.
- Lịch dự kiến kết hợp với lịch đã xác nhận.
- Kết quả kiểm tra sơ bộ và thời điểm kiểm tra.
- Dòng “chưa giữ chỗ”.

Số đăng ký của lớp vẫn là 29. Tổng tín chỉ đã xác nhận của An vẫn là 16; có thể hiển thị thêm tổng **dự kiến nếu được nhận** là 19, nhưng không gộp hai con số.

### Bước 2: Gửi lựa chọn

An gửi CS201-01. Hệ thống tiếp nhận yêu cầu DK-801, lưu lựa chọn không thay đổi và cấp khóa chống gửi trùng cho thao tác này.

Nếu hệ thống chưa xử lý xong, phản hồi hợp lệ là “đã tiếp nhận”. Nếu thông tin đầu vào không đủ để tiếp nhận, phản hồi phải nói rõ chưa tạo yêu cầu, thay vì cấp mã giả rồi bỏ quên.

### Bước 3: Kiểm tra tại ranh giới chấp thuận

Hệ thống xác định CNTT-K25-v1 và DK-HV-MH-v3, sau đó kiểm tra tiên quyết, hạn mức, lịch, trùng đăng ký, trạng thái học vụ và quyền tiếp cận lớp. Sức chứa được kiểm tra cùng thời điểm quyết định nhận chỗ.

Kết quả kiểm tra sơ bộ ở bước 1 chỉ hỗ trợ trải nghiệm. Nó không thay thế kiểm tra này.

### Bước 4: Ghi nhận kết quả

Nếu mọi điều kiện vẫn đạt và suất còn khả dụng:

- DK-801 có kết quả chấp thuận.
- Một bản ghi tham gia CS201-01 của An được tạo.
- Số đăng ký đang hiệu lực tăng từ 29 lên 30.
- Khối lượng đã xác nhận của An tăng từ 16 lên 19 tín chỉ.
- Hệ thống ghi nhận căn cứ cho nghiệp vụ học phí theo chính sách của ví dụ.

Phần cấp suất và ghi nhận tham gia phải là một kết quả thống nhất. Không có trạng thái thành công mà sinh viên không có trong lớp, hoặc có tên trong lớp nhưng không chiếm suất.

### Bước 5: Trả kết quả và công bố cho bên liên quan

Sinh viên nhận tên lớp, kỳ, mã xác nhận và trạng thái cuối. Danh sách lớp chính thức dùng bản ghi tham gia, không dùng các yêu cầu còn chờ.

Nếu việc gửi email hoặc đồng bộ màn hình giảng viên bị chậm, giao dịch đã xác nhận không tự bị đảo ngược. Cần sửa luồng thông báo/đồng bộ và hiển thị trạng thái cập nhật phù hợp.

### Bộ kết quả nghiệm thu hoàn chỉnh

Dùng đúng bộ dữ kiện HV-MH ở mục 4. Các hàng dưới là nhánh kiểm chứng độc lập của DK-801, không cộng dồn số lượng giữa các hàng.

| Điều kiện và hành động | Kết quả yêu cầu | Quan hệ với lớp và số liệu cuối | Thông tin trả cho An |
|---|---|---|---|
| An lưu dự kiến, chưa gửi | Chưa có DK-801 | Chưa có quan hệ mới; lớp 29/30; An 16 tín chỉ đã xác nhận | CS201-01 dự kiến, tổng nếu được nhận là 19; chưa giữ chỗ |
| An gửi, DK-801 được tiếp nhận nhưng chưa quyết định | Đã tiếp nhận | Chưa tạo quan hệ chính thức; lớp vẫn 29/30 nếu chưa có giao dịch khác; An vẫn 16 | Mã DK-801, lớp, kỳ và trạng thái đang kiểm tra |
| An được chấp thuận trước yêu cầu cạnh tranh | Đã chấp thuận | Đúng một quan hệ An–CS201-01; lớp 30/30; An 19 | Đã xác nhận, DK-801, HK1-2027, 19/20 tín chỉ |
| DK-801 đã chấp thuận nhưng An gửi lại cùng khóa do mất phản hồi | Trả lại kết quả chấp thuận cũ | Vẫn một quan hệ, lớp 30/30, An 19; không tăng thêm | Cùng mã và kết quả đã lưu, không tạo xác nhận thứ hai |
| Bình đã lấy suất cuối trước khi DK-801 được xét; An đồng ý chờ | Chưa chấp thuận đăng ký; ghi nhận kết quả chuyển chờ | Chưa có quan hệ chính thức của An; lớp 30/30; An vẫn 16 | Đã vào danh sách chờ, chưa có chỗ; sẽ kiểm tra lại khi xét cấp suất |

Trong nhánh xác nhận, hồ sơ quyết định phải truy vết được HV-MH, K25, CNTT-K25-v1, DK-HV-MH-v3, HK1-2027, CS201/CS201-01, CS101 chính thức 6,0, lịch đã kiểm tra và khối lượng 16 → 19. Nhánh hết chỗ lưu căn cứ suất và sự đồng ý tham gia chờ, không giả lập một bản ghi tham gia lớp để biểu diễn việc chờ.

Bốn quyết định thiết kế nghiệp vụ và lý do:

1. **Tách kết quả yêu cầu khỏi quan hệ lớp:** DK-801 giữ được lịch sử chấp thuận ngay cả khi An rút sau này; câu hỏi lịch sử không bị trả lời bằng trạng thái hiện tại.
2. **Gắn căn cứ quyết định với phiên bản:** lưu chương trình của K25 và chính sách áp dụng tại lần xét để giải thích được vì sao An đủ điều kiện, không áp quy định mới nhất một cách hồi tố.
3. **Cấp suất gắn với ghi nhận tham gia:** hai bằng chứng phải thống nhất để không có lớp 31/30 hoặc sinh viên đã được báo nhận nhưng thiếu tên trong lớp; đồng thời kiểm soát tổng tín chỉ và lịch của chính sinh viên đó.
4. **Gửi lại trả kết quả cũ, danh sách chờ xét điều kiện mới:** mất phản hồi không đổi sự thật của DK-801, còn cấp suất cho người chờ là một quyết định mới dựa trên trạng thái học vụ hiện tại.

## 6. Kiểm tra gì ở mỗi mốc?

| Điều kiện | Khi dự kiến | Khi quyết định xác nhận | Bằng chứng cần lưu hoặc truy vết |
|---|---|---|---|
| Đúng kỳ, đợt, đối tượng được đăng ký | Cảnh báo theo dữ liệu đang biết | Bắt buộc kiểm tra | Kỳ, đợt và quyền đăng ký |
| Chương trình áp dụng | Gợi ý học phần phù hợp | Xác định đúng chương trình gán cho sinh viên | Mã chương trình, phiên bản, căn cứ gán khóa |
| Tiên quyết | Hiển thị đạt/chưa đạt/chưa đủ dữ liệu | Dùng kết quả chính thức hoặc quyết định công nhận hợp lệ | Học phần nguồn, điểm hoặc quyết định tương đương |
| Số tín chỉ | Hiển thị tổng dự kiến tách tổng đã xác nhận | Kiểm tra tổng sau giao dịch theo cách tính của chính sách | Khối lượng trước/sau, phiên bản quy tắc |
| Lịch | Cảnh báo xung đột phương án | So sánh với toàn bộ lịch đang hiệu lực và lựa chọn sẽ được nhận | Phiên bản lịch, buổi và tuần bị giao nhau |
| Sức chứa | Hiển thị số chỗ tại thời điểm xem | Kiểm tra và cấp chỗ không vượt sức chứa | Sức chứa hợp lệ và quyết định cấp suất |
| Học lại, trùng đăng ký | Gợi ý phù hợp | Chặn hoặc cho phép theo loại đăng ký | Kết quả học trước, loại đăng ký, bản ghi đang hiệu lực |
| Chặn học vụ/tài chính | Thông báo nếu có quyền xem | Áp dụng đúng loại chặn và phạm vi hiệu lực | Mã chặn, căn cứ, thời điểm hiệu lực |

Đăng ký học phần tiếp theo và học phần tiên quyết trong cùng một lượt không làm điều kiện tiên quyết tự được thỏa mãn. Trong DK-HV-MH-v3, tiên quyết phải đã đạt chính thức hoặc được công nhận tương đương. Nếu cơ sở cho học song hành, đó là loại điều kiện khác và phải được mô tả riêng.

“Có điểm ở màn hình” cũng chưa đủ. Phải biết điểm là tạm tính, chính thức, bị hủy hay đã được điều chỉnh. Tương tự, hồ sơ xin công nhận tín chỉ không đồng nghĩa quyết định công nhận đã có hiệu lực.

## 7. Tranh suất cuối và gửi lại do mất kết nối

### 7.1. Hai yêu cầu hợp lệ không bảo đảm hai xác nhận

Giả sử An và Bình đều nhìn thấy một suất cuối.

| Thứ tự nghiệp vụ | An | Bình | Số chỗ đã dùng |
|---|---|---|---|
| Ban đầu | Có dự kiến | Có dự kiến | 29/30 |
| Hai yêu cầu được tiếp nhận | DK-801 đang xử lý | DK-802 đang xử lý | 29/30 |
| Giao dịch DK-801 được chấp thuận trước | Được xác nhận | Chưa có kết quả cấp chỗ | 30/30 |
| DK-802 được xét cấp chỗ | Giữ đăng ký đã xác nhận | Không còn suất | 30/30 |
| Bình đồng ý danh sách chờ | Không đổi | Đang chờ, chưa được xác nhận | 30/30 |

Nếu DK-802 được chấp thuận trước, Bình nhận suất và An không nhận. Đây là kết quả hợp lệ khác của cùng quy tắc; dữ kiện không cho phép khẳng định An luôn thắng chỉ vì mã yêu cầu nhỏ hơn.

**Bất biến nghiệp vụ:** số đăng ký đang hiệu lực không vượt sức chứa được phép. Việc cả hai cùng nhìn thấy 29/30 không cho phép cả hai cùng chuyển sang xác nhận. Cách triển khai có thể khác nhau, nhưng phải kiểm chứng được bất biến đó.

Ngoài cạnh tranh giữa sinh viên, cần kiểm tra cạnh tranh **trên cùng sinh viên**. Hai yêu cầu đồng thời cho hai lớp khác nhau có thể riêng lẻ đều dưới 20 tín chỉ hoặc đều không trùng lịch với trạng thái ban đầu, nhưng kết quả ghép lại lại vi phạm. Ranh giới chấp thuận phải bảo vệ cả tổng khối lượng và lịch cuối cùng của sinh viên.

### 7.2. Không nhận được phản hồi không có nghĩa là thất bại

Giả sử DK-801 đã được xác nhận nhưng kết nối bị ngắt trước khi An thấy kết quả.

Cách xử lý đúng:

1. Màn hình báo “chưa lấy được kết quả”, không kết luận “đăng ký thất bại”.
2. Tra cứu mã DK-801 hoặc gửi lại cùng khóa chống trùng.
3. Hệ thống trả lại kết quả đã có, không chiếm thêm suất.
4. An thấy một đăng ký đang hiệu lực và tổng 19 tín chỉ, không phải hai đăng ký và 22 tín chỉ.

Một thao tác chủ động chọn lớp khác sau đó là yêu cầu nghiệp vụ mới, không được dùng lại khóa chống trùng của DK-801.

## 8. Các nhánh thường làm sai ý nghĩa trạng thái

### 8.1. Thiếu tiên quyết hoặc đang phúc khảo

Sinh viên Chi có CS101 chính thức 4,5 và đang chờ phúc khảo. Theo DK-HV-MH-v3, Chi chưa đủ điều kiện CS201. Yêu cầu bị từ chối phải ghi lý do và dữ liệu đã dùng, không chỉ ghi “không hợp lệ”.

Sau khi quyết định phúc khảo làm điểm chính thức thành 5,5 có hiệu lực:

- Kết quả từ chối cũ không biến thành một xác nhận trong quá khứ.
- Chi có thể gửi yêu cầu mới hoặc được xét lại theo quy trình được quy định.
- Lần xét mới phải kiểm tra cả chỗ, lịch và các điều kiện hiện tại.

Việc giải quyết phúc khảo có thể thay điều kiện đầu vào của lần xét sau, không tạo một lần thi mới và không tự cấp suất.

### 8.2. Công nhận tín chỉ

CN-17 giúp Bình đáp ứng tiên quyết vì quyết định đã duyệt, còn hiệu lực và ánh xạ đúng CS101 trong CNTT-K25-v1. Nếu CN-17 chỉ là đơn đề nghị, hoặc chỉ công nhận một học phần khác không thỏa điều kiện CS101, không được dùng để cho qua.

Công nhận tương đương CS101 không đồng nghĩa Bình đã được ghi nhận học CS101-01 tại HV-MH. Nguồn kết quả và quan hệ với lớp là hai loại dữ liệu khác nhau.

### 8.3. Học lại và học cải thiện

Sinh viên chưa đạt CS201 được xin học lại trong tình huống này, nhưng vẫn phải qua kiểm tra kỳ, lớp, lịch, hạn mức và chỗ trống. “Được học lại” chỉ thỏa một nhóm điều kiện.

Sinh viên đã đạt CS201 mà muốn tăng điểm không thuộc diện học lại được cho phép trong DK-HV-MH-v3. Nếu một cơ sở khác cho học cải thiện, phải xác định chính sách riêng, cách tính khối lượng và cách chọn kết quả. Không tự áp dụng quy tắc “được đăng ký bao nhiêu lần cũng được”.

### 8.4. Danh sách chờ được nâng lên

Sau khi An rút khỏi lớp bằng giao dịch hợp lệ, một suất có thể được giải phóng. Bình không đương nhiên được nhận nếu trong lúc chờ đã đăng ký thêm một lớp 3 tín chỉ khác, làm khối lượng hiện tại thành 20.

Theo DK-HV-MH-v3, nhận thêm CS201 sẽ thành 23 nên không được xác nhận trực tiếp. Hệ thống phải xử lý theo quy tắc danh sách chờ, báo rõ vướng mắc và việc có tiếp tục giữ vị trí chờ hay không. Không âm thầm rút lớp khác của Bình để tạo chỗ về hạn mức.

Nếu chính sách có đề nghị giữ suất trong một thời hạn để sinh viên quyết định, đó là một trạng thái riêng có hạn dùng. Thời hạn, cách tính suất và cách giải phóng phải được cơ sở đào tạo quy định.

### 8.5. Lịch đổi sau xác nhận

Đăng ký đã xác nhận theo lịch phiên bản L1 không tự trở thành đăng ký sai từ đầu khi nhà trường đổi sang L2. Phải lưu căn cứ xác nhận trước đó và mở luồng xử lý xung đột mới: thông báo, đổi lớp, xin ngoại lệ hoặc phương án khác được phê duyệt.

Không sửa lịch rồi lặng lẽ chuyển sinh viên về “dự kiến”. Việc đổi cam kết đã có cần lý do, người hoặc quy trình có thẩm quyền và dấu vết.

### 8.6. Học phí chưa đồng bộ

Trong tình huống HV-MH, chưa thanh toán không ngăn xác nhận. Nếu đăng ký đã được chấp thuận nhưng hệ thống học phí chưa ghi nhận xong, phải giữ sự thật “đăng ký đã xác nhận, khoản phải thu đang cập nhật”.

Ở cơ sở yêu cầu đặt cọc hoặc thanh toán trước khi có chỗ chính thức, cần thiết kế mốc chấp thuận có điều kiện, hạn thanh toán và giải phóng suất. Không dùng chính sách HV-MH để kết luận cho cơ sở đó, cũng không gọi giữ chỗ tạm là xác nhận vô điều kiện.

## 9. Gửi nhiều học phần: kết quả phải rõ tới từng mục

Một nút “Gửi 4 học phần” không tự nói lên rằng bốn mục phải thành công cùng nhau. Phải chọn và công bố một trong các cơ chế:

| Cơ chế | Cam kết | Ví dụ hiển thị |
|---|---|---|
| Xét riêng từng mục | Mỗi lớp có kết quả độc lập; trạng thái sau mỗi kết quả ảnh hưởng những mục tiếp theo | “2 xác nhận, 1 danh sách chờ, 1 từ chối” |
| Nhận hoặc không nhận cả nhóm | Chỉ ghi nhận nếu toàn bộ nhóm thỏa điều kiện đồng thời | “Không nhận nhóm do lớp thực hành đã đầy; chưa mục nào được xác nhận” |

Không được trả một nhãn “đăng ký thành công” cho toàn bộ lượt nếu trong đó còn mục chưa có kết quả. Với cơ chế xét riêng, cần nói rõ thứ tự xét hoặc cách xử lý khi nhiều phương án cạnh tranh cùng hạn mức.

Nhóm lý thuyết và thực hành bắt buộc đi kèm có thể cần nhận cùng nhau. Đây là ràng buộc của học phần/lớp và chính sách áp dụng, không phải lý do mặc định mọi giỏ đăng ký đều phải thành một giao dịch toàn bộ.

## 10. Dữ liệu tối thiểu và thông điệp cho người học

### 10.1. Các thông tin cần truy vết

Một lần xét đăng ký cần liên kết được:

- Sinh viên, cơ sở đào tạo, khóa và chương trình áp dụng.
- Học phần, lớp học phần, kỳ, đợt đăng ký và loại đăng ký.
- Mã yêu cầu, khóa chống trùng, nội dung đã gửi, thời điểm tiếp nhận và thời điểm quyết định.
- Phiên bản chính sách cùng căn cứ chương trình được dùng.
- Kết quả chấp thuận/từ chối/chuyển chờ và mã lý do.
- Căn cứ tiên quyết, quyết định công nhận hoặc ngoại lệ được phê duyệt nếu có.
- Phiên bản lịch và bản ghi tham gia lớp được tạo, nếu được xác nhận.
- Người hoặc quy trình ra quyết định; lịch sử giao dịch rút/hủy nếu phát sinh.

Không cần sao chép toàn bộ hồ sơ cá nhân vào mỗi lần đăng ký. Cần đủ tham chiếu và lịch sử phiên bản để giải thích quyết định, cùng cơ chế giới hạn quyền xem.

### 10.2. Thông báo nên trả lời điều sinh viên cần làm

| Tình huống | Thông điệp minh họa |
|---|---|
| Đã lưu dự kiến | “Đã lưu CS201-01 vào dự kiến. Chưa giữ chỗ.” |
| Đã tiếp nhận | “Đã nhận DK-801 cho CS201-01, HK1-2027. Đang kiểm tra; chưa xác nhận chỗ.” |
| Đã xác nhận | “Đã xác nhận CS201-01, HK1-2027. Khối lượng hiện tại: 19/20 tín chỉ. Mã yêu cầu: DK-801.” |
| Hết chỗ | “CS201-01 đã đủ 30 chỗ. Yêu cầu chưa được xác nhận. Bạn có thể chọn lớp khác hoặc tham gia danh sách chờ.” |
| Thiếu tiên quyết | “Chưa đạt điều kiện CS101 theo CNTT-K25-v1. Kết quả chính thức đang dùng: 4,5. Yêu cầu này chưa được xác nhận.” |
| Đang chờ | “Đã vào danh sách chờ CS201-01. Chưa có chỗ; điều kiện sẽ được kiểm tra lại khi xét cấp suất.” |
| Chưa biết kết quả | “Chưa tải được kết quả DK-801. Đang tra cứu lại; đừng tạo yêu cầu mới cho cùng thao tác.” |

Mã lý do phục vụ thống kê và hỗ trợ xử lý, còn diễn giải phục vụ sinh viên. Không nên lộ điểm hoặc trạng thái của người khác để chứng minh vì sao họ nhận được suất cuối.

## 11. Tình huống nghiệm thu trọng tâm

Những kiểm tra dưới đây kiểm chứng ý nghĩa cam kết, không chỉ kiểm tra nút bấm.

| Ca | Dữ kiện và hành động | Kết quả cần có |
|---|---|---|
| 1. Chỉ dự kiến | An lưu CS201-01 | Lớp vẫn 29/30, An vẫn 16 tín chỉ đã xác nhận |
| 2. Chờ xử lý | DK-801 đã tiếp nhận, chưa quyết định | Có mã tra cứu; không đưa An vào danh sách lớp chính thức |
| 3. Xác nhận đúng | An đạt điều kiện và còn suất | Có đúng một bản ghi tham gia; lớp 30/30; An 19 tín chỉ |
| 4. Tranh suất cuối | Hai yêu cầu hợp lệ cùng xét suất thứ 30 | Chỉ một xác nhận; yêu cầu còn lại nhận kết quả rõ theo chính sách |
| 5. Gửi lại | Phản hồi DK-801 bị mất, gửi lại cùng khóa | Trả cùng kết quả, không thêm suất hoặc thêm bản ghi |
| 6. Sai chương trình | Sinh viên K25; chương trình khóa sau có tiên quyết khác | Vẫn xét CNTT-K25-v1 trừ khi có quyết định chuyển chương trình hợp lệ |
| 7. Phúc khảo chưa xong | CS101 chính thức 4,5, đơn phúc khảo chưa có quyết định | Chưa thỏa tiên quyết; không dùng điểm mong đợi |
| 8. Công nhận tín chỉ | Bình có CN-17 hợp lệ | Có thể thỏa tiên quyết mà không cần bản ghi học CS101 tại HV-MH |
| 9. Công nhận đang chờ | Chỉ có đơn xin công nhận CS101 | Chưa đủ căn cứ thỏa tiên quyết |
| 10. Giao lịch thực học | Cùng giờ nhưng chỉ một số tuần giao nhau | Nếu có buổi bắt buộc thực sự giao nhau thì từ chối theo DK-HV-MH-v3 |
| 11. Đồng thời trên một sinh viên | Hai yêu cầu riêng đều làm tổng ban đầu không quá 20, nhưng nhận cả hai sẽ vượt | Không có kết quả cuối vượt 20 nếu chưa có ngoại lệ hợp lệ |
| 12. Nâng danh sách chờ | Bình đã lên 20 tín chỉ trước lúc có suất | Không tự xác nhận thành 23; xử lý rõ lý do và trạng thái chờ |
| 13. Học lại | Chưa đạt CS201, chọn lớp mới ở kỳ này | Kiểm tra điều kiện học lại và mọi điều kiện chung; không tạo lần thi tự động |
| 14. Rút sau xác nhận | An rút bằng giao dịch được chấp thuận | Lưu lịch sử xác nhận cũ; quan hệ lớp đổi trạng thái, suất được xử lý theo chính sách |
| 15. Kết quả từng mục | Một lượt có mục nhận và mục bị từ chối | Trả kết quả riêng, không báo thành công toàn bộ |

Với trùng lịch, trường hợp cùng thứ và cùng giờ nhưng **không trùng ngày hoặc tuần thực học** chưa đủ để kết luận xung đột. Cũng cần thống nhất cách xử lý hai buổi liền nhau tại đúng một mốc kết thúc/bắt đầu và các yêu cầu di chuyển giữa địa điểm, nếu chính sách cơ sở có quy định.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “đăng ký thành công” ngay khi lưu kế hoạch hoặc cấp mã yêu cầu | Lẫn ý định, tiếp nhận và chấp thuận; sinh viên tưởng đã có chỗ | Dự kiến → “chưa giữ chỗ”; có mã → “đang kiểm tra”; chỉ dùng “đã xác nhận” khi có quan hệ với lớp và quyết định cấp suất |
| Luôn dùng chương trình mới nhất, bỏ qua khóa và cơ sở | Có thể xét sai tiên quyết của K25 hoặc hồi tố chính sách mới lên kết quả cũ | Truy vết HV-MH + K25 + CNTT-K25-v1 và DK-HV-MH-v3; thay đổi giữa đợt phải có quyết định chuyển tiếp |
| Kiểm tra lịch chỉ bằng thứ và giờ, hoặc chỉ kiểm tra lúc lưu dự kiến | Có thể chặn nhầm hai lớp không giao tuần, hoặc nhận lớp thực sự trùng sau khi lịch đổi | So ngày, giờ, tuần thực học và phiên bản lịch tại lúc xét; lịch đổi sau xác nhận mở luồng xử lý xung đột riêng |
| Hai người cùng thấy một suất nên đều được nhận, hoặc chỉ bảo vệ suất mà bỏ qua hạn mức sinh viên | Số xem trước đã cũ; hai yêu cầu đồng thời có thể tạo lớp vượt sức chứa hoặc sinh viên vượt 20 tín chỉ | Chỉ chấp thuận kết quả cuối không vượt sức chứa và không vi phạm khối lượng/lịch của cùng sinh viên; yêu cầu còn lại có kết quả chờ hoặc từ chối rõ ràng |
| Mất phản hồi thì tạo mã mới ngay và cấp thêm suất | Không biết kết quả đã lưu; tạo trùng quan hệ lớp và sai học phí | Tra DK-801 hoặc gửi lại cùng khóa cho cùng thao tác; trả đúng kết quả cũ. Đổi lựa chọn là thao tác mới, không tái dùng khóa cũ |
| Cho qua tiên quyết vì đã nộp đơn phúc khảo/công nhận, hoặc cho người chờ lên lớp mà không xét lại | Nhầm hồ sơ đề nghị với quyết định có hiệu lực; khi có suất, sinh viên có thể đã vượt hạn mức | Dùng điểm chính thức và quyết định công nhận đúng ánh xạ, còn hiệu lực; xét lại cả tiên quyết, lịch, tín chỉ, loại học lại và suất khi nâng chờ |

## Bài thực hành

Giữ nguyên dữ kiện HV-MH và DK-HV-MH-v3, trừ bổ sung ghi rõ trong từng bài. Năm bài là các nhánh độc lập, không cộng dồn kết quả. Với bài 1–3, đầu ra cần nêu trạng thái, số suất/tín chỉ nếu xác định được, căn cứ chính sách và dữ liệu phải kiểm tra tiếp.

1. **Nhánh A:** An chỉ lưu dự kiến CS201-01. Bình gửi DK-802 và được nhận suất cuối. Sau đó An bấm gửi. Trạng thái dự kiến trước đó có bảo đảm An được nhận không?
2. **Nhánh B:** An gửi DK-801, giao dịch đã xác nhận nhưng màn hình hết thời gian chờ. An bấm lại nút gửi với cùng khóa chống trùng. Số suất và tín chỉ của An phải là bao nhiêu?
3. **Nhánh C:** Chi có CS101 chính thức 4,5 và đơn phúc khảo đang xử lý. Yêu cầu đăng ký CS201 bị từ chối. Sau đó điểm chính thức đổi thành 5,5 theo quyết định có hiệu lực. Có thể chỉ sửa nhãn yêu cầu cũ thành “được xác nhận” không?
4. **Nâng chờ sau thay đổi khối lượng:** Bình đang chờ CS201-01, sau đó đã được xác nhận thêm một lớp 3 tín chỉ khác nên tổng hiện tại là 20. An rút hợp lệ, lớp giảm từ 30 xuống 29, Bình đến lượt xét. Hãy lập kết quả xét nâng chờ gồm khối lượng nếu nhận, quyết định có cấp suất hay không, thông điệp cho Bình và ba nhóm căn cứ cần lưu. Dữ kiện không quy định có giữ vị trí chờ sau khi vướng hạn mức hay không.
5. **Thiết kế kết quả cho một lượt nhiều mục:** An có 16 tín chỉ ban đầu; gửi hai mục CS201-01 và CS202-01, mỗi mục 3 tín chỉ, đều đủ tiên quyết, không trùng lịch và còn suất. Mỗi lớp ban đầu 29/30; chương trình của An là CNTT-K25-v1, chính sách là DK-HV-MH-v3. Đợt này xét riêng từng mục và công bố thứ tự CS201 trước, CS202 sau; không có ngoại lệ vượt 20 tín chỉ. Lập bảng đầu ra từng mục gồm kết quả, lý do, tổng tín chỉ sau xét và sức chứa cuối của mỗi lớp; kèm hai điều kiện nghiệm thu để một lượt gửi không bị báo thành công toàn bộ sai nghĩa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

Các đáp án dưới giữ riêng từng nhánh:

1. **Nhánh A:** Không. Dự kiến không giữ suất. Khi An gửi, lớp đã đầy 30/30 nên chưa thể xác nhận; An vẫn có 16 tín chỉ đã xác nhận. Nếu An đồng ý và đủ điều kiện tham gia danh sách chờ, hệ thống ghi nhận chờ theo DK-HV-MH-v3, không đưa vào danh sách lớp. Khi xét cấp suất sau đó phải kiểm tra lại điều kiện học vụ, lịch, hạn mức và chỗ hiện tại.
2. **Nhánh B:** Một đăng ký CS201-01, lớp sử dụng 30/30 chỗ, An có 19 tín chỉ đã xác nhận. Thao tác gửi lại phải trả kết quả DK-801 thay vì tiêu thụ thêm suất.
3. **Nhánh C:** Không thể chỉ đổi nhãn. Yêu cầu cũ vẫn giữ kết quả từ chối; quyết định phúc khảo làm thay đổi căn cứ tiên quyết cho lần xét tiếp theo. Cần yêu cầu mới hoặc quy trình xét lại có lưu vết, kiểm tra lại chỗ, lịch, hạn mức và các điều kiện đang hiệu lực trước khi xác nhận. Điểm 5,5 đã đạt ngưỡng 5,0 của DK-HV-MH-v3 nhưng đề chưa cho khối lượng và tình trạng chỗ của lần xét mới, nên không suy ra số tín chỉ hay kết quả xác nhận của Chi.
4. **Nâng chờ:** Nếu nhận sẽ thành 20 + 3 = 23, vượt 20 nên chưa cấp suất, không tạo quan hệ chính thức và lớp vẫn 29/30 nếu không có giao dịch khác. Báo “Chưa thể xác nhận CS201-01 vì tổng sẽ là 23/20 tín chỉ”; không tự rút lớp khác. Lưu căn cứ chương trình/chính sách, khối lượng hiện tại và phép tính sau nhận, cùng lịch sử chờ/căn cứ suất/điều kiện đã xét. Việc giữ hoặc mất vị trí chờ phải theo quy tắc được công bố, chưa đủ dữ kiện để kết luận. CN-17 đã hợp lệ chỉ giải quyết tiên quyết, không miễn hạn mức.
5. **Lượt nhiều mục:** Kết quả hoàn chỉnh:

   | Mục được xét | Kết quả và lý do | Tổng tín chỉ của An sau xét | Sức chứa lớp sau lượt |
   |---|---|---|---|
   | CS201-01 | Xác nhận: đủ điều kiện và 16 + 3 = 19 ≤ 20 | 19 | 30/30 |
   | CS202-01 | Từ chối: nếu nhận sẽ là 19 + 3 = 22 > 20 | 19 | 29/30 |

   Điều kiện nghiệm thu thứ nhất: có kết quả riêng cho đủ hai mục và tóm tắt “1 xác nhận, 1 từ chối”, không hiển thị thành công toàn lượt. Điều kiện thứ hai: dù hai mục đến gần đồng thời, trạng thái cuối vẫn là một quan hệ lớp mới, 19 tín chỉ, CS201-01 ở 30/30 và CS202-01 ở 29/30 theo thứ tự đã công bố; phải truy vết được chương trình/chính sách. Kết quả này khác cơ chế nhận hoặc không nhận cả nhóm, vì đề đã chọn xét riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã xác nhận đăng ký” chưa chứng minh sinh viên đã thanh toán, đủ điều kiện thi hay hoàn thành học phần?
2. Học phần CS201, lớp CS201-01 và lần đăng ký DK-801 khác nhau ở phạm vi nào? Khi nào phát sinh lần thi?
3. Nếu sinh viên rút khỏi lớp sau khi được nhận, có nên sửa yêu cầu chấp thuận cũ thành “chưa từng xác nhận” không?
4. Hai lớp cùng thứ, cùng giờ nhưng tuần thực học không giao nhau có mặc nhiên trùng lịch không? Cần đối chiếu dữ kiện nào?
5. Quyết định công nhận CS101 khác bản ghi từng học lớp CS101 tại HV-MH như thế nào khi xét tiên quyết?
6. Nếu chính sách đổi giữa đợt đăng ký, có thể dùng bản mới nhất cho tất cả yêu cầu đang chờ và kết quả đã xác nhận không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận chỉ chứng minh đã chấp thuận quan hệ tham gia lớp theo chính sách. Học phí, điều kiện thi và kết quả học có điều kiện và vòng đời riêng; trong HV-MH, thanh toán trước không phải điều kiện cấp chỗ.
2. CS201 là đơn vị trong danh mục/chương trình, CS201-01 là lớp tổ chức CS201 tại kỳ cụ thể, DK-801 là một yêu cầu có nội dung và kết quả. Lần thi chỉ phát sinh theo nghiệp vụ dự thi/đánh giá; không tự tạo ngay khi xác nhận đăng ký học hoặc học lại.
3. Không. Yêu cầu đã chấp thuận là sự kiện lịch sử đúng; giao dịch rút làm thay đổi trạng thái quan hệ với lớp. Xóa hoặc viết lại kết quả cũ sẽ mất căn cứ trả lời sinh viên đã từng được cấp chỗ hay chưa.
4. Không mặc nhiên trùng. Cần đối chiếu ngày/tuần thực học, giờ bắt đầu–kết thúc, buổi bắt buộc, phiên bản lịch và quy định di chuyển nếu có; cùng ô thời khóa biểu chưa đủ chứng minh giao buổi thực tế.
5. Quyết định hợp lệ có thể cung cấp kết quả tương đương CS101 cho đúng chương trình mà không tạo lịch sử tham gia một lớp CS101 tại HV-MH. Phải kiểm tra ánh xạ, phê duyệt và hiệu lực; đơn xin công nhận chưa thay quyết định.
6. Không tự suy ra. Cần quyết định chuyển tiếp xác định phiên bản áp dụng cho yêu cầu đang chờ; kết quả đã xác nhận giữ căn cứ cũ, không bị hồi tố âm thầm. Chương trình gán cho khóa vẫn là căn cứ riêng, không tự đổi theo bản chính sách đăng ký.

</details>

## Checklist nghiệm thu

- [ ] Thông điệp dự kiến, đã tiếp nhận và đã xác nhận nêu đúng mức cam kết, không có “thành công” khi chưa được cấp chỗ.
- [ ] Mỗi kết quả xác nhận truy vết được sinh viên, học phần, lớp, kỳ, mã yêu cầu và đúng một quan hệ tham gia đang hiệu lực.
- [ ] Căn cứ học vụ chỉ rõ cơ sở, khóa, chương trình được gán, phiên bản chính sách và quyết định chuyển tiếp nếu có.
- [ ] Kết quả tiên quyết dùng điểm chính thức hoặc quyết định công nhận có hiệu lực; đơn phúc khảo/công nhận đang xử lý không được tính là đạt.
- [ ] Kiểm tra lịch xét ngày, giờ, tuần thực học và phiên bản lịch tại lúc chấp thuận; thay lịch sau xác nhận có luồng xử lý riêng.
- [ ] Ca tranh suất cuối chỉ có một xác nhận; số người đang hiệu lực không vượt sức chứa được phép.
- [ ] Các yêu cầu đồng thời của cùng sinh viên không tạo tổng tín chỉ vượt 20 hoặc lịch xung đột trong DK-HV-MH-v3.
- [ ] Gửi lại cùng thao tác sau mất phản hồi trả kết quả cũ, không tạo quan hệ lớp, khoản phải thu hay tiêu thụ suất lần hai.
- [ ] Khi nâng danh sách chờ đã có sự đồng ý, kiểm tra lại điều kiện hiện tại và thông báo rõ cách xử lý vướng mắc; không tự rút lớp khác.
- [ ] Học lại không tự tạo lần thi hoặc sửa kết quả cũ; rút sau xác nhận không xóa lịch sử yêu cầu đã chấp thuận.
- [ ] Một lượt nhiều mục trả đủ kết quả theo từng mục và đúng cơ chế xét đã công bố, không che giấu mục chờ/từ chối bằng một nhãn chung.
- [ ] Hồ sơ quyết định đủ giải thích và giới hạn quyền xem, không tiết lộ điểm hay trạng thái của sinh viên khác trong thông báo suất lớp.

## 13. Điểm cần nhớ

- **Dự kiến** là ý định được lưu; **đã gửi** là yêu cầu được tiếp nhận; **được xác nhận** là cam kết tham gia lớp đã được ghi nhận.
- Lớp học phần, kỳ học, lần đăng ký và lần thi phải có ranh giới và mã định danh riêng.
- Mọi quyết định học vụ cần gắn cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách cụ thể.
- Chỉ cấp chỗ sau khi kiểm tra điều kiện tại ranh giới chấp thuận; phải bảo vệ suất cuối, tổng tín chỉ và lịch trong các giao dịch đồng thời.
- Danh sách chờ, phúc khảo, công nhận tín chỉ, học lại và học phí là các yếu tố liên quan, không phải lý do làm mờ nghĩa của “đã được xác nhận”.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung tổ chức đào tạo, đăng ký học tập và công nhận/chuyển đổi tín chỉ; khi áp dụng phải đối chiếu văn bản cập nhật và quy chế của cơ sở, không lấy hạn mức giả định trong bài làm quy định chung. [Bản trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **European Commission — ECTS Users’ Guide 2015.** Tra cứu cách phân biệt tín chỉ tích lũy, kết quả học tập và công nhận/chuyển đổi kết quả giữa chương trình; đây là tài liệu đối chiếu khái niệm, không thay quy chế đăng ký của HV-MH. [Tài liệu chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **Oracle PeopleSoft Campus Solutions — Understanding Class Enrollment Processing.** Tra cứu cách một hệ thống quản lý đào tạo phân biệt xử lý yêu cầu, kiểm tra điều kiện, đăng ký lớp và danh sách chờ; chỉ dùng để so sánh ngữ nghĩa nghiệp vụ, không yêu cầu triển khai theo sản phẩm. [Tài liệu chính thức của Oracle](https://docs.oracle.com/cd/G23040_01/cs92pbr34/eng/cs/lssr/UnderstandingClassEnrollmentProcessing-ab456f.html).
