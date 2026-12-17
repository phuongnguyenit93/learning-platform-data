# Tiếp nhận kiện vào khu khai thác và xác định tuyến đi tiếp

> **Trọng tâm bài học:** Tách việc xác nhận kiện thực có tại hub, chấp nhận trách nhiệm bàn giao và cho phép kiện đi tiếp thành các quyết định có bằng chứng riêng. **Nguyên tắc cốt lõi:** Chỉ phát hành hướng chia khi danh tính, điều kiện khai thác và tuyến hiện hành đều hợp lệ; tổng lượt quét hay tuyến in trên nhãn không thay thế đối chiếu theo từng mã kiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái của đơn hàng, kiện hàng, vận đơn, đơn vị bàn giao và lần giao khi một vận đơn đến hub chưa đủ kiện.
2. Tính tập kiện khớp, chưa nhận và ngoài bảng kê từ nhật ký quét, không cộng trùng sự kiện gửi lại hoặc quét lặp.
3. Thiết kế bảng quyết định chọn nút kế tiếp, nhóm tuyến và khu chờ theo lệnh giữ, dữ liệu đích và giờ cắt chuyến.
4. Kiểm chứng việc chuyển trạng thái khi có quét ngoại tuyến, sự kiện đến sai thứ tự hoặc yêu cầu đổi tuyến sau khóa tải.
5. Viết tiêu chí nghiệm thu liên kết kết quả hệ thống với chỉ dẫn vật lý và bằng chứng nhận trách nhiệm, không suy ra giao thành công hay đã thu COD từ quét hub.

Một chuyến xe đã dỡ hàng tại hub không có nghĩa mọi kiện trên bảng kê đã được tiếp nhận, và một kiện đã được tiếp nhận cũng chưa chắc đủ điều kiện đi vào cửa chia chọn. Hai quyết định nghiệp vụ cần tách rõ là: **hub đang thực sự giữ kiện nào** và **kiện đó được phép đi tiếp theo hướng nào**.

Bài học này tập trung vào luồng hàng thông thường, hợp pháp qua hub: đối chiếu bàn giao, ghi nhận kiện vào khu khai thác, xử lý chênh lệch và xác định tuyến đi tiếp. Mục tiêu phân tích là xây dựng được quy tắc vận hành có thể kiểm chứng bằng nhật ký quét mã, bảng kê và bằng chứng bàn giao, thay vì chỉ thiết kế một nút “Nhập hub”. Các quy tắc và mã tuyến trong ví dụ là giả định học tập, cần được thay bằng chính sách của doanh nghiệp khi áp dụng.

## 1. Ranh giới nghiệp vụ và đối tượng cần theo dõi

### Từ điểm dỡ hàng đến điểm đủ điều kiện chia chọn

Luồng trong phạm vi bài bắt đầu khi hub nhận một đơn vị bàn giao từ phương tiện hoặc bộ phận trước. Luồng kết thúc khi từng kiện có một trong hai kết quả:

- Đã tiếp nhận, đã xác định hướng đi và được phép đưa vào khu chia chọn tương ứng.
- Đã ghi nhận hiện diện hoặc chênh lệch nhưng phải chuyển khu ngoại lệ, chờ làm rõ trước khi đi tiếp.

Việc đóng tải, chất lên xe và bàn giao đi là các bước sau. Kết quả “đã xác định tuyến” không chứng minh kiện đã lên xe; “đã vào ô chia” cũng không chứng minh đã rời hub.

| Đối tượng | Ý nghĩa trong luồng hub | Không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng và các cam kết với khách hàng | Một đơn chỉ có một kiện hoặc tất cả kiện luôn đến cùng lúc |
| Kiện hàng | Đơn vị vật lý hub tiếp nhận, nhận diện và điều hướng trong ví dụ này | Nhận một kiện đồng nghĩa đã nhận đủ đơn |
| Vận đơn | Hồ sơ vận chuyển chứa các chỉ dẫn nghiệp vụ và liên kết đến kiện | Mã vận đơn luôn là mã duy nhất của từng kiện |
| Đơn vị bàn giao | Một lần giao nhận có phạm vi, bên giao, bên nhận và bảng kê riêng | Một xe chỉ mang một bảng kê hoặc đóng bảng kê là hết chênh lệch |
| Bao/lồng/pallet | Vật chứa hoặc đơn vị gom, có thể chứa nhiều kiện | Quét vật chứa luôn đủ bằng chứng rằng mọi kiện con đều có mặt |
| Tuyến đi tiếp | Hướng vận chuyển từ hub hiện tại đến nút kế tiếp theo phương án hợp lệ | Luôn là địa chỉ giao cuối hoặc một xe cụ thể |
| Lần giao | Một lần nhân viên thực hiện giao cho người nhận ở chặng cuối | Quét tại hub được tính là một lần giao |

Một vận đơn nhiều kiện cần liên kết đến từng mã kiện, ví dụ `VD-820` có `K-820-1` và `K-820-2`. Khi chỉ `K-820-1` đến, hệ thống ghi nhận đúng kiện đó. Trạng thái tổng hợp của vận đơn thể hiện “đã tiếp nhận 1/2 kiện tại hub”, không ghi “đã nhận đủ”. Nếu thực tế một mã nhãn không nhận diện duy nhất từng kiện, BA phải làm rõ cơ chế nhận diện bổ sung trước khi cho phép đếm và định tuyến tự động.

### Bốn câu hỏi khác nhau cho cùng một kiện

Nên tách dữ liệu để trả lời độc lập:

1. **Hiện diện:** kiện được ghi nhận ở vị trí nào, bằng sự kiện nào?
2. **Trách nhiệm:** bộ phận nào đã nhận bàn giao, có chấp nhận ngoại lệ gì?
3. **Điều kiện khai thác:** nhãn đọc được, hồ sơ đủ, có bị giữ lại hay không?
4. **Hướng đi:** nút kế tiếp, nhóm tuyến và khu chia nào đang được phê duyệt?

Kiện có thể đã thuộc trách nhiệm hub nhưng chưa xác định được tuyến. Ngược lại, hệ thống có thể tính sẵn tuyến cho một kiện dự kiến đến nhưng hub chưa thực nhận. Không gộp hai tình huống này thành “đang xử lý” mà không giữ các trạng thái thành phần.

## 2. Tiếp nhận dự kiến không thay thế tiếp nhận thực tế

### Dữ liệu đầu vào và chủ thể chịu trách nhiệm

| Dữ liệu/chủ thể | Vai trò | Điểm BA cần xác nhận |
|---|---|---|
| Bảng kê đến | Tập kiện hoặc vật chứa mà bên giao khai báo | Bản nào là bản chốt? Có cho bổ sung sau khi xe rời điểm đi không? |
| Bàn giao và niêm phong | Bằng chứng phạm vi, thời điểm, tình trạng lúc giao nhận | Ai xác nhận niêm phong, ai chấp nhận kiện hư hỏng, ai duyệt chênh lệch? |
| Nhân viên tiếp nhận | Kiểm tra thực tế, quét mã, phân luồng ban đầu | Có được nhận ngoài bảng kê hay chỉ được ghi nhận chờ xác minh? |
| Điều phối hub | Xử lý chênh lệch, phân khu, phân công xử lý | Ngưỡng nào cần phê duyệt thay vì nhân viên tự sửa? |
| Điều phối mạng lưới/tuyến | Quản lý hướng đi và thay đổi phương án | Ai được đổi nút kế tiếp hoặc cho đi tuyến thay thế? |
| Hệ thống khai thác | Đối chiếu, lưu sự kiện, kiểm tra điều kiện, đề xuất tuyến | Mất kết nối thì quyền quyết định tại thiết bị đến đâu? |

Bảng kê có thể liệt kê kiện trực tiếp hoặc liệt kê vật chứa. Phải xác định rõ **mức kiểm đếm đang được xác nhận**. Nếu doanh nghiệp cho nhận một bao còn nguyên niêm phong theo cấp bao, sự kiện đó chỉ chứng minh việc nhận bao theo chính sách ấy. Nó không được hiển thị như từng kiện đã qua kiểm tra độc lập. Lúc mở bao cần đối chiếu danh sách kiện con và xử lý chênh lệch mới phát hiện, không sửa ngược lịch sử thành “đã thấy đủ kiện từ trước”.

### Trình tự nghiệp vụ mẫu

