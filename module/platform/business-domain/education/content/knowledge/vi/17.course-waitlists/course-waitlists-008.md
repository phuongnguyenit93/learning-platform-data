# Thu hồi lời mời hết hạn và mời người tiếp theo

> **Trọng tâm bài học:** xác định đúng lúc quyền nhận suất hết hiệu lực, trả quyền giữ suất và xét ứng viên tiếp theo của lớp học phần. **Nguyên tắc cốt lõi:** mỗi quyền giữ suất chỉ được kết thúc một lần; lời mời bù chỉ được phát hành khi còn sức chứa, còn thời gian và ứng viên đạt điều kiện theo đúng chương trình, cơ sở và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt thời điểm hết hiệu lực, thời điểm xử lý và thời điểm thông báo trong một hồ sơ lời mời.
- Tính hạn nhận suất và số suất được mời bù khi có chấp nhận, hết hạn hoặc giảm sĩ số đồng thời.
- Thiết kế quyết định chọn người tiếp theo theo thứ tự ưu tiên, chương trình theo khóa và dữ liệu học vụ chính thức.
- Kiểm chứng các tình huống tranh suất cuối, xử lý lặp, trùng lịch và đóng đợt mà không làm vượt sức chứa.
- Lập dấu vết giải thích quyết định và thông báo phù hợp mà không tiết lộ hồ sơ của người khác.

## 1. Phạm vi

Một sinh viên không phản hồi lời mời nhận chỗ không nên giữ suất của lớp học phần vô thời hạn. Tuy vậy, “hết hạn” không đồng nghĩa với “cứ lấy người đứng kế tiếp rồi cho vào lớp”. Cơ sở đào tạo phải xác định được lời mời nào mất hiệu lực, suất nào thực sự được trả lại, ai còn đủ điều kiện và ai có quyền quyết định khi có tranh chấp.

Bài này thuộc phạm vi phân tích nghiệp vụ giáo dục và đào tạo: mô hình hóa việc thu hồi lời mời nhận chỗ từ danh sách chờ, giải phóng suất đang giữ và mời ứng viên tiếp theo. Bài không trình bày lại kỹ thuật BA cơ bản và không giả định mọi trường đều dùng cùng một quy chế.

## 2. Phân biệt các đối tượng trước khi đặt quy tắc

| Đối tượng | Ý nghĩa trong luồng danh sách chờ |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ CSDL201. Không tự đại diện cho một suất học cụ thể. |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học, có lịch, giới hạn sĩ số và nhóm đối tượng được học. Suất được giữ tại đây. |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ kỳ 1 năm học 2027–2028; không đồng nhất với cửa sổ đăng ký hay thời hạn lời mời. |
| Mục danh sách chờ | Yêu cầu chờ một lớp học phần của sinh viên; ghi thời điểm, nhóm ưu tiên, trạng thái và căn cứ xét. Chưa phải đăng ký học thành công. |
| Lời mời | Quyền có thời hạn để sinh viên nhận một suất đang được giữ; có mã riêng và gắn với một mục chờ. |
| Lần đăng ký | Bản ghi nghiệp vụ về việc sinh viên đăng ký học phần/lớp học phần. Lần học lại phải được nhận diện riêng, không sửa lần học trước thành lần mới. |
| Lần thi | Một đợt dự thi hoặc đánh giá gắn với quá trình học theo quy chế. Không được tạo lần thi chỉ vì sinh viên nhận một lời mời từ danh sách chờ. |

Một sinh viên có thể có lịch sử học CSDL201, có điểm đang phúc khảo và đang chờ một lớp CSDL201 ở kỳ mới. Ba dữ kiện đó không phải một đối tượng. Quyết định cho học lại phải dựa trên quy chế và chương trình áp dụng, không suy từ việc sinh viên xuất hiện trong danh sách chờ.

Tương tự, hết hạn lời mời không có nghĩa là xóa sinh viên khỏi cơ sở đào tạo, hủy mọi lần đăng ký hoặc xóa lịch sử thi.

## 3. Bối cảnh chính sách dùng xuyên suốt

Toàn bộ số liệu dưới đây là **tình huống giả định để học phân tích**, không phải quy định chung của một cơ sở đào tạo có thật.

| Thành phần | Dữ kiện của tình huống |
|---|---|
| Cơ sở đào tạo | Trường minh họa EDU-SEN |
| Chính sách danh sách chờ | EDU-SEN/WL/2027.1, áp dụng cho đợt đăng ký kỳ 1 năm học 2027–2028 |
| Chương trình áp dụng | CT-CNTT-K25-v2 cho khóa K25; CT-CNTT-K26-v1 cho khóa K26 |
| Học phần, lớp học phần | CSDL201; lớp CSDL201-01 của kỳ nêu trên |
| Sĩ số | 40; không có cơ chế vượt sĩ số trong chính sách này |
| Thứ tự xét | Nhóm ưu tiên hợp lệ trước, sau đó thời điểm vào danh sách chờ, cuối cùng mã mục chờ để phá hòa |
| Cách nhận suất | Phải chấp nhận lời mời; không tự động ghi danh khi được mời |
| Thời hạn thông thường | 30 phút tính từ lúc lời mời được phát hành chính thức |
| Đóng nhận chỗ | 17:00 ngày 20/08/2027, múi giờ Asia/Ho_Chi_Minh |
| Hiệu lực thời gian | Có hiệu lực từ thời điểm phát hành đến trước thời điểm hết hạn; đúng mốc hết hạn là không còn hiệu lực |
| Sau khi hết hạn | Mục chờ chuyển sang hết hạn; không tự quay về cuối hàng |
| Trở lại danh sách | Sinh viên được nộp yêu cầu mới nếu cửa sổ còn mở; giữ liên kết với mục cũ nhưng nhận thứ tự mới |
| Thông báo gặp lỗi | Ghi lỗi và xử lý hỗ trợ; lỗi gửi thông báo không tự gia hạn hay tái kích hoạt lời mời |

Quy tắc hết hạn của mỗi lời mời là:

```text
expiresAt = mốc sớm hơn giữa:
  issuedAt + 30 phút
  thời điểm đóng nhận chỗ của đợt đăng ký
```

Một lời mời phát hành lúc 16:50 chỉ có hiệu lực đến 17:00, không phải 17:20. EDU-SEN/WL/2027.1 cho phép lời mời ngắn như vậy và yêu cầu hiển thị rõ hạn thực tế. Cơ sở khác có thể đặt thời lượng tối thiểu hoặc ngừng mời sớm hơn, nhưng phải có quy tắc riêng; không được ngầm đưa quy tắc đó vào ví dụ này.

Phiên bản chính sách dùng để phân xử và dữ liệu nguồn dùng để xét phải được lưu lại. Không thay quy tắc cho lời mời đã phát hành chỉ vì một quản trị viên vừa chỉnh cấu hình. Nếu cơ sở buộc áp dụng thay đổi cho các lời mời đang tồn tại, cần có quyết định chuyển tiếp, phạm vi và thông báo rõ ràng.

## 4. Ba loại trạng thái không được gộp

Một màn hình có thể hiển thị một dòng đơn giản cho sinh viên, nhưng phân tích nghiệp vụ phải tách ba vòng đời.

### 4.1. Trạng thái mục danh sách chờ

```text
ĐANG_CHỜ → ĐƯỢC_MỜI → ĐÃ_NHẬN_SUẤT
                    → HẾT_HẠN
                    → TỪ_CHỐI
                    → BỊ_HỦY

ĐANG_CHỜ → CẦN_XÁC_MINH / KHÔNG_ĐỦ_ĐIỀU_KIỆN / TỰ_RÚT / ĐÓNG_ĐỢT
```

Các nhãn trên là từ vựng minh họa. Cơ sở cần xác định rõ trạng thái nào được quay lại hàng và điều kiện quay lại. Không dùng một trạng thái “thất bại” cho tất cả nguyên nhân.

### 4.2. Trạng thái lời mời

| Trạng thái | Ý nghĩa |
|---|---|
| CÒN_HIỆU_LỰC | Có thể được chấp nhận khi các điều kiện nhận suất vẫn thỏa mãn |
| ĐÃ_CHẤP_NHẬN | Việc nhận suất đã hoàn tất theo quy tắc của đợt đăng ký |
| HẾT_HẠN | Không được chấp nhận vì đã qua thời hạn |
| ĐÃ_TỪ_CHỐI | Sinh viên chủ động từ chối trước khi hết hiệu lực |
| BỊ_HỦY | Thu hồi bởi một nguyên nhân khác, ví dụ lớp bị hủy hoặc quyết định học vụ |

“Hết hạn” và “bị hủy” cần khác mã lý do. Việc giảm sĩ số làm thu hồi lời mời trước hạn không phải là sinh viên phản hồi chậm.

### 4.3. Trạng thái giữ suất

Suất đang được giữ cho một lời mời không đồng thời được bán lại cho một lời mời khác. Khi chấp nhận thành công, suất giữ chuyển thành chỗ của lần đăng ký thành công. Khi lời mời hết hạn hoặc bị hủy, ràng buộc giữ suất được chấm dứt đúng một lần.

Với lớp không cho vượt sĩ số:

```text
số đăng ký chiếm chỗ + số suất giữ còn hiệu lực ≤ giới hạn sĩ số
```

Số đăng ký chiếm chỗ phải được định nghĩa theo trạng thái học vụ của cơ sở. Không tự tính mọi bản ghi “đã tạo” là đã có chỗ; cũng không bỏ qua một đăng ký đã xác nhận chỉ vì học phí chưa đến hạn nộp.

## 5. “Hết hiệu lực” khác với “đã chạy tác vụ thu hồi”

Một tiến trình kiểm tra có thể chạy lúc 10:30:05 trong khi lời mời hết hạn lúc 10:30:00. Năm giây chậm đó không làm lời mời có hiệu lực thêm năm giây.

Cần phân biệt:

- **Thời điểm hết hiệu lực:** mốc đã công bố cho lời mời.
- **Thời điểm xử lý:** lúc hệ thống ghi nhận trạng thái và thực hiện giải phóng suất.
- **Thời điểm thông báo:** lúc kênh thông báo thực sự gửi hoặc người học nhìn thấy thông tin.

EDU-SEN dùng thời gian của hệ thống để quyết định, không dùng đồng hồ máy sinh viên. Với quy ước tại mục 3:

```text
Có thể chấp nhận khi: issuedAt ≤ thời điểm quyết định < expiresAt
Không thể chấp nhận khi: thời điểm quyết định ≥ expiresAt
```

Việc nhấn nút lúc 10:29:59 không tự bảo đảm thành công nếu yêu cầu chỉ được xử lý quyết định lúc 10:30:00. Quy tắc này phải được công bố, cùng cách giải quyết sự cố. Một cơ sở có thể chọn căn cứ tiếp nhận yêu cầu khác, nhưng phải đặc tả rõ mốc, nguồn thời gian và cách chống ghi nhận hai kết quả.

Thông báo ghi “30 phút” nhưng không chỉ rõ giờ hết hạn thực tế dễ gây tranh chấp, nhất là khi lời mời bị rút ngắn bởi giờ đóng đăng ký. Giao diện nên hiển thị mốc tuyệt đối và múi giờ; đồng hồ đếm ngược chỉ là hỗ trợ.

## 6. Luồng nghiệp vụ chuẩn

```mermaid
flowchart TD
    A["Phát hiện lời mời đã đến hạn"] --> B{"Kiểm tra lại trạng thái hiện tại"}
    B -->|"Đã có kết quả cuối"| C["Giữ nguyên kết quả, không trả suất lần nữa"]
    B -->|"Còn ghi hiệu lực và đã đến hạn"| D["Chốt hết hạn và chấm dứt quyền giữ suất một lần"]
    D --> E{"Lớp còn mở, trước giờ đóng và còn sức chứa?"}
    E -->|"Không"| F["Dừng mời bù và lưu lý do"]
    E -->|"Có"| G["Lấy ứng viên kế tiếp theo thứ tự có hiệu lực"]
    G --> H{"Kết quả kiểm tra học vụ"}
    H -->|"Không đạt hoặc cần xác minh"| I["Lưu căn cứ và xử lý trạng thái theo chính sách"]
    I --> G
    H -->|"Lỗi dữ liệu chung"| J["Tạm dừng xét, không kết luận sinh viên không đạt"]
    H -->|"Đạt"| K{"Giữ được suất khi phân xử đồng thời?"}
    K -->|"Không"| E
    K -->|"Có"| L["Phát hành lời mời mới với mã và hạn riêng"]
    L --> M["Gửi thông báo, theo dõi phản hồi và xét lại điều kiện khi nhận"]
```

Nếu không còn ứng viên trong tập có hiệu lực, luồng dừng và ghi nhận hàng chờ chưa có người có thể mời, không lặp xét vô hạn. Sơ đồ thể hiện kết quả nghiệp vụ; việc kiểm tra sức chứa và ghi quyền giữ suất phải được phân xử như một quyết định thống nhất, không phải hai thao tác rời mà người học có thể chen vào.

### Bước 1: Xác định lời mời đến hạn

Hệ thống chọn các lời mời còn được ghi là có hiệu lực nhưng có thời điểm hết hạn không muộn hơn thời điểm xét. Việc chọn không có nghĩa là đã thu hồi thành công: trạng thái có thể thay đổi ngay sau đó do một yêu cầu nhận suất đang xử lý.

Đối với từng lời mời, phải kiểm tra lại mã lời mời, lớp học phần, mục chờ, trạng thái hiện tại và phiên bản dữ liệu trước khi kết luận.

### Bước 2: Phân xử với thao tác đồng thời

Hết hạn và chấp nhận là hai hành động cạnh tranh trên cùng một quyền nhận chỗ. Chỉ một kết quả cuối cùng được phép thắng.

- Nếu đã chấp nhận hợp lệ, không được đổi thành hết hạn.
- Nếu đã hết hiệu lực, không được nhận suất qua đường dẫn cũ.
- Nếu đã từ chối hoặc bị hủy, xử lý hết hạn không được trả suất thêm lần nữa.
- Chạy lại cùng một yêu cầu xử lý không được tạo thêm một lần giải phóng suất.