1. **Mở phiên tiếp nhận:** chọn đúng hub, cửa dỡ, ca và đơn vị bàn giao. Liên kết xe/chuyến nếu có nhưng không dùng số xe làm khóa duy nhất của phiên.
2. **Kiểm tra bàn giao:** đối chiếu vật chứa, niêm phong và tình trạng nhìn thấy. Ghi nhận bằng chứng khi có bất thường.
3. **Ghi nhận từng kiện hoặc vật chứa theo mức được phép:** lưu mã thô đã đọc, mã đã chuẩn hóa, thiết bị, người thao tác và thời điểm.
4. **Đối chiếu bảng kê:** phân biệt đúng dự kiến, ngoài bảng kê, đã tiếp nhận trước đó, mã không rõ hoặc mã không xác định được duy nhất một kiện.
5. **Chấp nhận hoặc ghi nhận chờ xử lý:** quyết định trách nhiệm và điều kiện khai thác theo quyền hạn. Không để thao tác từ chối nghiệp vụ làm mất dấu một kiện đang nằm tại hub.
6. **Đánh giá hướng đi:** dùng hồ sơ hợp lệ, trạng thái hiện tại và phương án tuyến có hiệu lực.
7. **Phát chỉ dẫn vật lý:** khu/ô chia tương ứng hoặc khu ngoại lệ. Chỉ dẫn phải khớp với quyết định đã lưu.
8. **Kết sổ đơn vị bàn giao:** chốt phạm vi đã kiểm đếm, các chênh lệch, người phụ trách và bằng chứng. Kiện thực nhận không phải chờ toàn bộ bảng kê hoàn hảo mới được lưu.

Trong triển khai, một lần quét có thể kích hoạt nhiều kiểm tra cùng lúc. Tuy vậy, hồ sơ nghiệp vụ vẫn cần phân biệt “đọc mã thành công”, “tiếp nhận thành công” và “được phép chuyển vào tuyến”. Tiếng bíp của máy quét không đủ để nhân viên biết cả ba việc đều đã hoàn tất.

### Sơ đồ quyết định từ cửa nhận đến khu chia

```mermaid
flowchart TD
    A["Mở phiên và kiểm tra bàn giao"] --> B["Quét kiện, lưu bằng chứng hiện diện"]
    B --> C{"Nhận diện duy nhất và đúng hub?"}
    C -->|Không| X["Ngoại lệ nhận diện, không cho đi"]
    C -->|Có| D["Đối chiếu bảng kê theo mã kiện"]
    D --> E{"Đủ điều kiện chấp nhận bàn giao?"}
    E -->|Không| Y["Chờ xác minh hoặc duyệt bổ sung"]
    E -->|Có| F["Xác nhận trách nhiệm tiếp nhận"]
    F --> G{"Có lệnh giữ hoặc điều kiện chặn?"}
    G -->|Có| Z["Chuyển khu giữ, giao người xử lý"]
    G -->|Không| H{"Có một hướng tuyến hợp lệ?"}
    H -->|Không| T["Chờ xác minh đích hoặc điều phối tuyến"]
    H -->|Có| I{"Chuyến dự kiến còn nhận?"}
    I -->|Có| J["Lưu quyết định và chỉ dẫn khu chia"]
    I -->|Không| K{"Có phương án kế tiếp được duyệt?"}
    K -->|Có| L["Lưu hướng và chỉ dẫn khu chờ chuyến sau"]
    K -->|Không| T
    X --> M["Kết sổ đúng phạm vi, giữ các việc còn mở"]
    Y --> M
    Z --> M
    T --> M
    J --> M
    L --> M
```

Đây là các cổng quyết định nghiệp vụ, không phải cam kết mỗi ô tương ứng một màn hình. Nhánh ngoại lệ vẫn phải lưu kiện đang có thật, vị trí và người xử lý; kết sổ không biến một việc còn mở thành đã giải quyết.

### Đối chiếu chênh lệch theo tập mã

Gọi `E` là tập mã kiện dự kiến trên bảng kê đã chốt, `R` là tập mã kiện đã được nhận diện duy nhất và xác nhận có mặt qua kiểm đếm trong phiên. Việc thuộc `R` chưa tự chứng minh kiện đã được chấp nhận trách nhiệm bàn giao:

- Đúng dự kiến đã nhận: `E ∩ R`.
- Dự kiến chưa nhận: `E − R`.
- Thực nhận ngoài dự kiến: `R − E`.

Số lần quét không phải số kiện. Những lượt quét lại cùng mã không làm tăng kích thước `R`. Kiện không đọc được mã hoặc hai kiện vật lý dán cùng mã phải nằm trong danh sách ngoại lệ riêng; không ép chúng vào một tập mã duy nhất rồi tuyên bố đã cân bằng.

“Thiếu so với bảng kê” tại thời điểm kiểm đếm chưa tự động là kết luận mất hàng. Có thể còn đang dỡ, nằm ở vật chứa khác hoặc bảng kê sai. Khi kết sổ, cần ghi rõ đang thiếu, đã xác minh hay đang điều tra, cùng trách nhiệm xử lý. Không tự tạo sự kiện nhận cho kiện chưa thấy chỉ để đủ số lượng.

## 3. Dữ liệu tối thiểu để ra quyết định tuyến

Quyết định tuyến cần trả lời “đi đâu tiếp” ở mức đủ cho vận hành hiện tại. Mô hình phù hợp có thể tách **nhóm tuyến**, **nút kế tiếp**, **khu/ô chia** và **chuyến dự kiến**. Ví dụ cùng nhóm đi tỉnh có nhiều chuyến; đổi chuyến do lỡ giờ cắt không nhất thiết làm đổi nhóm tuyến.

| Nhóm dữ liệu | Ví dụ | Tác động khi thiếu hoặc mâu thuẫn |
|---|---|---|
| Danh tính | Mã kiện chuẩn, liên kết vận đơn, tổng số kiện | Chưa đủ cơ sở liên kết thì giữ ngoại lệ nhận diện |
| Điểm đang xử lý | Hub, cửa nhận, vị trí thực tế gần nhất | Không chọn tuyến từ một hub khác chỉ vì thiết bị cấu hình sai |
| Chỉ dẫn đích | Điểm đích nghiệp vụ, vùng phục vụ, phiên bản địa chỉ | Địa chỉ chưa xác nhận có thể chưa ánh xạ được tuyến |
| Chiều luồng | Đi giao, chuyển hoàn, luân chuyển được phê duyệt | Không dùng tuyến giao mới cho kiện đã chuyển luồng hoàn hợp lệ |
| Dịch vụ và điều kiện hàng | Cấp dịch vụ, kích thước/khối lượng đã xác nhận, yêu cầu xử lý | Có thể loại một số phương án, không tự đổi gói dịch vụ |
| Điều kiện cho đi | Lệnh giữ, ngoại lệ chưa giải quyết, tình trạng nhãn/bao gói | Tuyến tính được nhưng kiện vẫn chưa được phép đi |
| Cấu hình mạng lưới | Nút nối, vùng phục vụ, giờ hiệu lực, ngày vận hành | Không dùng cấu hình hết hiệu lực hoặc không áp dụng cho ca hiện tại |
| Năng lực/chuyến | Chuyến còn nhận, giờ cắt, phương án thay thế | Có thể chờ chuyến sau hoặc cần điều phối, không bịa một tuyến mới |

Đích giao hàng, thông tin COD và các dữ liệu khách hàng chỉ nên xuất hiện trên màn hình đúng mức cần cho công việc. Với quyết định tại hub, thường cần cảnh báo hoặc điều kiện dịch vụ chứ không cần mở toàn bộ thông tin người nhận cho mọi người vận hành.

### Không định tuyến chỉ từ một chuỗi trên nhãn

Nhãn có thể chứa tuyến cũ sau khi đổi địa chỉ hoặc đổi phương án. Hệ thống cũng có thể nhận dữ liệu chậm. Vì vậy BA cần thỏa thuận **nguồn có thẩm quyền**, cách nhận biết phiên bản và hành vi khi hai nguồn không khớp:

- Nếu nhãn và hồ sơ hợp lệ đang hiệu lực trùng nhau: có thể tự động phân tuyến.
- Nếu nhãn cũ nhưng hồ sơ có thay đổi đã được duyệt: dùng quyết định mới theo chính sách, đưa kiện đến điểm xác nhận/đổi nhãn nếu cần trước khi chia vật lý.
- Nếu không biết thay đổi nào có hiệu lực hoặc nhãn liên kết sai kiện: giữ ngoại lệ, không chọn tùy tiện một nguồn.
- Nếu nhân viên được phép nhập bổ sung: lưu giá trị trước/sau, căn cứ, người sửa và thẩm quyền. Không sửa đích để hợp thức hóa ô chia mà kiện đã bị đưa nhầm vào.

Một kết quả định tuyến nên lưu được ít nhất: mã kiện, hub đang ra quyết định, chiều luồng, nút kế tiếp, nhóm tuyến, vị trí chia, phiên bản quy tắc, thời điểm quyết định, căn cứ và người/hệ thống quyết định. Nếu có chỉ định thủ công, ghi cả người phê duyệt và thời hạn áp dụng.