Đây là yêu cầu nghiệp vụ về tính duy nhất của kết quả. Giải pháp kỹ thuật có thể khác nhau, nhưng không được để hai kết quả cùng tồn tại rồi mong người vận hành sửa sĩ số sau.

### Bước 3: Chốt hết hạn và trả quyền giữ suất

Khi đủ điều kiện, ghi đồng thời về mặt nghiệp vụ:

1. Lời mời chuyển sang HẾT_HẠN.
2. Mục chờ chuyển sang HẾT_HẠN theo EDU-SEN/WL/2027.1.
3. Quyền giữ suất được chấm dứt đúng một lần.
4. Lưu thời điểm hết hiệu lực, thời điểm xử lý, chính sách và mã lý do.
5. Tạo yêu cầu xét bù cho lớp học phần nếu lớp vẫn nhận đăng ký.

Không cần đợi email “lời mời đã hết hạn” gửi thành công mới trả suất. Ngược lại, gửi email thành công không chứng minh rằng thao tác thu hồi đã hoàn tất.

### Bước 4: Xét lại lớp trước khi mời tiếp

Một suất vừa được giải phóng không luôn dẫn đến lời mời mới. Cần kiểm tra:

- Lớp học phần còn được mở và còn nhận đăng ký hay không.
- Đợt nhận chỗ đã đóng hay chưa.
- Sĩ số hiện tại, suất giữ còn hiệu lực và giới hạn đang được phê duyệt.
- Suất có thuộc nhóm được giữ riêng hoặc nhóm ưu tiên cụ thể hay không.
- Có quyết định tạm dừng danh sách chờ hoặc thay đổi cấu trúc lớp hay không.

Nếu giảm sĩ số khiến lớp không còn sức chứa thì ghi nhận “không mời bù do thiếu sức chứa”, không tạo lời mời chỉ để cân bằng số suất đã trả.

### Bước 5: Chọn ứng viên hợp lệ tiếp theo

Không lấy dòng kế tiếp trên giao diện như một chân lý. Hệ thống phải xét hàng đang có hiệu lực theo chính sách, chọn đúng nhóm ưu tiên và kiểm tra lại điều kiện của từng ứng viên ở thời điểm mời.

Nếu ứng viên bị bỏ qua, cần lưu lý do và cách xử lý trạng thái. Khi gặp dữ liệu chưa xác định, không tùy ý coi là đạt hoặc không đạt.

### Bước 6: Giữ suất và phát hành lời mời mới

Việc chọn ứng viên và giữ suất phải bảo đảm hai tiến trình không cùng trao suất cuối. Lời mời mới có mã riêng, thời điểm phát hành riêng, hạn riêng và ảnh chụp căn cứ xét riêng.

Chỉ thông báo sau khi lời mời cùng quyền giữ suất đã được ghi nhận thành công. Nếu gửi thông báo lỗi, thử lại việc gửi với cùng lời mời; không tạo một lời mời mới mỗi lần thử.

### Bước 7: Nhận suất hoặc tiếp tục vòng đời

Người được mời có thể chấp nhận, từ chối hoặc để lời mời hết hạn. Khi chấp nhận, điều kiện học vụ cần được kiểm tra lại theo chính sách, vì dữ liệu có thể đã thay đổi sau khi phát hành lời mời.

Nhận suất thành công phải tạo hoặc xác nhận đúng lần đăng ký. Nếu việc xác nhận thất bại, không hiển thị “đã có chỗ” khi thực tế chỉ có một lời mời đang giữ suất.

## 7. Điều kiện chọn người tiếp theo trong đào tạo

### 7.1. Xét theo chương trình áp dụng cho khóa

CSDL201 có thể yêu cầu đã đạt NHAP101 trong CT-CNTT-K25-v2 nhưng yêu cầu thêm TOAN102 trong CT-CNTT-K26-v1. Không được lấy chương trình mới nhất rồi áp dụng cho mọi sinh viên.

Căn cứ xét gồm cơ sở đào tạo, khóa, ngành/chuyên ngành, phiên bản chương trình được áp dụng, học phần tương đương và quyết định chuyển tiếp nếu có. Phiên bản chính sách danh sách chờ không thay thế phiên bản chương trình.

### 7.2. Tiên quyết, công nhận tín chỉ và điểm đang thay đổi

| Tình huống | Cách xử lý trong tình huống EDU-SEN |
|---|---|
| Đã đạt học phần tiên quyết theo chương trình áp dụng | Có thể qua bước tiên quyết nếu dữ liệu đã chính thức |
| Có quyết định công nhận tín chỉ tương đương đã có hiệu lực | Dùng quyết định và phạm vi tương đương hợp lệ để xét |
| Mới nộp hồ sơ công nhận tín chỉ | Chưa xem là đã đạt; đưa vào CẦN_XÁC_MINH, không giữ suất trong khi chờ |
| Đang phúc khảo điểm tiên quyết | Dùng kết quả chính thức hiện hành; đơn phúc khảo chưa tự thay điểm |
| Kết quả phúc khảo chính thức cập nhật trước khi mời hoặc nhận suất | Xét lại từ dữ liệu mới và lưu căn cứ quyết định |
| Đăng ký học lại học phần đã từng học | Áp dụng điều kiện học lại, giới hạn lượt hoặc điều kiện cải thiện điểm của đúng chính sách |

Trong ví dụ này, mục CẦN_XÁC_MINH tạm rời tập ứng viên để lớp tiếp tục xét người sau. Khi có dữ liệu chính thức, mục đó được đánh giá lại và chỉ quay về ĐANG_CHỜ nếu vẫn còn cửa sổ, giữ khóa xếp hạng ban đầu theo EDU-SEN/WL/2027.1. Điều đó không cho phép lấy lại suất đã mời hợp lệ cho người khác.

Cần phân biệt “dữ liệu chính thức xác nhận không đạt” với “dịch vụ học vụ không trả được dữ liệu”. Nếu không thể xác minh đáng tin cậy, hệ thống không được bịa lý do “thiếu tiên quyết”.

### 7.3. Trùng lịch và giới hạn tín chỉ

Phải so lịch lớp học phần đang xét với các đăng ký chiếm lịch của sinh viên trong cùng kỳ. Nếu cơ sở tính cả lịch của các lời mời đang giữ suất vào xung đột, quy tắc ấy phải được nêu riêng. Lịch thi chỉ được đưa vào điều kiện chặn đăng ký nếu quy chế quy định và dữ liệu lịch thi đã có hiệu lực.

EDU-SEN trong tình huống này chặn khi trùng lịch học với một lần đăng ký đã xác nhận. Nếu sinh viên vừa được nhận vào lớp khác, người đó có thể không còn đủ điều kiện khi tới lượt danh sách chờ.

Tương tự, số tín chỉ phải dựa trên những trạng thái đăng ký được chính sách tính vào tải học tập. Không cộng mọi mục chờ vào tổng tín chỉ như thể sinh viên đã học tất cả.