## 4. Bộ quy tắc xác định hướng đi

### Thứ tự kiểm tra mẫu

Thứ tự sau là một thiết kế minh họa. Doanh nghiệp phải thống nhất thứ tự ưu tiên trước khi tự động hóa:

1. **Nhận diện và vị trí có hợp lệ không?** Xác định đúng kiện, đúng hub và luồng tiếp nhận; nếu chưa rõ, chuyển ngoại lệ.
2. **Có điều kiện bắt buộc giữ lại không?** Lệnh giữ hợp lệ hoặc bất thường cần xử lý chặn quyền đi tiếp, dù hệ thống tìm thấy một tuyến.
3. **Chiều luồng hiện tại là gì?** Chỉ dẫn chuyển hoàn/điều chỉnh đã duyệt quyết định bộ tuyến nào được xét. Việc hàng quay lại hub không tự chứng minh đó là hàng hoàn.
4. **Đích và dịch vụ có đủ dữ liệu không?** Thiếu dữ liệu bắt buộc thì chưa tự chia; đưa vào hàng đợi xác minh.
5. **Phương án hợp lệ nào nối từ hub hiện tại đến nút kế tiếp?** Lọc theo vùng phục vụ, ngày vận hành và các điều kiện hàng/dịch vụ.
6. **Còn đủ điều kiện cho chuyến dự kiến không?** Nếu hết giờ cắt hoặc hết năng lực đã xác nhận, áp dụng phương án thay thế được duyệt; nếu không có thì chờ điều phối.
7. **Có một kết quả rõ ràng không?** Nhiều kết quả cùng ưu tiên hoặc không có kết quả đều là ngoại lệ cấu hình, không chọn ngẫu nhiên.
8. **Phát hành chỉ dẫn và ghi bằng chứng:** lưu quyết định rồi mới cho phép đưa kiện vào khu tương ứng. Nếu gửi chỉ dẫn đến thiết bị thất bại, hiển thị trạng thái chưa xác nhận thay vì báo thành công trọn vẹn.

Quy tắc “đến hạn sớm nhất” hay “tuyến ngắn nhất” không được tự đưa vào nếu doanh nghiệp chưa phê duyệt. Tối ưu chi phí không được lấn át điều kiện giữ hàng, giới hạn xử lý hoặc cam kết dịch vụ.

### Bảng quyết định minh họa

| Nhận diện | Điều kiện cho đi | Hồ sơ/tuyến | Kết quả nghiệp vụ | Chỉ dẫn vật lý |
|---|---|---|---|---|
| Không duy nhất hoặc không rõ | Bất kỳ | Bất kỳ | Đã ghi nhận hiện diện, chờ xác minh danh tính | Khu ngoại lệ nhận diện |
| Hợp lệ | Có lệnh giữ còn hiệu lực | Có tuyến | Tiếp nhận nhưng chặn đi tiếp | Khu giữ theo quyền truy cập |
| Hợp lệ | Được phép | Đích chưa đủ hoặc không ánh xạ được | Chờ bổ sung hồ sơ | Khu chờ xác minh tuyến |
| Hợp lệ | Được phép | Một tuyến hợp lệ, chuyến còn nhận | Đã phân hướng; đủ điều kiện chia | Khu/ô được chỉ định |
| Hợp lệ | Được phép | Tuyến hợp lệ nhưng lỡ chuyến, có chuyến sau được duyệt | Giữ hướng tuyến, chờ chuyến sau | Khu chờ đúng nhóm, tách khỏi tải đã khóa |
| Hợp lệ | Được phép | Không có tuyến hoặc nhiều tuyến cùng ưu tiên | Chờ điều phối/cấu hình | Khu ngoại lệ tuyến |
| Hợp lệ | Chưa được duyệt nhận ngoài bảng kê | Tính được tuyến | Chờ xử lý chênh lệch; chưa đi tự động | Khu ngoài bảng kê |

“Đưa vào khu ngoại lệ” cũng là một chỉ dẫn cần rõ ràng: mã khu, lý do, người chịu trách nhiệm, thời hạn xử lý và điều kiện mở khóa. Không dùng một ô “khác” cho mọi trường hợp vì sẽ khó phát hiện kiện quá hạn.

### Đổi tuyến và khóa tải

Trước khi kiện được gắn vào một tải đã khóa, thay đổi tuyến có thể được thực hiện theo thẩm quyền và phải đồng bộ lại chỉ dẫn vật lý. Sau khi kiện đã vào tải/bao hoặc đã được xác nhận chất xe, việc đổi tuyến phải kéo theo quy trình lấy kiện ra, kiểm đếm và cập nhật liên kết tải. Không chỉ sửa trường `next_hub` rồi để kiện trên chuyến cũ.

Khi quy tắc mạng lưới đổi trong ca, cần xác định phạm vi áp dụng: chỉ kiện chưa ra quyết định, kiện chưa vào ô chia hay cả kiện chưa xuất hub. Mọi kiện bị tác động phải được nhận diện và xử lý; không tự chạy lại hàng loạt mà bỏ qua vị trí vật lý. Lịch sử phải giữ quyết định cũ, quyết định thay thế và lý do.

## 5. Trạng thái, sự kiện và bằng chứng chuyển giao

### Mô hình trạng thái tối giản theo từng trục

Không cần tạo một trạng thái tổng hợp cho mọi tổ hợp. Có thể dùng các trục độc lập sau:

| Trục | Giá trị minh họa | Quy tắc chính |
|---|---|---|
| Tiếp nhận | Dự kiến đến → Đã ghi nhận hiện diện → Đã chấp nhận tiếp nhận | Chỉ bước cuối xác nhận trách nhiệm theo chính sách bàn giao |
| Điều kiện khai thác | Chờ kiểm tra / Được phép / Bị giữ | Mở khóa cần lý do và đúng thẩm quyền |
| Định tuyến | Chưa có / Chờ xác minh / Đã phân hướng / Cần phân hướng lại | Đổi hướng không xóa lịch sử hướng cũ |
| Vị trí khai thác | Cửa nhận / Khu ngoại lệ / Ô chia / Khu chờ chuyến | Vị trí phải có sự kiện hoặc bằng chứng tương ứng |

Nếu doanh nghiệp gộp ghi nhận hiện diện và chấp nhận tiếp nhận vào một thao tác, tiêu chí chấp nhận và quyền người thao tác vẫn phải rõ. Một sự kiện quét lỗi ở cửa nhận không được tự động làm thay đổi trách nhiệm nhưng cũng không được biến mất khỏi nhật ký thao tác.

### Hợp đồng sự kiện cho một lượt quét

Bản ghi cần phân biệt dữ liệu thiết bị gửi và kết quả xử lý nghiệp vụ. Bộ trường minh họa:

```text
scan_event_id: EVT-H01-000184
parcel_id: K-820-1
raw_code: K8201
hub_id: H01
receiving_session_id: NH-062
handover_id: BG-062
operator_id: NV-14
device_id: MAY-03
event_type: INBOUND_SCAN
occurred_at: 08:12:10
received_at: 08:12:12
device_sequence: 184
processing_result: ACCEPTED
route_decision_id: QD-908
```

Thời gian trong ví dụ thuộc cùng ngày vận hành giả định. Hồ sơ thực tế cần ngày, múi giờ/độ lệch giờ và cơ chế phát hiện đồng hồ thiết bị sai. `occurred_at` phục vụ diễn biến tại hiện trường; `received_at` cho biết hệ thống nhận khi nào. Không dùng riêng một trường để suy ra toàn bộ thứ tự trách nhiệm.

`scan_event_id` hỗ trợ nhận diện một sự kiện được gửi lại. Khóa đối chiếu trạng thái còn cần ngữ cảnh như kiện, hub, bước xử lý và phiên bàn giao. Cùng mã kiện có thể được quét hợp lệ nhiều lần ở các bước khác nhau hoặc quay lại cùng hub trong một chu kỳ vận chuyển khác. Vì vậy không được chặn vĩnh viễn mọi quét sau lần đầu chỉ dựa vào mã kiện.

### Quét trùng, sai thứ tự và mất kết nối

| Tình huống | Quy tắc xử lý mẫu | Bằng chứng cần giữ |
|---|---|---|
| Thiết bị gửi lại cùng `scan_event_id` | Trả lại kết quả đã ghi, không tăng số kiện, không tạo thêm lần nhận | Liên kết yêu cầu gửi lại với sự kiện gốc |
| Quét lại cùng kiện trong cùng bước tiếp nhận | Hiển thị đã nhận trong phiên; không đếm thêm. Nếu mã xuất hiện trên hai kiện vật lý thì lập ngoại lệ nhãn trùng | Người, thiết bị, thời điểm và kết quả lượt quét lại |
| Sự kiện nhận đến sau sự kiện vào ô chia | Không kéo lùi trạng thái hiện tại; kiểm tra chuỗi và bổ sung lịch sử nếu bằng chứng hợp lệ | Cả thời điểm phát sinh, nhận hệ thống và kết quả đối soát |
| Quét nhận mới xuất hiện sau khi đã có bằng chứng xuất hub | Giữ sự kiện để điều tra; phân biệt gửi chậm với kiện thật quay về | Phiên/chuyến, vị trí, chuỗi thiết bị, bằng chứng liên quan |
| Thiết bị mất kết nối | Ghi vào hàng đợi có mã sự kiện; hiển thị chưa đồng bộ. Chỉ cho xử lý vật lý trong phạm vi dự phòng được duyệt | Thời gian phát sinh, phiên bản cấu hình cục bộ, tình trạng đồng bộ |
| Đồng bộ xong nhưng hồ sơ đã đổi tuyến hoặc bị giữ | Kiểm tra lại quyết định; không mặc nhiên dùng kết quả cũ | Quyết định tạm, dữ liệu mới, vị trí cần chặn/lấy lại kiện |

Không dùng quy tắc “bản ghi nhận cuối cùng thắng” để giải quyết mọi xung đột. Ví dụ một quét nhận bị gửi chậm không thể làm kiện đã bàn giao đi trở lại trạng thái đang ở cửa nhận. Ngược lại, sự kiện bất thường không được bỏ qua chỉ vì trái với trạng thái mong đợi; nó có thể phản ánh sai lệch vật lý thật.

Với mất kết nối, một chính sách thận trọng trong ví dụ là cho ghi nhận và giữ kiện tại khu chờ, chưa đưa vào tải đi nếu chưa xác minh được lệnh giữ và tuyến hiện hành. Doanh nghiệp có thể có phương án dự phòng khác nhưng phải chỉ rõ giới hạn, người phê duyệt và cách đối soát khi có mạng. Một con số “đã quét cục bộ” không được hiển thị như “đã tiếp nhận trên hệ thống trung tâm”.

## 6. Sản phẩm mẫu: bảng kê cân số nhưng vẫn có chênh lệch

### Dữ kiện

Tình huống học tập độc lập tại hub `H01`, không phải dữ liệu vận hành thực:

- Bảng kê `BG-062` chốt 6 kiện: `K-820-1`, `K-820-2`, `K-821-1`, `K-822-1`, `K-823-1`, `K-824-1`.
- Hai kiện `K-820-1`, `K-820-2` cùng thuộc vận đơn `VD-820`; các kiện còn lại thuộc các vận đơn riêng.
- Chính sách dịch vụ trong tình huống cho phép các kiện của `VD-820` trung chuyển độc lập; không cần chờ đủ kiện để rời hub. Quyền này không phải quyền giao một phần cho người nhận.
- Trong lần kiểm đếm này, hub thấy 6 kiện vật lý, đều đã nhận diện được mã duy nhất: `K-820-1`, `K-821-1`, `K-822-1`, `K-823-1`, `K-824-1`, `K-825-1`.
- `K-820-1` bị quét thêm một lần trong cùng bước tiếp nhận, không phải một kiện vật lý khác.
- `K-825-1` không thuộc bảng kê; theo chính sách ví dụ, phải xác minh và duyệt bổ sung bàn giao trước khi đi tiếp.
- `K-822-1` có lệnh giữ hợp lệ. `K-823-1` thiếu ánh xạ vùng đích. Các kiện khác không có bất thường về bao gói.
- Cấu hình tuyến `V12` đang có hiệu lực. Đích của `K-820-1`, `K-821-1`, `K-824-1` đều hợp lệ. `K-820-1`, `K-821-1` đi nhóm `T-N`; `K-824-1` đi nhóm `T-S`.
- Giờ cắt nhận của chuyến `N1` thuộc nhóm `T-N` là 08:30, không nhận thêm từ đúng 08:30. Chuyến `N2` cùng nhóm được duyệt là phương án kế tiếp. Chuyến nhóm `T-S` còn nhận trong cả tình huống.
- `K-820-1` được xác nhận đủ điều kiện lúc 08:20; `K-821-1` lúc 08:31; `K-824-1` lúc 08:25. Quy tắc ví dụ dùng thời điểm xác nhận đủ điều kiện để xét giờ cắt và chưa xét giới hạn năng lực khác.

### Câu hỏi xử lý

1. Bảng kê có được kết luận “nhận đủ” vì có 6 kiện vật lý và 7 lượt quét không?
2. Những kiện nào được đưa vào khu chia, kiện nào phải ở khu ngoại lệ?
3. `VD-820` nên thể hiện kết quả tiếp nhận thế nào?
4. Kiện `K-821-1` có cần đổi nhóm tuyến vì không kịp chuyến `N1` không?
5. Có thể đóng hồ sơ bàn giao mà xóa danh sách chênh lệch để tránh treo báo cáo không?

### Tự đối chiếu

Có **6 mã kiện thực nhận duy nhất**, không phải 7. Đối chiếu theo mã cho thấy:

- Đúng dự kiến đã nhận: 5 kiện.
- Dự kiến chưa nhận: 1 kiện, `K-820-2`.
- Thực nhận ngoài dự kiến: 1 kiện, `K-825-1`.
- Lượt quét lặp của `K-820-1`: không tạo thêm kiện hay lần tiếp nhận.

Sáu kiện thực tế bằng sáu kiện dự kiến về tổng số nhưng hai tập mã khác nhau. Không được dùng phép cân số tổng để bù kiện thiếu bằng kiện thừa.

| Kiện | Kết quả tại thời điểm xét | Hướng/khu xử lý |
|---|---|---|
| `K-820-1` | Đã nhận, đủ điều kiện, trước giờ cắt | Khu `T-N`, dự kiến chuyến `N1` |
| `K-820-2` | Chưa thấy trong lần kiểm đếm | Danh sách dự kiến chưa nhận; không tạo vị trí giả |
| `K-821-1` | Đã nhận, đủ điều kiện, sau giờ cắt | Giữ nhóm `T-N`, khu chờ chuyến `N2` |
| `K-822-1` | Đã nhận nhưng bị giữ | Khu giữ; tuyến tính sẵn không mở quyền đi |
| `K-823-1` | Đã nhận, chưa đủ dữ liệu phân tuyến | Khu xác minh tuyến |
| `K-824-1` | Đã nhận, đủ điều kiện | Khu `T-S`, theo chuyến còn nhận |
| `K-825-1` | Có mặt ngoài bảng kê, chờ duyệt bàn giao bổ sung | Khu ngoài bảng kê; chưa tự đi tiếp |

Có 3 kiện sẵn sàng đưa vào khu chia/chờ chuyến theo hướng đã duyệt và 3 kiện thực có cần xử lý ngoại lệ. Một kiện khác trên bảng kê vẫn chưa nhận. Với `VD-820`, kết quả là đã nhận 1/2 kiện, không phải nhận đủ vận đơn. Hồ sơ bàn giao có thể được kết sổ **có chênh lệch** nếu chính sách cho phép và người có quyền xác nhận, nhưng các việc cần xử lý cùng bằng chứng phải tiếp tục được theo dõi. Kết sổ không đồng nghĩa giải quyết xong hay xóa thiếu/thừa.

`K-820-1` được phép đi trước vì dữ kiện đã cấp quyền trung chuyển tách kiện theo dịch vụ, không phải chỉ vì hệ thống đã tính ra tuyến. Nếu doanh nghiệp yêu cầu gom đủ, kiện này vẫn có thể có hướng `T-N` nhưng phải chờ `K-820-2`; không được suy quyền đi trước từ kết quả phân hướng.

### Hồ sơ đầu ra từ tiếp nhận đến kết sổ

Để hoàn thiện ví dụ, bổ sung dữ kiện giả định: trưởng ca `TC-01` có quyền kết sổ có chênh lệch, đã duyệt lúc 08:40 trong cùng ngày vận hành và giao bốn việc mở với người phụ trách, hạn xử lý như bảng dưới; chưa có phê duyệt bổ sung cho `K-825-1`. Đây là quyết định kết sổ phiên, không phải quyết định bỏ qua kiện thiếu hoặc nhận kiện ngoài bảng kê. Năm kiện khớp đã được xác nhận chấp nhận trách nhiệm trong phiên.