### 7.4. Tình trạng học vụ và học phí

Tạm dừng học, thôi học, hạn chế đăng ký hoặc chặn tài chính chỉ được dùng khi có căn cứ đang có hiệu lực và nằm trong chính sách áp dụng. Không suy rằng “còn nợ học phí” luôn dẫn tới cấm nhận suất ở mọi cơ sở.

Chấp nhận lời mời không tự đồng nghĩa đã thanh toán học phí. Nếu cơ sở có bước nộp tiền để hoàn tất đăng ký, cần mô hình hóa thêm thời hạn và trạng thái chiếm chỗ của bước đó, thay vì kéo dài ngầm thời hạn lời mời.

## 8. Thứ tự hàng chờ và cách xử lý người không đủ điều kiện

EDU-SEN/WL/2027.1 dùng khóa xếp hạng có thể giải thích được:

```text
1. Thứ hạng nhóm ưu tiên hợp lệ
2. Thời điểm vào danh sách chờ được hệ thống ghi nhận
3. Mã mục chờ để phá hòa
```

Nhóm ưu tiên phải có căn cứ đã phê duyệt, ví dụ nhóm cần học để hoàn thành lộ trình tốt nghiệp trong kỳ theo quy định minh họa của trường. Không cho người vận hành tự đánh dấu “ưu tiên” chỉ vì sinh viên gọi điện nhiều lần.

Khi xét ứng viên:

| Kết quả kiểm tra | Hành động | Có tiếp tục xét người sau? |
|---|---|---|
| Đủ điều kiện | Cố gắng giữ suất và phát hành lời mời | Chỉ xét tiếp nếu còn suất |
| Không đạt có căn cứ chính thức | Chuyển KHÔNG_ĐỦ_ĐIỀU_KIỆN, lưu lý do | Có |
| Hồ sơ chưa có quyết định chính thức | Chuyển CẦN_XÁC_MINH theo chính sách ví dụ | Có |
| Không đọc được dữ liệu điều kiện do sự cố chung | Tạm dừng phát hành lời mời mới của lớp, giữ thứ tự và báo vận hành | Không tự bỏ qua hàng loạt |
| Mục chờ đã rút hoặc đã có kết quả cuối | Loại khỏi tập xét | Có |

Việc báo lỗi chung rồi tự chuyển tất cả sinh viên thành “không đủ điều kiện” sẽ tạo hàng chờ sai và có thể làm mất quyền lợi. Trạng thái tạm dừng do lỗi vận hành không phải một lỗi học vụ của sinh viên.

“Đứng đầu hàng” vì thế chỉ có nghĩa là được xét trước trong tập có hiệu lực. Nó không bảo đảm có chỗ khi điều kiện không còn đạt hoặc đợt đăng ký đã đóng.

## 9. Bảng quyết định cho các điểm tranh chấp

| Tình huống | Kết quả cần bảo đảm |
|---|---|
| Yêu cầu nhận suất được quyết định trước hạn, điều kiện đạt | Chấp nhận; chuyển giữ suất thành đăng ký; tác vụ hết hạn đến sau không thay đổi kết quả |
| Yêu cầu được quyết định đúng mốc hết hạn | Không chấp nhận theo quy ước của ví dụ; thu hồi quyền giữ suất đúng một lần |
| Yêu cầu hết hạn được gửi lặp | Trạng thái cuối không đổi; không tăng số suất trống thêm |
| Hai lời mời cùng hết hạn | Mỗi quyền giữ suất được trả một lần; tổng lời mời bù không vượt sức chứa thực tế |
| Hai tiến trình cùng thấy suất cuối | Chỉ một tiến trình được giữ suất; tiến trình còn lại đọc lại sức chứa và hàng chờ |
| Hai tiến trình cùng chọn một sinh viên | Chỉ một lời mời còn hiệu lực cho cùng mục chờ; không tạo hai quyền nhận chỗ |
| Sinh viên dùng đường dẫn lời mời cũ sau khi đã được mời lại | Đường dẫn cũ vẫn không hợp lệ; không chuyển sang chấp nhận lời mời mới ngầm |
| Đóng đợt đăng ký đúng khi trả suất | Không mời mới tại hoặc sau giờ đóng; suất có thể để trống |
| Giảm sĩ số hoặc hủy lớp | Áp dụng quyết định riêng; không ghi thành “sinh viên để hết hạn” |
| Gửi email thất bại sau khi đã phát hành lời mời | Giữ cùng mã và hạn; xử lý thông báo theo chính sách sự cố |
| Lời mời mới được tạo nhưng thông báo hết hạn cũ gửi chậm | Thông báo phải ghi mã/lớp và thời điểm để người học không nhầm hai lời mời |

Để đạt các kết quả trên, hồ sơ yêu cầu nên nêu tính bất biến và kết quả quan sát được, không chỉ ghi “có tác vụ chạy mỗi phút”. Tần suất chạy là vấn đề vận hành; nó không thay thế quy tắc quyền nhận suất.

## 10. Sản phẩm mẫu: trả suất cuối rồi mời đúng người

Lúc 09:00 ngày 20/08/2027, lớp CSDL201-01 có 39 đăng ký chiếm chỗ và một lời mời O-101 đang giữ suất thứ 40 cho sinh viên An. O-101 hết hạn lúc 09:30.

Các mục còn lại có cùng nhóm ưu tiên, theo đúng thứ tự:

| Mục chờ | Sinh viên | Chương trình áp dụng | Dữ liệu tại 09:30 |
|---|---|---|---|
| W-102 | Bình | CT-CNTT-K25-v2 | Đủ tiên quyết nhưng đã có đăng ký lớp khác trùng lịch học |
| W-103 | Chi | CT-CNTT-K26-v1 | Mới nộp hồ sơ công nhận TOAN102; chưa có quyết định |
| W-104 | Dũng | CT-CNTT-K26-v1 | Đã đạt các tiên quyết theo chương trình này; không trùng lịch; còn tải tín chỉ |
| W-105 | Hà | CT-CNTT-K25-v2 | Đủ điều kiện nhưng đứng sau Dũng |

Diễn biến:

1. Tại 09:30, O-101 hết hiệu lực. An chưa có yêu cầu chấp nhận thành công.
2. Tác vụ xử lý lúc 09:30:03 chốt O-101 thành HẾT_HẠN, chấm dứt một quyền giữ suất. Kết quả là 39 đăng ký, không còn giữ suất cho An.
3. Bình không đạt điều kiện lịch học tại thời điểm xét. W-102 chuyển KHÔNG_ĐỦ_ĐIỀU_KIỆN với căn cứ xung đột.
4. W-103 của Chi chuyển CẦN_XÁC_MINH. Hồ sơ đang chờ công nhận không được coi như tín chỉ đã được công nhận.
5. Dũng là người tiếp theo đủ điều kiện. Phát hành O-104 lúc 09:30:04, hết hạn lúc 10:00:04 và giữ một suất.
6. Lớp trở lại 39 đăng ký cộng một suất giữ. Hà chưa được mời vì không còn suất.
7. Dũng chấp nhận hợp lệ lúc 09:45. Sau khi kiểm tra lại điều kiện, O-104 thành ĐÃ_CHẤP_NHẬN; số đăng ký chiếm chỗ là 40, không còn suất giữ.