| Thành phần đầu ra của `BG-062` | Giá trị hoàn chỉnh tại lúc kết sổ |
|---|---|
| Căn cứ nhận | Bảng kê chốt 6 mã; nhật ký 7 lượt quét ứng với 6 mã thực có; bằng chứng kiểm đếm tại `H01` |
| Phạm vi trách nhiệm đã chấp nhận | 5 kiện đúng bảng kê đã nhận; `K-825-1` mới xác nhận hiện diện, chờ duyệt bàn giao bổ sung |
| Đối chiếu | 5 mã khớp; thiếu `K-820-2`; ngoài bảng kê `K-825-1`; quét lặp `K-820-1` không tăng đếm |
| Quyết định đi tiếp | Theo `V12`: `K-820-1 → T-N/N1`, `K-821-1 → T-N/N2`, `K-824-1 → T-S` theo chuyến còn nhận; mỗi quyết định gắn sự kiện xác nhận đủ điều kiện |
| Việc mở: thiếu kiện | Điều phối tiếp nhận `TN-01`, hạn 09:00 cùng ngày: đối chiếu bên giao và vật chứa của `K-820-2`; chỉ đóng việc khi có bằng chứng tìm thấy hoặc kết luận chênh lệch được duyệt |
| Việc mở: ngoài bảng kê | Người duyệt bổ sung `TC-01`, hạn 09:15 cùng ngày: xác minh và quyết định bàn giao bổ sung cho `K-825-1`; kiện nằm khu ngoài bảng kê, chưa phát hành quyền đi |
| Việc mở: giữ hàng | Đầu mối lệnh giữ `GH-01`, hạn phản hồi 09:10 cùng ngày: xử lý `K-822-1`; chỉ mở khi có quyết định gỡ giữ hợp lệ và đánh giá lại tuyến, quá hạn phản hồi vẫn giữ kiện và báo trưởng ca |
| Việc mở: thiếu ánh xạ | Điều phối tuyến `DT-01`, hạn 09:05 cùng ngày: xác minh vùng đích `K-823-1`; chỉ đưa vào chia sau khi hồ sơ có thẩm quyền được sửa và phát hành quyết định mới |
| Kết sổ | Đã kết sổ có chênh lệch: `TC-01` duyệt lúc 08:40, liên kết bảng kê chốt, nhật ký kiểm đếm và bằng chứng bàn giao; bốn việc mở cùng người phụ trách và hạn được giữ nguyên |
| Giới hạn kết quả | Chưa xác nhận xếp tải, xuất hub, giao cho người nhận hoặc thu COD cho bất kỳ kiện nào |

Các mã người phụ trách và hạn trên chỉ thuộc ví dụ. Hết hạn mà chưa giải quyết thì báo `TC-01`, giữ việc ở trạng thái mở và giữ điều kiện chặn tương ứng; không tự gỡ giữ, tự nhận kiện ngoài bảng kê hay xác nhận đã tìm thấy kiện. Khi áp dụng, nếu chưa gán người phụ trách và hạn theo chính sách thật thì hồ sơ phải chờ hoàn thiện kết sổ.

Ba nhóm chỉ số cần hiển thị riêng là **6 kiện hiện diện**, **5 kiện chấp nhận trách nhiệm**, **3 kiện đủ điều kiện chia/chờ chuyến đã có hướng**. Nhờ vậy màn hình không dùng một số “đã nhận” để che sự khác nhau giữa kiểm đếm, bàn giao và quyền đi.

### Các điểm phân tích thiết kế và lý do chọn

| Quyết định thiết kế | Vì sao chọn | Cách chứng minh trong sản phẩm |
|---|---|---|
| Đối chiếu tập mã thay vì cân tổng | Thiếu một mã và thừa một mã có thể triệt tiêu về số lượng nhưng không triệt tiêu trách nhiệm | Hồ sơ vẫn mở hai việc riêng cho `K-820-2` và `K-825-1` dù tổng 6 bằng 6 |
| Tách hiện diện khỏi chấp nhận bàn giao | Hub cần kiểm soát vị trí của kiện ngoài bảng kê ngay cả khi chưa được phép nhận trách nhiệm | `K-825-1` có vị trí ngoại lệ nhưng không được tự đi theo tuyến tính sẵn |
| Tách nhóm tuyến khỏi chuyến | Lỡ giờ cắt làm đổi lựa chọn chuyến, không đương nhiên đổi nút kế tiếp hoặc dịch vụ | `K-821-1` giữ `T-N` và chờ `N2`; tại đúng 08:30 cũng không chọn `N1` |
| Giữ quyết định và phiên bản làm bằng chứng | Một quyết định đúng lúc nhận có thể bị thay thế khi có lệnh giữ hoặc cấu hình mới | Mọi hướng đi liên kết `V12`, mốc đủ điều kiện và quyết định thay thế nếu phát sinh |

Nhánh biên xuyên suốt là quét lặp không làm tăng số nhận, và nhánh ngoại lệ là kiện ngoài bảng kê chưa được duyệt dù có thể tính tuyến. Cả hai đều có đầu ra kiểm chứng được, thay vì chỉ ghi chung “xử lý lỗi”.

## 7. Tiêu chí nghiệm thu gắn với vận hành

Bộ kiểm thử cần kiểm tra đồng thời kết quả hệ thống, chỉ dẫn trên thiết bị, vị trí vật lý được yêu cầu và dấu vết kiểm toán. Chỉ kiểm tra một trường trạng thái là chưa đủ.

| Mã | Điều kiện và hành động | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Quét một kiện đúng bảng kê, đúng hub, đủ dữ liệu và không bị giữ | Tăng một kiện thực nhận duy nhất, ghi người nhận/phiên, tạo đúng hướng theo phiên bản hợp lệ; không ghi đã xuất hub |
| AC-02 | Gửi lại cùng mã sự kiện sau lỗi mạng | Kết quả nghiệp vụ không nhân đôi; thiết bị nhận được xác nhận của sự kiện gốc |
| AC-03 | Quét lại cùng kiện tại bước nhận | Không tăng số thực nhận, có cảnh báo đã nhận; vẫn lưu được dấu vết thao tác |
| AC-04 | Hai kiện vật lý mang cùng nhãn | Chặn kết luận đủ nhận diện, lập ngoại lệ; không tự gộp thành một kiện hoặc tự đặt mã mới không kiểm soát |
| AC-05 | Một trong hai kiện của vận đơn đã nhận | Vận đơn hiển thị 1/2 và danh sách kiện chưa đến; không suy thành đủ đơn, không tạo lần giao cho người nhận |
| AC-06 | Kiện ngoài bảng kê có tuyến rõ ràng | Ghi được hiện diện và lý do ngoại lệ; chỉ mở quyền đi khi có phê duyệt/đối soát đúng chính sách |
| AC-07 | Kiện có lệnh giữ nhưng nhãn ghi tuyến hợp lệ | Hiển thị khu giữ, không cho xác nhận vào tải đi; hành vi mở khóa bị giới hạn theo quyền |
| AC-08 | Địa chỉ hoặc vùng đích không xác định | Không chọn tuyến mặc định âm thầm; tạo việc xác minh với người chịu trách nhiệm |
| AC-09 | Xác nhận đủ điều kiện lúc 08:30 theo quy tắc giờ cắt ví dụ | Không gán chuyến `N1`; áp dụng `N2` nếu các điều kiện khác thỏa mãn; nhóm tuyến vẫn là `T-N` |
| AC-10 | Có sự kiện xuất hub hợp lệ rồi mới nhận quét nhận gửi chậm | Không kéo lùi trạng thái hiện tại; bổ sung lịch sử hoặc chuyển đối soát tùy bằng chứng, không mất sự kiện |
| AC-11 | Quét ngoại tuyến rồi đồng bộ khi hồ sơ xuất hiện lệnh giữ | Không tự cho đi theo quyết định tạm; sinh cảnh báo và yêu cầu kiểm soát kiện tại vị trí gần nhất |
| AC-12 | Đổi tuyến sau khi kiện đã gắn tải khóa | Không chỉ sửa hướng trên màn hình; yêu cầu quy trình tháo liên kết, xác nhận lấy kiện và đối chiếu tải |
| AC-13 | Sáu kiện thực tế khác tập sáu kiện dự kiến như tình huống | Hiển thị 5 khớp, 1 thiếu, 1 ngoài bảng kê; không báo “đủ” chỉ vì tổng số bằng nhau |

Tiếp nhận tại hub không phải bằng chứng giao hàng cho người nhận, cũng không phải bằng chứng thu COD. Nếu vận đơn có khoản COD, việc quét nhận hoặc phân hướng không được tự ghi “đã thu tiền”. Tương tự, một bằng chứng giao hàng hoặc bảng kê COD đến hệ thống chậm không được dùng để giả lập một lần nhận hub mới. Các sự kiện thuộc chặng khác cần được liên kết đúng vận đơn/kiện/lần giao và đối soát riêng. Điều này tránh việc một thao tác tại kho vô tình tạo nghĩa vụ thanh toán hoặc báo giao thành công sai.

## 8. Quan sát chất lượng luồng và chốt yêu cầu

### Chỉ số giúp phát hiện đúng loại vấn đề