Nếu lúc 09:31 Chi có quyết định công nhận tín chỉ, W-103 có thể quay lại hàng theo chính sách ví dụ. Chi không được lấy suất đang giữ hợp lệ cho Dũng. Nếu O-104 sau đó hết hạn hoặc Dũng từ chối, lần xét mới mới dùng tập ứng viên và dữ liệu mới.

Nếu An nộp một yêu cầu chờ mới lúc 09:40, phải tạo mục mới, không sửa W-101 để giả như An chưa từng bỏ lỡ lời mời. Mục mới không mặc nhiên đứng trước Hà.

### Hồ sơ kết quả đầu-cuối

Bộ phận học vụ có thể nghiệm thu kết quả bằng bảng sau. Mọi dòng cùng tham chiếu cơ sở EDU-SEN, kỳ 1 năm học 2027–2028 và EDU-SEN/WL/2027.1; chương trình của từng sinh viên giữ đúng như dữ kiện đầu vào.

| Đối tượng | Kết quả được ghi nhận | Căn cứ và liên kết bắt buộc |
|---|---|---|
| O-101 và W-101 của An | HẾT_HẠN; quyền giữ suất đã kết thúc đúng một lần | Hết hiệu lực 09:30, xử lý 09:30:03; không có chấp nhận thành công; liên kết yêu cầu xét bù CSDL201-01 |
| W-102 của Bình | KHÔNG_ĐỦ_ĐIỀU_KIỆN tại lần xét này | Tham chiếu đăng ký đã xác nhận gây trùng lịch; CT-CNTT-K25-v2; không phát hành lời mời |
| W-103 của Chi | CẦN_XÁC_MINH, không giữ suất | Hồ sơ công nhận TOAN102 chưa có quyết định; CT-CNTT-K26-v1; giữ khóa xếp hạng để đánh giá lại khi có kết quả |
| W-104 và O-104 của Dũng | ĐƯỢC_MỜI tại 09:30:04; ĐÃ_NHẬN_SUẤT / ĐÃ_CHẤP_NHẬN tại 09:45 | Đủ điều kiện theo CT-CNTT-K26-v1 tại hai lần kiểm tra; hạn 10:00:04; liên kết đúng lần đăng ký CSDL201-01 được xác nhận |
| W-105 của Hà | ĐANG_CHỜ tại thời điểm Dũng được mời | Đứng sau Dũng; không còn suất để phát hành thêm lời mời |
| Sức chứa CSDL201-01 | Sau thu hồi: 39 đăng ký + 0 giữ; sau mời: 39 + 1; sau nhận: 40 + 0 | Cả ba mốc không vượt giới hạn 40; email gửi thành công hay thất bại không sửa các tổng này |

**Ba lựa chọn thiết kế và lý do:**

1. Tách trạng thái lời mời, mục chờ và lần đăng ký để chứng minh An chỉ mất quyền của O-101, còn Dũng mới là người có đăng ký được xác nhận. Cách này tránh tạo lần thi hoặc xóa lịch sử học lại khi thu hồi lời mời.
2. Lưu riêng căn cứ trùng lịch của Bình và hồ sơ chưa có quyết định của Chi để việc bỏ qua có thể giải thích được. Gộp cả hai thành “rớt tiên quyết” sẽ làm sai quyền được xét lại của Chi.
3. Chốt quyền giữ suất trước khi thông báo, và không lấy lại suất từ Dũng khi Chi có quyết định sau đó, để bảo vệ kết quả đã trao hợp lệ. Gửi lại email chỉ dùng O-104 với hạn cũ, không khởi động lại 30 phút.

**Nhánh ngoại lệ có thể nghiệm thu:** Given O-104 đang giữ hợp lệ suất cuối, When quyết định công nhận của Chi có hiệu lực lúc 09:31, Then W-103 được đánh giá lại theo chương trình và thứ tự ban đầu nếu cửa sổ còn mở, nhưng không thu hồi O-104. Nếu O-104 hết hạn lúc 10:00:04 và Dũng chưa nhận, lần xét tiếp theo dùng dữ liệu chính thức mới của Chi cùng sức chứa hiện tại; không bảo đảm trước kết quả chỉ dựa vào thứ hạng cũ.

## 11. Thông tin cần lưu để giải thích quyết định

| Nhóm dữ liệu | Thông tin tối thiểu có ích |
|---|---|
| Định danh | Cơ sở, kỳ học, học phần, lớp học phần, mã mục chờ, mã lời mời, sinh viên |
| Thời gian | Vào hàng, phát hành, hết hiệu lực, tiếp nhận yêu cầu nếu có, quyết định và xử lý thực tế |
| Chính sách | Phiên bản danh sách chờ, phiên bản quy chế học vụ liên quan, chương trình áp dụng cho sinh viên |
| Sức chứa | Giới hạn và phiên bản cấu hình; số chỗ chiếm dụng/giữ tại quyết định; quyền giữ suất đã kết thúc |
| Xếp hạng | Nhóm ưu tiên, căn cứ ưu tiên, khóa phá hòa và thứ tự xét |
| Điều kiện | Kết quả tiên quyết, lịch học, tải tín chỉ, hạn chế học vụ; tham chiếu quyết định công nhận hoặc phúc khảo nếu có |
| Chuyển trạng thái | Trạng thái trước/sau, mã lý do, tác nhân, mã yêu cầu và liên kết với thao tác tạo lời mời bù |
| Thông báo | Kênh, mốc gửi, kết quả và số lần thử; không nhầm với kết quả học vụ |
| Ngoại lệ | Người phê duyệt, căn cứ, phạm vi và hành động khắc phục |

Lưu đủ căn cứ không có nghĩa sao chép toàn bộ hồ sơ sinh viên vào nhật ký. Chỉ lưu dữ liệu hoặc tham chiếu cần thiết, phân quyền người xem và tránh công khai danh tính, điểm hay khoản nợ của người đứng trước trong hàng chờ.

Một thông báo tốt cho sinh viên có thể là:

> Lời mời O-101 nhận chỗ lớp CSDL201-01 đã hết hạn lúc 09:30 ngày 20/08/2027, giờ Việt Nam. Bạn chưa được đăng ký vào lớp từ lời mời này. Nếu đợt còn mở, bạn có thể gửi yêu cầu chờ mới; thứ tự được xác định lại theo chính sách EDU-SEN/WL/2027.1.

Không nên thông báo “Bạn đã mất suất cho Dũng” hoặc tiết lộ lý do học vụ của Bình và Chi.

## 12. Sự cố và quyền can thiệp

### 12.1. Tác vụ hết hạn bị chậm hoặc ngừng

Lời mời vẫn mất hiệu lực theo mốc công bố; phía nhận suất phải tự kiểm tra hạn. Khi phục hồi, xử lý các lời mời quá hạn theo trạng thái thực tế và chỉ mời bù nếu cửa sổ còn mở.

Không chuyển thời điểm xử lý muộn thành thời điểm hết hạn mới. Cần theo dõi độ trễ để tránh suất bị treo quá lâu, làm sinh viên phía sau mất cơ hội đăng ký.

### 12.2. Thông báo không đến được sinh viên

Trong chính sách ví dụ, lỗi thông báo không tự gia hạn. Bộ phận hỗ trợ kiểm tra lịch sử phát hành, lỗi kênh gửi và khả năng xem lời mời trong cổng học vụ. Nếu cơ sở quyết định khắc phục, phải có phê duyệt phù hợp.

Không “khôi phục” O-101 sau khi suất đã được trao hợp lệ cho người khác. Khắc phục có thể là một quyết định khác về thứ tự hoặc bố trí học tập, nhưng không được âm thầm làm vượt sĩ số hay xóa lịch sử.

### 12.3. Chính sách thay đổi hoặc dữ liệu học vụ được sửa

Kết quả trước đó được xem xét dựa trên dữ liệu và chính sách có hiệu lực khi quyết định. Cập nhật điểm hay công nhận tín chỉ sau đó không tự làm mọi lời mời tiếp theo trở thành sai.

Nếu có sai sót dữ liệu của cơ sở, cần quy trình xem xét riêng: xác định ai bị ảnh hưởng, quyết định có hồi tố hay không, quyền lợi nào được khôi phục và ai phê duyệt. Không để một tác vụ kỹ thuật tự viết lại quá khứ.

### 12.4. Đóng kỳ đăng ký khi còn hàng chờ

Khi tới giờ đóng, ngừng phát hành lời mời mới. Các mục còn lại chuyển trạng thái theo chính sách đóng đợt; không giả định chúng tự được chuyển sang kỳ học sau. Kỳ sau có lớp học phần, lịch, chỉ tiêu và điều kiện áp dụng khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lời mời hết hạn 10:00 nhưng cho nhận đến khi tác vụ chạy 10:02 | Nhầm thời điểm xử lý với hiệu lực, gây mất quyền của người chờ sau | Sai: “chưa bị thu hồi nên còn nhận được” → Đúng: kiểm tra thời điểm quyết định so với expiresAt; ghi riêng độ trễ xử lý |
| Mỗi lần nhận lại yêu cầu hết hạn đều cộng một chỗ trống | Không đối chiếu quyền giữ suất đã kết thúc, tạo suất ảo và vượt sĩ số | Sai: cộng bộ đếm theo số lần chạy → Đúng: một mã lời mời chỉ kết thúc một quyền giữ; lần lặp trả kết quả đã có |
| Trả một suất thì luôn mời đúng một người | Bỏ qua giảm sĩ số, tạm dừng lớp hoặc đóng đợt | Sai: số mời bù bằng số hết hạn → Đúng: đọc sức chứa được phép hiện tại và cửa sổ nhận chỗ trước mỗi quyết định mời |
| Chọn dòng kế tiếp rồi dùng chương trình mới nhất cho tất cả | Bỏ qua điều kiện theo cơ sở, khóa và phiên bản, có thể loại sai K25 | Sai: mọi CSDL201 đều cần TOAN102 → Đúng: xác định CT-CNTT-K25-v2 hoặc CT-CNTT-K26-v1 áp dụng trước khi xét |
| Xem hồ sơ công nhận đang chờ hoặc đơn phúc khảo là đã đạt | Nhầm đề nghị với kết quả học vụ chính thức, mời người chưa đủ căn cứ | Sai: nộp đơn là qua tiên quyết → Đúng: dùng kết quả chính thức hiện hành; ghi CẦN_XÁC_MINH khi thuộc trường hợp chính sách cho phép |
| Lỗi gửi email dẫn đến tạo lại lời mời hoặc kéo dài hạn | Đồng nhất thông báo với quyền nhận suất, gây bất công cho hàng chờ | Sai: thử gửi lần hai tạo O mới → Đúng: gửi lại cùng mã/hạn, ghi lỗi kênh riêng và đưa khắc phục qua phê duyệt |
| Hai người cùng thấy một chỗ trống đều được mời | Chọn ứng viên và chiếm chỗ không được phân xử thống nhất | Sai: chỉ kiểm tra số chỗ trước lúc gửi → Đúng: chỉ phát hành khi đã giành được quyền giữ suất; bên còn lại đọc lại sức chứa và hàng chờ |

## Checklist nghiệm thu / rà soát

Các tiêu chí sau kiểm tra đúng luồng của bài; không thay thế việc thẩm định quy chế thật của cơ sở đào tạo.

- [ ] **Biên thời gian:** kiểm thử lời mời hết hạn 10:00:00; quyết định lúc 09:59:59 có thể thành công khi đủ điều kiện, tại 10:00:00 bị từ chối theo quy ước.
- [ ] **Chạy chậm:** xác nhận thu hồi ghi lúc 10:02 không làm yêu cầu quyết định lúc 10:01 hợp lệ.
- [ ] **Nhận trước hạn:** chứng minh lời mời đã chấp nhận không bị tác vụ hết hạn đổi trạng thái hoặc trả thêm suất.
- [ ] **Xử lý lặp:** gửi lặp cùng yêu cầu hết hạn và xác nhận chỉ một lần chấm dứt quyền giữ suất.
- [ ] **Suất cuối:** cho hai yêu cầu xét bù cạnh tranh và xác nhận không tạo hơn một suất giữ khi chỉ còn một chỗ.
- [ ] **Đúng đối tượng:** kiểm tra hết hạn không tạo lần đăng ký thành công, không tạo lần thi và không xóa lần học trước.
- [ ] **Đúng chương trình:** đối chiếu K25/K26 với cơ sở, chương trình và phiên bản chính sách áp dụng; không áp tiên quyết K26 cho K25.
- [ ] **Công nhận/phúc khảo:** kiểm chứng hồ sơ chờ quyết định không được dùng như kết quả chính thức; cập nhật chính thức được xét lại tại bước phù hợp.
- [ ] **Đúng thứ tự:** kiểm tra người bị bỏ qua có căn cứ; ứng viên đủ điều kiện đầu tiên được xét trước người sau trong cùng chính sách.
- [ ] **Lỗi dữ liệu:** mô phỏng lỗi đọc dữ liệu học vụ chung và xác nhận tạm dừng xét, không gán hàng loạt sinh viên là không đạt.
- [ ] **Giờ đóng:** tính hạn lời mời phát hành 16:50 là 17:00 và xác nhận không mời bù tại 17:00.
- [ ] **Lỗi thông báo:** thử gửi lại và đối chiếu mã/hạn không đổi; kết quả gửi được lưu riêng với kết quả giữ suất.
- [ ] **Sĩ số giảm:** kiểm tra trường hợp trả suất nhưng không mời bù do sức chứa hiện tại không cho phép.
- [ ] **Truy vết:** dùng hồ sơ để giải thích thời hạn, thứ tự xét và chính sách mà không suy từ email hoặc lộ hồ sơ người khác.
- [ ] **Khôi phục vận hành:** đối chiếu số đăng ký và suất giữ với quyền còn hiệu lực, không có lời mời mới thiếu suất bảo đảm.