| Chỉ số | Cách hiểu trong phạm vi bài | Lưu ý khi đo |
|---|---|---|
| Thời gian chờ tiếp nhận | Từ mốc bàn giao/đến cửa đã thống nhất đến xác nhận nhận kiện | Phân biệt thời gian thực tế với thời gian đồng bộ; không chỉ lấy lúc server nhận |
| Thời gian chờ có hướng hợp lệ | Từ lúc nhận đến lúc phát hành quyết định cho đi | Tách chờ dữ liệu, chờ phê duyệt, chờ cấu hình và chờ chuyến |
| Tỷ lệ ngoài bảng kê/thiếu | Số mã lệch trên mẫu số đã xác định theo phiên | Không bù trừ thiếu với thừa; không trộn phiên đang dỡ với phiên đã kết sổ |
| Tỷ lệ phân hướng lại | Kiện có quyết định thay thế trên số kiện đã phân hướng | Tách đổi mạng lưới hợp lệ với sửa chia nhầm |
| Tuổi tồn ngoại lệ | Thời gian từ khi vào ngoại lệ đến hiện tại hoặc khi được giải quyết | Đổi người phụ trách không làm đặt lại đồng hồ |
| Lượt quét lặp và gửi lại | Dấu hiệu thao tác hoặc chất lượng kết nối | Không cộng vào sản lượng kiện thực nhận |

Một dashboard “100% kiện đã có tuyến” có thể che giấu việc kiện bị giữ vẫn được cho đi hoặc kiện ngoài bảng kê bị đẩy vào tuyến mặc định. Chỉ số cần gắn với điều kiện được phép đi và đối soát vật lý, không chỉ độ đầy của trường dữ liệu.

### Những điểm phải chốt với vận hành trước khi triển khai

- Đơn vị nhận diện vật lý là kiện hay vật chứa? Khi nào được ghi nhận theo cấp vật chứa và khi nào bắt buộc mở kiểm đếm?
- Mốc nào chuyển trách nhiệm từ bên giao sang hub? Có được chấp nhận bàn giao có chênh lệch không và ai duyệt?
- Nguồn hồ sơ, cấu hình tuyến và lệnh giữ nào có thẩm quyền? Thay đổi có hiệu lực từ khi nào và áp dụng tới nhóm kiện nào?
- Quy tắc tách kiện cùng vận đơn là gì? Trường hợp nào phải chờ đủ kiện trước khi cho đi?
- Hết giờ cắt thì đổi chuyến hay đổi cả tuyến? Điều kiện dùng phương án thay thế và người phê duyệt là ai?
- Mất mạng cho phép làm đến bước vật lý nào? Ai chịu trách nhiệm khu chờ và cách kiểm kê khi đồng bộ xung đột?
- Đối chiếu thiếu, thừa, nhãn trùng được giải quyết bằng bằng chứng nào? Việc nào có thời hạn và cần nâng cấp xử lý?
- Khi đổi hướng, làm sao bảo đảm kiện thật được lấy khỏi khu/tải cũ trước khi xác nhận hướng mới?

Một thiết kế tốt không chỉ chỉ ra một ô chia. Nó tạo được chuỗi giải thích: kiện nào thực sự đến, ai nhận, nhận theo phạm vi nào, vì sao được đi hoặc bị giữ, tuyến nào có hiệu lực, và bằng chứng nào cho thấy chỉ dẫn đã được thực hiện. Chuỗi đó là nền tảng để truy vết sai tuyến, kiểm soát tồn tại hub và bảo vệ trách nhiệm qua lần bàn giao kế tiếp.


## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo nhận đủ khi số lượt quét bằng số kiện bảng kê | Quét lặp làm tăng sản lượng giả; kiện ngoài bảng kê che kiện chưa đến | Đếm mã kiện duy nhất trong đúng phiên, đối chiếu ba tập khớp/thiếu/ngoài dự kiến. Sai: 7 quét = 7 kiện; đúng: 7 quét có thể chỉ là 6 kiện |
| Nhận một bao rồi hiển thị mọi kiện con đã kiểm đếm | Gộp mức vật chứa và mức kiện khiến bằng chứng không đủ để quy trách nhiệm khi mở bao thiếu | Ghi cấp nhận là bao và tình trạng niêm phong; chỉ sinh xác nhận kiểm đếm từng kiện khi thực hiện bước mở/đối chiếu được phép |
| Tự đẩy kiện ngoài bảng kê vào ô chia vì tìm thấy tuyến | Nhầm khả năng tính tuyến với quyền chấp nhận bàn giao, dễ chuyển tiếp một kiện chưa rõ phạm vi trách nhiệm | Ghi hiện diện, đưa khu ngoại lệ, yêu cầu duyệt bổ sung; chỉ mở quyền đi sau khi điều kiện bàn giao và tuyến đều đạt |
| Dùng tuyến trên nhãn dù hồ sơ có lệnh giữ hoặc đích mới | Nhãn là ảnh chụp thông tin cũ, có thể dẫn kiện đến sai nơi hoặc bỏ qua chặn khai thác | Kiểm tra nguồn có thẩm quyền và phiên bản hiện hành; giữ/đổi nhãn theo quyền rồi mới phát chỉ dẫn vật lý |
| Nhận bản tin cuối cùng thì ghi đè toàn bộ trạng thái | Đồng bộ chậm bị hiểu thành sự kiện mới, làm kiện đã xuất hub quay lại cửa nhận trên màn hình | Dùng mã sự kiện để chống xử lý lặp, đối chiếu mốc phát sinh/nhận cùng phiên và chuỗi bằng chứng; sự kiện mâu thuẫn vào đối soát thay vì kéo lùi trạng thái |
| Đổi tuyến trên màn hình sau khi tải đã khóa mà không lấy kiện ra | Trạng thái logic và hàng thật tách nhau; bảng kê chuyến cũ vẫn mang kiện | Yêu cầu quyền mở xử lý tải, xác nhận lấy kiện, bỏ liên kết tải cũ, đối chiếu số lượng rồi mới phát hành chỉ dẫn mới |
| Coi quét nhận hub là giao thành công hoặc đã thu COD | Lẫn sự kiện kho với lần giao và giao dịch tiền, gây báo sai dịch vụ và nghĩa vụ đối soát tiền | Quét hub chỉ cập nhật đúng trục tiếp nhận/khai thác; giao thành công phải có bằng chứng lần giao, tiền phải đối chiếu bảng kê COD riêng |

## Bài thực hành

Các bài dưới đây độc lập với nhau và độc lập với `BG-062`. Mã, giờ và chính sách là dữ kiện học tập cho từng bài; không cộng dồn giữa các bài.

### Bài 1. Đối chiếu theo mã kiện

Bảng kê `BG-A` gồm `A1, A2, A3, A4`. Nhật ký kiểm đếm trong cùng phiên có năm lượt quét `A1, A1, A3, A4, A5`; bốn kiện vật lý mang bốn mã duy nhất, không có nhãn trùng giữa hai kiện. `A1` và `A2` cùng vận đơn `VD-A`. Các mã khớp được chấp nhận tiếp nhận; `A5` chỉ ghi hiện diện chờ duyệt ngoài bảng kê.

**Yêu cầu đầu ra:** Đánh số năm kết quả: (1) tập khớp; (2) tập chưa nhận; (3) tập ngoài dự kiến; (4) số kiện hiện diện và số đã chấp nhận trách nhiệm; (5) kết quả tiếp nhận `VD-A`. Giải thích vì sao không thể dùng năm lượt quét để kết luận nhận đủ.

### Bài 2. Chọn hướng, chuyến và khu xử lý

Tại `H-A`, bốn kiện đã được chấp nhận tiếp nhận, có danh tính và đích hợp lệ, đều thuộc nhóm `T-B`. Chuyến `B1` không nhận thêm từ đúng 10:00; `B2` cùng nhóm là phương án kế tiếp được duyệt, còn năng lực. Dùng thời điểm xác nhận đủ điều kiện để xét giờ cắt. `B01` đủ điều kiện lúc 09:59; `B02` lúc 10:00; `B03` đang có lệnh giữ nên chưa có mốc đủ điều kiện; `B04` không bị giữ nhưng cấu hình trả về hai nút kế tiếp cùng ưu tiên nên cũng chưa được xác nhận đủ điều kiện.

**Yêu cầu đầu ra:** Lập bảng bốn hàng gồm kiện, quyền đi, hướng/chuyến hoặc lý do chưa quyết định, khu vật lý và bằng chứng phải lưu. Không chọn ngẫu nhiên một nút cho `B04`.

### Bài 3. Xử lý đồng bộ muộn và gửi lại