## Bài thực hành

Các bài dưới đây độc lập; chỉ dùng chính sách EDU-SEN/WL/2027.1, không cộng dồn số đăng ký hoặc sự kiện giữa các bài. Mọi thời điểm cùng ngày 20/08/2027, múi giờ Asia/Ho_Chi_Minh; mỗi lớp đang mở có giới hạn 40 chỗ trừ thay đổi được nêu rõ.

### Bài 1 — Tính hạn và phân biệt thời điểm

Lớp CSDL201-01 có 39 đăng ký chiếm chỗ và một lời mời O-301 phát hành lúc 16:50:00, chưa được chấp nhận hay từ chối. Sinh viên bấm nhận lúc 16:59:59 nhưng yêu cầu chỉ được quyết định lúc 17:00:00; tác vụ hết hạn ghi kết quả lúc 17:00:05. Không thay đổi sĩ số hay học vụ.

Yêu cầu: lập bảng gồm hạn lời mời, kết quả yêu cầu nhận, trạng thái O-301 sau xử lý, tổng đăng ký/suất giữ và việc có được mời bù không. Giải thích căn cứ cho mỗi kết quả.

### Bài 2 — Hai yêu cầu xét bù tranh suất cuối

Lúc 10:00:00 lớp có 39 đăng ký và một quyền giữ của O-401 vừa hết hạn. O-401 được xử lý lúc 10:00:01, sau đó yêu cầu hết hạn gửi lặp lúc 10:00:02. Hai yêu cầu xét bù P và Q cùng thấy ứng viên đầu A, người sau B; cả hai đủ điều kiện, cùng nhóm ưu tiên, A vào hàng trước B. Giả sử P được phân xử giữ thành công suất cho A và phát hành O-402 lúc 10:00:02; không có sự kiện khác.

Yêu cầu: lập bảng kết quả cho O-401, lần lặp, P, Q và B; tính hạn O-402, số đăng ký và số giữ suất sau cùng. Nêu dữ liệu Q phải đọc lại và điều bất biến cần nghiệm thu.

### Bài 3 — Hết hạn ngay trước khi đóng đợt

Giữ nguyên EDU-SEN/WL/2027.1 và giới hạn 40 chỗ. Xét độc lập với ví dụ ở mục 10:

- Lúc 16:29:59, lớp có 38 đăng ký thành công và hai suất giữ cho O-201, O-202.
- O-201 hết hạn lúc 16:30:00; yêu cầu chấp nhận chỉ được quyết định lúc 16:30:00.
- O-202 được chấp nhận hợp lệ lúc 16:29:59.
- Tác vụ xử lý O-201 lúc 16:30:02 rồi bị gửi lặp lúc 16:30:03.
- Còn hai ứng viên X và Y theo đúng thứ tự. X đủ điều kiện; Y cũng đủ điều kiện.
- Giả sử lời mời cho X được phát hành hợp lệ ngay lúc 16:30:02 sau khi trả suất; X chưa phản hồi trước thời điểm cuối bài yêu cầu xét.
- Không có thay đổi sĩ số, lịch hay quyết định học vụ khác.

Hãy xác định trạng thái của hai lời mời, số suất có thể mời bù, người được mời, hạn mới và cách xử lý lần gửi lặp. Nếu X không phản hồi đến hạn, lúc đó có được mời Y không?

### Bài 4 — Chọn người theo học vụ và lập hồ sơ quyết định

O-501 hết hạn lúc 11:00:00, được chốt hết hạn và kết thúc quyền giữ suất một lần lúc 11:00:01; lớp còn 39 đăng ký, không còn suất giữ, đang mở. Hàng chờ cùng nhóm ưu tiên theo thứ tự: M thuộc K25 đã đạt NHAP101 nhưng đang có một đăng ký đã xác nhận trùng lịch; N thuộc K26 đã đạt NHAP101 nhưng TOAN102 mới nộp hồ sơ công nhận; T thuộc K26 đã đạt NHAP101 và có kết quả chính thức TOAN102 là không đạt, đang phúc khảo; R thuộc K25 đã đạt NHAP101, không trùng lịch và được phép học lại CSDL201 theo chính sách áp dụng. Ngoài các vấn đề đã nêu, cả bốn không có hạn chế học vụ/tín chỉ khác. Dữ liệu đọc được bình thường. Lời mời hợp lệ tiếp theo có thể phát hành lúc 11:00:02. Sau đó N có quyết định công nhận có hiệu lực lúc 11:02, còn kết quả phúc khảo chính thức của T chỉ cập nhật đạt lúc 11:03.

Yêu cầu: tạo bảng quyết định cho bốn mục chờ, người được mời và hạn; liệt kê tối thiểu sáu trường hồ sơ truy vết. Giải thích hai cập nhật sau đó có lấy lại suất đã mời hay không, và soạn một thông báo ngắn cho người có lời mời O-501 hết hạn mà không lộ hồ sơ người khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Nội dung | Kết quả và lý do |
|---|---|
| Hạn | 17:00:00, vì sớm hơn 17:20:00 tính theo thời lượng thông thường |
| Yêu cầu nhận | Bị từ chối: thời điểm quyết định bằng expiresAt; giờ bấm nút không thay thế giờ quyết định |
| O-301 sau xử lý | HẾT_HẠN; chấm dứt một quyền giữ, lưu hết hiệu lực 17:00:00 và xử lý 17:00:05 riêng |
| Tổng cuối | 39 đăng ký + 0 giữ; không tạo lần đăng ký từ yêu cầu quá hạn |
| Mời bù | Không, vì đợt đóng lúc 17:00; một chỗ trống không phải quyền mở lại đăng ký |

### Bài 2

| Đối tượng | Kết quả và lý do |
|---|---|
| O-401 | HẾT_HẠN, chấm dứt đúng một quyền giữ; lớp về 39 đăng ký + 0 giữ trước khi P phát hành |
| Lần gửi lặp | Trả lại kết quả đã có; không chấm dứt thêm quyền giữ nào và không cộng thêm suất |
| P | Giữ được suất cho A và phát hành duy nhất O-402, hạn 10:30:02 vì chưa chạm giờ đóng |
| Q | Không phát hành thêm lời mời cho A hay B; đọc lại quyền giữ O-402, trạng thái mục của A, sức chứa/phiên bản giới hạn và tập hàng chờ có hiệu lực |
| B | Tiếp tục chờ; đứng sau A và không còn sức chứa để mời |

Tổng cuối là 39 đăng ký + 1 giữ. Bất biến cần chứng minh là tổng không vượt 40, cùng mục của A không có hai lời mời hiệu lực và O-401 chỉ trả quyền giữ một lần. Không sửa kết quả P chỉ vì Q từng nhìn thấy số chỗ cũ.

### Bài 3

- O-201 chuyển HẾT_HẠN; yêu cầu nhận suất tại đúng mốc bị từ chối. Việc xử lý chậm hai giây không đổi kết luận.
- O-202 thành ĐÃ_CHẤP_NHẬN do được nhận hợp lệ, làm số đăng ký thành 39.
- O-201 trả đúng một suất. Lần gửi lặp không tạo thêm chỗ trống.
- X được mời trước. Lời mời phát hành lúc 16:30:02 có hạn thực tế là 17:00:00, do sớm hơn 17:00:02.
- Sau khi mời X: 39 đăng ký và một suất giữ; Y tiếp tục chờ.
- Nếu X không phản hồi đến 17:00:00, lời mời hết hiệu lực nhưng đợt cũng đã đóng. Không mời Y trong đợt này, dù lớp còn một chỗ trống.

### Bài 4

| Mục | Kết quả tại 11:00:02 và lý do |
|---|---|
| M | KHÔNG_ĐỦ_ĐIỀU_KIỆN do trùng lịch học đã xác nhận; đủ NHAP101 không xóa xung đột lịch |
| N | CẦN_XÁC_MINH, không giữ suất; đơn công nhận chưa phải quyết định đã có hiệu lực |
| T | KHÔNG_ĐỦ_ĐIỀU_KIỆN theo kết quả TOAN102 chính thức hiện hành; đơn phúc khảo chưa thay điểm |
| R | ĐƯỢC_MỜI, lời mời mới phát hành 11:00:02, hạn 11:30:02; K25 chỉ yêu cầu NHAP101 và đề đã xác nhận điều kiện học lại |

Sau khi mời R, lớp có 39 đăng ký + 1 giữ. Sáu nhóm trường tối thiểu gồm: cơ sở/kỳ/lớp; mã mục/mã lời mời; phiên bản chính sách và chương trình; mốc hết hiệu lực/xử lý/phát hành; thứ tự và căn cứ ưu tiên; kết quả kiểm tra học vụ cùng tham chiếu nguồn. Nên lưu thêm tổng sức chứa, trạng thái trước/sau, mã yêu cầu và kết quả thông báo để giải thích tranh chấp.

N được đánh giá lại sau quyết định công nhận, có thể quay về ĐANG_CHỜ với khóa xếp hạng ban đầu nếu đủ mọi điều kiện và cửa sổ còn mở. T được đánh giá lại theo kết quả phúc khảo mới tại một bước phù hợp; đề không quy định tự khôi phục mục KHÔNG_ĐỦ_ĐIỀU_KIỆN hay giữ thứ tự như CẦN_XÁC_MINH, nên không tự hứa kết quả đó. Cả hai cập nhật không tước quyền đang giữ hợp lệ của R; nếu cần khắc phục sai sót phải có quyết định riêng.

Thông báo mẫu: “Lời mời O-501 nhận chỗ CSDL201-01 đã hết hạn lúc 11:00:00 ngày 20/08/2027, giờ Việt Nam. Lời mời này không tạo đăng ký thành công. Nếu đợt còn mở, bạn có thể gửi yêu cầu chờ mới theo EDU-SEN/WL/2027.1.” Thông báo dùng mốc hết hiệu lực đã công bố, không dùng 11:00:01 là thời điểm xử lý và không nêu danh tính hay điều kiện của M, N, T, R.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mục danh sách chờ, lời mời và lần đăng ký phải có trạng thái riêng?
2. Tác vụ hết hạn chạy muộn có kéo dài hiệu lực lời mời không? Mốc nào được dùng để phân xử trong EDU-SEN?
3. Một mục đứng đầu hàng có bảo đảm nhận suất trước mọi người không? Hãy chỉ ra hai điều kiện có thể khiến việc mời chưa diễn ra.
4. Điểm đang phúc khảo và tín chỉ đã có quyết định công nhận khác nhau thế nào khi xét tiên quyết?
5. Vì sao không thể lấy số email gửi thành công làm số suất đang giữ?
6. Khi chính sách đổi giữa đợt, cần căn cứ nào trước khi áp quy tắc mới cho lời mời đã phát hành?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mục chờ ghi vị trí/yêu cầu chờ, lời mời ghi quyền có hạn, lần đăng ký ghi kết quả học vụ. Tách riêng giúp hết hạn chỉ kết thúc đúng quyền, không biến thành xóa lần học cũ hay tạo lần thi.
2. Không. EDU-SEN dùng thời điểm quyết định của hệ thống và điều kiện issuedAt ≤ thời điểm quyết định < expiresAt. Thời điểm tác vụ ghi trạng thái được lưu riêng để đo độ trễ chứ không cấp thêm thời gian.
3. Không. Ứng viên có thể phát sinh trùng lịch hoặc không còn đạt tiên quyết theo chương trình áp dụng; lớp cũng có thể hết sức chứa hay đợt đã đóng. Thứ tự là quyền được xét trước trong tập có hiệu lực, không phải đăng ký đã hoàn tất.
4. Phúc khảo đang chờ chưa thay kết quả chính thức hiện hành; quyết định công nhận đã có hiệu lực có thể là căn cứ tương đương nếu đúng phạm vi/chương trình. Cả hai đều cần truy về dữ liệu chính thức, không dùng việc nộp đơn thay kết quả.
5. Email là kết quả kênh thông báo: một lời mời có thể gửi nhiều lần hoặc gửi lỗi trong khi vẫn giữ suất. Số giữ phải lấy từ quyền còn hiệu lực, gắn với mã lời mời và sức chứa của lớp.
6. Cần quyết định chuyển tiếp được phê duyệt, nêu phạm vi lời mời bị ảnh hưởng, mốc hiệu lực và cách thông báo/khắc phục. Không để chỉnh cấu hình hiện tại tự viết lại quyền đã công bố; lưu phiên bản dùng cho từng quyết định để giải trình.

</details>

## Ghi nhớ

Mục tiêu không phải lấp đầy mọi ghế bằng mọi giá, mà là phân bổ chỗ đúng quyền, đúng điều kiện, đúng thời hạn và giải thích được. Lời mời hết hiệu lực, quyền giữ suất kết thúc và người tiếp theo được mời là những kết quả liên quan nhưng phải kiểm chứng riêng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng **đối chiếu mô hình nghiệp vụ**, không phải căn cứ áp quy tắc của trường khác vào EDU-SEN. Thời lượng 30 phút, cách xếp hạng và xử lý trạng thái trong bài chỉ thuộc chính sách giả định EDU-SEN/WL/2027.1.

1. [UBC Okanagan — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
   Tra cứu luồng nhận/từ chối lời mời và xác nhận đăng ký; tài liệu cũng cho thấy cách xử lý danh sách chờ có thể khác theo đơn vị cung cấp học phần.
2. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
   Tra cứu thứ tự chờ, điều kiện chuyển sang enrollment và kiểm tra lịch/tải học tập; đối chiếu cơ chế tự chuyển khi cấu hình cho phép, khác với EDU-SEN bắt buộc chấp nhận lời mời.
3. [Fordham University, Academic Records — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
   Tra cứu việc mất lời mời sau thời hạn, mời người tiếp theo và tham gia lại danh sách; dùng để nhận diện các quyết định chính sách cần đặc tả, không sao chép thời hạn hay cách ưu tiên của Fordham.