Trong phiên `NH-C`, thiết bị lưu ngoại tuyến sự kiện nhận `EV-C1` cho `C01` lúc 11:02. Sau khi có mạng ở một trạm khác, hệ thống đã ghi sự kiện vào ô chia lúc 11:08 và xuất hub lúc 11:20, có bằng chứng bàn giao hợp lệ và cùng chu kỳ vận chuyển. `EV-C1` đến hệ thống lúc 11:30, có chuỗi thiết bị đã được kiểm chứng, phù hợp bằng chứng tiếp nhận của phiên; thiết bị gửi lại chính `EV-C1` lúc 11:31. Không có kiện vật lý quay về hub.

**Yêu cầu đầu ra:** Nêu cách ghi lịch sử, trạng thái hiện tại, cách xử lý lần gửi lại, kết quả đếm kiện và phản hồi cho thiết bị. Thêm hai trường dữ liệu hoặc bằng chứng cần kiểm tra nếu không đủ căn cứ xác nhận đây là sự kiện phát sinh trước khi xuất.

### Bài 4. Đổi hướng khi tải đã khóa

Kiện `D01` đã nhận, đang nằm trong tải khóa `LD-1` cho tuyến `T-C`, chưa xuất hub. Hồ sơ đích vừa được thay đổi hợp lệ, tuyến mới là `T-D`; cả tải và kiện đã xác nhận có mặt tại khu chờ xuất. Chính sách cho phép người phụ trách ca duyệt mở xử lý tải nhưng nhân viên quét không được tự mở khóa. Nếu chưa lấy được kiện, cấm xác nhận đã chuyển tuyến vật lý.

**Yêu cầu đầu ra:** Viết trình tự xử lý có kiểm soát từ lúc phát hiện thay đổi đến lúc kiện đủ điều kiện vào tải mới; giữ quyết định cũ để truy vết. Viết hai tiêu chí Given–When–Then: một cho luồng thành công và một cho trường hợp không tìm thấy kiện trong tải.

### Bài 5. Thiết kế tiếp nhận nhiều kiện khi mất mạng

`VD-E` có hai kiện `E01, E02`; chỉ `E01` được thấy và quét ngoại tuyến tại `H-E` lúc 14:00, đúng bảng kê. Màn hình cục bộ đang dùng cấu hình `V5`. Chính sách dự phòng chỉ cho ghi hiện diện và giữ khu chờ, chưa chấp nhận trách nhiệm trên hệ thống trung tâm và chưa đưa vào tải đi. Khi đồng bộ lúc 14:10, nguồn có thẩm quyền cho biết `E01` có lệnh giữ hiệu lực từ 13:55. Chưa có lần giao ở chặng cuối, bằng chứng giao hàng hay bảng kê thu tiền nào. Vận đơn có COD 500.000 đồng.

**Yêu cầu đầu ra:** Thiết kế bảng kết quả tại 14:00 và 14:10 cho hiện diện, trách nhiệm tiếp nhận, điều kiện khai thác, tuyến/khu, đồng bộ, tổng hợp vận đơn và COD. Nêu việc tiếp theo cùng người xử lý theo vai trò. Viết ba tiêu chí nghiệm thu để không bỏ qua lệnh giữ, không báo nhận đủ và không ghi thu tiền sai.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>

**Bài 1.**

1. Tập khớp: `{A1, A3, A4}`, gồm 3 mã.
2. Tập chưa nhận: `{A2}`, gồm 1 mã.
3. Tập ngoài dự kiến: `{A5}`, gồm 1 mã.
4. Có 4 kiện hiện diện và 3 kiện được chấp nhận trách nhiệm. Lượt quét thứ hai của `A1` không tạo kiện mới; `A5` chưa được duyệt nhận bổ sung.
5. `VD-A` đã chấp nhận nhận 1/2 kiện, còn thiếu `A2`; không suy thành đã nhận đủ đơn hay đã thực hiện một lần giao. Năm lượt quét không phải năm kiện, và thiếu `A2` không được bù bằng `A5`.

**Bài 2.**

| Kiện | Quyền đi và hướng/chuyến | Khu vật lý | Bằng chứng |
|---|---|---|---|
| `B01` | Được đi `T-B/B1` | Ô chia cho `B1` | Mốc đủ điều kiện 09:59, phiên bản tuyến, quyết định và sự kiện nhận |
| `B02` | Được phân hướng `T-B`, chờ `B2` | Khu chờ chuyến `B2`, không vào tải `B1` | Mốc 10:00, quy tắc cắt có biên loại trừ, căn cứ chọn `B2` |
| `B03` | Chặn đi, chưa gán chuyến được phép xuất | Khu giữ | Mã lệnh giữ, hiệu lực, người/bộ phận có quyền gỡ giữ |
| `B04` | Chưa có một nút kế tiếp được quyết định; chưa cho đi | Khu ngoại lệ tuyến | Hai kết quả cùng ưu tiên, phiên bản cấu hình, việc giao điều phối giải quyết |

`B02` không đổi nhóm chỉ vì lỡ chuyến; `B03` không được dùng tuyến tính sẵn để vượt lệnh giữ. `B04` có nhóm dự kiến không đồng nghĩa đã có tuyến đủ xác định để khai thác.

**Bài 3.** Giữ trạng thái hiện tại đã xuất hub vì bằng chứng xác nhận kiện không quay lại. Bổ sung `EV-C1` vào lịch sử theo mốc phát sinh 11:02, đồng thời giữ mốc nhận 11:30 và căn cứ đối soát chuỗi sự kiện; không tạo một lần bàn giao nhận mới ở 11:30. Số kiện duy nhất đã nhận trong phiên là 1, không tăng theo số lần gửi; việc bổ sung sự kiện vào hồ sơ đã có cũng không được cộng lại sản lượng đã hạch toán. Lần gửi lại 11:31 trả kết quả đã xử lý gắn với `EV-C1`, không tạo thêm quyết định hay kéo lùi trạng thái. Thiết bị nhận xác nhận đồng bộ và thông tin kiện hiện đã xuất, không báo đang ở cửa nhận. Nếu bằng chứng chưa đủ, kiểm tra ít nhất chu kỳ/phiên bàn giao và chuỗi thiết bị hoặc độ lệch đồng hồ; có thể đối chiếu vị trí quét và chứng từ xuất. Giữ sự kiện chờ đối soát thay vì tự chèn một lịch sử đã xác nhận.

**Bài 4.** Đánh dấu cần phân hướng lại, ngăn việc xuất `LD-1` khi chưa xử lý kiện bị tác động theo chính sách; lưu căn cứ đổi đích và quyết định `T-C`. Người phụ trách ca duyệt mở xử lý tải, nhân viên xác nhận tìm và lấy `D01` ra, quét vị trí mới, gỡ liên kết `LD-1` và đối chiếu bảng kê tải còn lại. Kiểm tra lại lệnh giữ, tuyến mới và điều kiện chuyến; phát hành quyết định `T-D` thay thế có liên kết quyết định cũ, rồi mới cho xác nhận kiện vào khu/tải mới. Đóng lại tải cũ với bằng chứng người duyệt và kiểm đếm sau điều chỉnh theo quy trình.

- **Given** `D01` nằm trong `LD-1` chưa xuất và thay đổi đích đã duyệt, **When** người có quyền duyệt xử lý tải và nhân viên xác nhận lấy kiện, đối chiếu tải cũ, hoàn tất kiểm tra tuyến mới, **Then** liên kết tải cũ không còn hiệu lực cho kiện, quyết định `T-D` được ghi có lịch sử thay thế, kiện mới được phép vào khu mới. Quyền và hàng thật phải khớp nhau trước khi phát chỉ dẫn tiếp.
- **Given** có yêu cầu đổi hướng nhưng không tìm thấy `D01` trong `LD-1`, **When** nhân viên báo kiểm đếm không khớp, **Then** mở ngoại lệ vị trí, giữ lịch sử liên kết và đánh dấu liên kết tải đang tranh chấp, chặn xác nhận chuyển tuyến vật lý hoặc xuất kiện cho đến khi đối soát xong; không ghi giả đã lấy ra chỉ để hoàn tất thao tác.

**Bài 5.**

| Trục kết quả | Lúc 14:00 | Sau đồng bộ 14:10 |
|---|---|---|
| Hiện diện | Cục bộ ghi thấy `E01`, chưa thấy `E02` | Trung tâm xác nhận bản ghi hiện diện `E01` sau kiểm tra sự kiện, `E02` vẫn chưa nhận |
| Trách nhiệm | Chưa xác nhận nhận trách nhiệm trung tâm | Vẫn chờ bước chấp nhận theo quyền; đồng bộ hiện diện và lệnh giữ không tự hoàn tất bàn giao |
| Điều kiện khai thác | Chưa xác minh nguồn hiện hành, chỉ giữ chờ | Bị giữ theo lệnh hiệu lực 13:55 |
| Tuyến/khu | Chưa cho đi; khu chờ ngoại tuyến, `V5` chỉ là căn cứ tạm | Không phát quyền đi; yêu cầu chuyển/xác nhận khu giữ từ vị trí gần nhất, không tạo vị trí giả nếu chưa quét chuyển |
| Đồng bộ | Chưa đồng bộ, có mã sự kiện để gửi lại an toàn | Đã nhận xác nhận đồng bộ, lưu cả 14:00 và 14:10, giữ liên kết sự kiện gốc |
| Tổng hợp `VD-E` | Cục bộ ghi 1/2 kiện có mặt, chưa có xác nhận nhận trách nhiệm | 1/2 kiện hiện diện; số đã chấp nhận trách nhiệm vẫn 0/2 theo dữ kiện, không báo nhận đủ |
| COD | Nghĩa vụ dự kiến 500.000 đồng; chưa có xác nhận thu | Giữ nguyên nghĩa vụ, chưa xác nhận thu; không phát sinh giao dịch thu từ quét hub |

Người nhận giữ kiện và xác nhận vị trí; điều phối tiếp nhận tiếp tục đối chiếu `E02` và hoàn thiện bàn giao; bộ phận có quyền quản lý lệnh giữ xử lý `E01`. Không để việc đồng bộ thành công tự mở quyền khai thác.

1. **Given** `E01` quét ngoại tuyến với `V5`, **When** đồng bộ phát hiện lệnh giữ đã có hiệu lực, **Then** chặn quyền đi, hiển thị lý do, giao việc xác nhận vị trí/khu giữ và lưu quyết định tạm để đối soát. Nguồn hiện hành phải thắng chỉ dẫn tạm đã lỗi thời.
2. **Given** `VD-E` có hai kiện nhưng chỉ có bằng chứng `E01`, **When** tổng hợp kết quả, **Then** hiển thị 1/2 hiện diện và trách nhiệm nhận riêng, liệt kê `E02` chưa nhận. Không suy nhận đủ từ một mã vận đơn.
3. **Given** COD 500.000 đồng nhưng không có lần giao/bằng chứng thu, **When** ghi nhận hoặc đồng bộ quét hub, **Then** không tạo thu tiền hay giao thành công; chỉ giữ khoản dự kiến để đối soát chặng sau. Tiếp nhận hàng không phải nhận tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một quyết định tuyến đã được tính trước khi xe đến không chứng minh hub đã nhận kiện?
2. Nhận một bao còn nguyên niêm phong khác gì với kiểm đếm từng kiện con về bằng chứng trách nhiệm?
3. Vì sao phải lưu cả thời điểm phát sinh và thời điểm hệ thống nhận sự kiện? Hai trường đó có đủ để tự giải mọi xung đột không?
4. Nếu hồ sơ đích hợp lệ khác hướng in trên nhãn, nhân viên có nên tự chọn hướng thuận đường nhất không? Cần xác minh điều gì?
5. Kết sổ bàn giao có chênh lệch khác gì với giải quyết xong chênh lệch?
6. Bằng chứng giao hàng hoặc bảng kê COD đến hệ thống sau quét hub có cho phép sửa lịch sử để coi quét hub là một lần giao hay một lần thu tiền không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Tuyến tính trước chỉ mô tả phương án dự kiến cho một hồ sơ. Muốn xác nhận nhận phải có bằng chứng kiện thực có và điều kiện chấp nhận bàn giao trong đúng phiên; không được tạo sự kiện vật lý từ kết quả tính toán.
2. Nhận bao chứng minh mức bàn giao bao và niêm phong theo chính sách, không tự chứng minh từng kiện con đã được quan sát độc lập. Khi mở bao phải đối chiếu các mã con và ghi nhận chênh lệch mới phát hiện, giữ nguyên bằng chứng cấp bao ban đầu.
3. Hai mốc giúp phân biệt diễn biến hiện trường với độ trễ đồng bộ. Chúng chưa đủ vì đồng hồ có thể sai và kiện có thể quay lại hub trong chu kỳ khác; phải đối chiếu phiên, loại bước, chuỗi thiết bị và chứng từ bàn giao trước khi kết luận thứ tự hợp lệ.
4. Không tự chọn thuận đường. Phải xác minh liên kết nhãn–kiện, nguồn có thẩm quyền, phiên bản đích, hiệu lực thay đổi và điều kiện giữ; nếu hồ sơ mới được duyệt thì áp dụng quy trình xác nhận/đổi nhãn, nếu còn mâu thuẫn thì đưa ngoại lệ. Việc chọn ô chia phải có căn cứ kiểm chứng được.
5. Kết sổ chốt phạm vi đã kiểm đếm cùng người xác nhận và các việc còn mở, nếu chính sách cho phép. Giải quyết xong cần bằng chứng xử lý từng việc thiếu, thừa hoặc hư hỏng và phê duyệt liên quan; đóng phiên không được xóa trách nhiệm đang điều tra.
6. Không. Bằng chứng phải gắn đúng vận đơn/kiện/lần giao và khoản thu, giữ mốc phát sinh cùng mốc nhận thực tế. Có thể bổ sung lịch sử chặng sau sau khi đối soát, nhưng không được đổi bản chất quét nhận tại kho thành giao cho người nhận hoặc thu COD.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã dùng để đếm nhận diện duy nhất một kiện; ca hai kiện trùng nhãn có đường xử lý riêng, không tự gộp hoặc tăng đếm.
- [ ] Màn hình phân biệt hiện diện, chấp nhận trách nhiệm, điều kiện cho đi và quyết định tuyến bằng bằng chứng tương ứng.
- [ ] Bảng kê được đối chiếu theo tập mã trong đúng phiên; báo riêng khớp, chưa nhận và ngoài dự kiến, không bù trừ bằng tổng.
- [ ] Nhận vật chứa không hiển thị như đã kiểm đếm độc lập mọi kiện con nếu chưa có bước xác nhận được chính sách cho phép.
- [ ] Vận đơn nhiều kiện hiển thị số đã nhận/tổng cùng mã còn thiếu; quyền trung chuyển tách kiện không bị hiểu thành quyền giao một phần.
- [ ] Bảng quyết định ưu tiên lệnh giữ, danh tính và hồ sơ hợp lệ trước tuyến; không có tuyến hoặc nhiều tuyến đồng ưu tiên đều bị chặn tự đi.
- [ ] Ca trước, đúng và sau giờ cắt có kết quả chuyến đúng; thay chuyến không tự thay nhóm tuyến khi phương án được duyệt giữ nguyên hướng.
- [ ] Gửi lại cùng sự kiện và quét lặp cùng bước không tăng số kiện hoặc tạo thêm lần nhận; vẫn tra được dấu vết thao tác.
- [ ] Sự kiện đến sai thứ tự không kéo lùi kiện đã xuất; ngoại tuyến hiển thị chưa đồng bộ và chỉ cho thao tác vật lý trong giới hạn dự phòng.
- [ ] Đổi hướng sau khóa tải yêu cầu quyền phê duyệt, xác nhận lấy kiện, đối chiếu tải và lịch sử quyết định thay thế trước khi vào hướng mới.
- [ ] Mỗi kiện ngoại lệ có vị trí, lý do, người xử lý, hạn và điều kiện mở khóa; kết sổ có chênh lệch giữ nguyên các việc chưa giải quyết.
- [ ] Quét nhận/phân hướng không sinh giao thành công hay đã thu COD; bằng chứng giao hàng và bảng kê tiền được liên kết, đối soát riêng với quyền xem phù hợp.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế định danh, dữ liệu sự kiện và nhãn trong luồng tiếp nhận/chia chọn. Chúng không ấn định giờ cắt, thẩm quyền nhận ngoài bảng kê hay chính sách giữ hàng của doanh nghiệp; các quy tắc đó phải được vận hành phê duyệt riêng.

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cấu trúc sự kiện quan sát hàng hóa, thời gian, địa điểm, bước nghiệp vụ và liên kết bằng chứng khi tiếp nhận hoặc chuyển tiếp tại hub.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra từ vựng chuẩn cho bước nghiệp vụ và trạng thái nghiệp vụ, giúp tránh dùng một mã chung cho nhận, chia chọn và xuất hàng.
3. [GS1 — GS1 Logistic Label Guideline, tra trong danh mục tiêu chuẩn](https://www.gs1.org/standards): Tra nhận diện đơn vị logistics, SSCC và nội dung nhãn khi bàn giao theo bao/lồng/pallet; phân biệt mã đơn vị gom với danh tính từng kiện con.
4. [Universal Postal Union — Standards, S10: Identification of postal items](https://www.upu.int/): Tra quy tắc mã nhận diện bưu gửi trong mạng bưu chính để phân tích khả năng đối chiếu mã, không dùng chuẩn mã để suy ra kiện đã có mặt hoặc đã nhận trách nhiệm.
