# Nghiệm thu trả chỗ và nhận chỗ xảy ra cùng thời điểm

> **Trọng tâm bài học:** Nghiệm thu quyền trả và nhận chỗ khi các yêu cầu cạnh tranh, bao gồm sức chứa, thứ tự chờ, hạn nhận và bằng chứng quyết định. **Nguyên tắc cốt lõi:** Chỉ quyết định đã có hiệu lực mới làm thay đổi quyền và số chỗ; hai thao tác độc lập có thể cùng thành công nhưng cùng một quyền không được vừa sử dụng vừa giải phóng.

## Mục tiêu học tập

- Phân biệt yêu cầu trả chỗ, chỗ thực sự được giải phóng, lời mời nhận chỗ và lần đăng ký thành công.
- Xác định các quy tắc sức chứa, quyền ưu tiên và thời hạn bắt buộc phải giữ khi xử lý đồng thời.
- Viết tiêu chí nghiệm thu bao phủ cạnh tranh suất cuối, xử lý lặp, hết hạn và thay đổi điều kiện học vụ.
- Đối chiếu bằng chứng từ quyết định nghiệp vụ thay vì chỉ nhìn thông báo hoặc thời gian trên giao diện.

## 1. Phạm vi

Trong quản lý đăng ký học phần, một sinh viên có thể trả chỗ đúng lúc sinh viên khác xác nhận nhận chỗ từ danh sách chờ. Hai yêu cầu hiển thị cùng một giây không chứng minh chúng thực sự có hiệu lực cùng lúc, cũng không cho phép hệ thống tùy ý chọn người thắng.

Bài học này tập trung vào cách phân tích và nghiệm thu kết quả nghiệp vụ của tình huống đó: chỗ nào được giải phóng, ai có quyền nhận, quyền nhận còn hiệu lực không, có vượt sĩ số không, thứ tự danh sách chờ có được giữ không và khi nào người học có thể tin vào kết quả.

Các quy tắc dưới đây là **chính sách giả định phục vụ học tập**, không phải quy định chung của mọi cơ sở đào tạo. Khi áp dụng thực tế, phải thay bằng quy định được phê duyệt của cơ sở đào tạo, có phiên bản và phạm vi áp dụng rõ ràng.

## 2. Nhận diện đúng đối tượng đang tranh chấp

| Đối tượng | Ý nghĩa trong tình huống |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình đào tạo, ví dụ Cơ sở dữ liệu, mã CSDL201 |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ học, ví dụ CSDL201-01 |
| Kỳ học | Phạm vi thời gian mở đăng ký và tổ chức lớp; không phải phiên bản chương trình |
| Chương trình áp dụng cho khóa | Căn cứ đối chiếu học phần, điều kiện tiên quyết, học lại, tương đương và công nhận tín chỉ cho từng nhóm sinh viên |
| Lần đăng ký | Hồ sơ cụ thể của một sinh viên với lớp học phần; có trạng thái và lịch sử thay đổi |
| Mục danh sách chờ | Nguyện vọng chờ vào một lớp học phần, với thứ tự và trạng thái riêng; chưa phải đăng ký thành công |
| Lời mời nhận chỗ | Quyền có thời hạn để một sinh viên xác nhận nhận chỗ theo chính sách |
| Lần thi | Một lần dự thi hoặc đánh giá; không phải lần đăng ký học và không tự động tạo hay giải phóng chỗ |

Sinh viên hủy một **lần đăng ký** đang giữ chỗ ở CSDL201-01 không có nghĩa mọi lần đăng ký của học phần CSDL201 đều bị hủy. Tương tự, từ chối lời mời ở lớp này không mặc nhiên xóa nguyện vọng ở lớp khác, trừ khi chính sách cơ sở quy định như vậy.

Khi trao đổi với phòng đào tạo, cần hỏi rõ “nhận chỗ” có nghĩa là:

1. Được chọn từ danh sách chờ và nhận một lời mời.
2. Có một chỗ được giữ tạm cho lời mời đó.
3. Xác nhận lời mời, vượt qua kiểm tra và trở thành người đã đăng ký.

Ba mốc này có thể khác nhau. Không được nghiệm thu một thông báo “đã được mời” như bằng chứng đăng ký thành công.

## 3. Hồ sơ chính sách dùng để nghiệm thu

### 3.1. Chính sách minh họa

Giả sử **cơ sở CS-HN của Trường Minh An** sử dụng chính sách **MA-DKHP-2027.1**, áp dụng cho đợt đăng ký kỳ HK1-2027. Toàn bộ ca minh họa trong bài dùng phạm vi cơ sở này. Hồ sơ chính sách được chốt cho đợt này; một sửa đổi mới chỉ áp dụng khi có quyết định chuyển tiếp nêu rõ phạm vi. Không suy rộng chính sách sang cơ sở khác của trường.

| Nội dung | Quy định của tình huống minh họa |
|---|---|
| Lớp được xét | CSDL201-01, kỳ HK1-2027, sức chứa 30 chỗ |
| Điều phối chỗ trống | Khi danh sách chờ có người hợp lệ, không cho người ngoài danh sách giành chỗ trực tiếp |
| Cách cấp lời mời | Theo thứ tự ưu tiên đã công bố; cùng nhóm ưu tiên thì theo thứ tự tiếp nhận hợp lệ, có khóa phân xử ổn định khi trùng thời gian |
| Giữ chỗ | Mỗi lời mời còn hiệu lực giữ đúng một chỗ; chỗ đó chưa được mời cho người khác |
| Thời hạn lời mời | 15 phút tính từ lúc lời mời được cấp có hiệu lực; thông báo chậm không tự động gia hạn |
| Nhận chỗ | Kiểm tra lại điều kiện tại thời điểm ra quyết định; thành công thì chuyển chỗ giữ thành đăng ký |
| Hủy đăng ký | Chỉ được giải phóng chỗ khi việc hủy đã có hiệu lực trong thời hạn và điều kiện được phép hủy |
| Ranh giới hết hạn | Chỉ nhận khi thời điểm ra quyết định nhỏ hơn hạn; bằng hạn hoặc sau hạn là quá hạn |
| Trả chỗ giữ | Lời mời bị từ chối, bị thu hồi hoặc hết hạn thì giải phóng chỗ giữ đúng một lần |
| Yêu cầu gửi lặp | Cùng một yêu cầu nghiệp vụ không tạo thêm lần đăng ký hoặc trả thêm chỗ |
| Từ chối do không hợp lệ | Kết thúc lời mời, ghi lý do, giải phóng chỗ giữ và xét người kế tiếp |
| Đổi lớp | Không nằm trong quy trình minh họa này; không coi một lệnh đổi lớp là hai thao tác hủy và nhận độc lập |

Quy định “kiểm tra tại thời điểm ra quyết định” là lựa chọn của ví dụ. Cơ sở khác có thể sử dụng thời điểm tiếp nhận yêu cầu hợp lệ trước hạn. Khi đó bộ nghiệm thu phải đổi theo, đồng thời quy định việc ghi nhận thời điểm tiếp nhận, xử lý hàng đợi và bảo toàn chỗ. Không trộn hai cách xác định hạn trong cùng một đợt.

### 3.2. Gắn với chương trình đào tạo từng khóa

Trong ví dụ:

- Sinh viên khóa K25 dùng chương trình **CT-CNTT-K25-v2**. CSDL201 yêu cầu hoàn thành học phần CTDL101.
- Sinh viên khóa K24 dùng chương trình **CT-CNTT-K24-v3**. Điều kiện tương ứng dùng CTDL100; một quyết định công nhận tín chỉ hợp lệ có thể đáp ứng điều kiện này theo bảng tương đương của chương trình.
- Sinh viên học lại vẫn phải được xét theo quy định học lại và chương trình áp dụng cho mình. Không mặc định “đã từng đăng ký” là đủ điều kiện.
- Một yêu cầu phúc khảo chưa có kết quả chính thức không tự động biến điểm trượt thành điểm đạt. Nếu cơ sở cho phép xét tạm, đó phải là quy tắc riêng có phiên bản, không phải cách xử lý ngầm của danh sách chờ.

Khi nghiệm thu, hồ sơ quyết định phải chỉ ra sinh viên được kiểm tra theo chương trình và chính sách nào. Không dùng điều kiện của K25 để từ chối sinh viên K24 chỉ vì hai người cùng chờ một lớp học phần.

## 4. Sức chứa phải tính cả chỗ đang được giữ

Gọi:

- **C**: sức chứa được phép sử dụng của lớp.
- **E**: số lần đăng ký đang có hiệu lực và đang chiếm chỗ.
- **H**: số chỗ giữ còn hiệu lực cho lời mời.
- **F**: số chỗ thực sự chưa phân bổ.

Trong mô hình minh họa, mọi chỗ khả dụng đều thuộc một trong ba nhóm nên:

```text
E + H + F = C
E >= 0, H >= 0, F >= 0
E + H <= C
```

Nếu cơ sở có chỗ dành riêng, chỗ bị khóa hoặc các nhóm chỉ tiêu, phải đưa các nhóm đó vào mô hình và quy tắc chuyển nhóm. Không được áp dụng công thức đơn giản rồi coi phần chênh là lỗi.

Các chuyển đổi cơ bản:

| Sự kiện đã có hiệu lực | Thay đổi chỗ |
|---|---|
| Hủy một đăng ký đang chiếm chỗ | E giảm 1; F tăng 1 |
| Cấp một lời mời có giữ chỗ | F giảm 1; H tăng 1 |
| Nhận lời mời thành công | H giảm 1; E tăng 1; F không đổi |
| Lời mời hết hạn hoặc bị từ chối | H giảm 1; F tăng 1 |
| Nhận lại cùng lời mời đã thành công | Không thay đổi E, H, F |
| Hủy lại cùng lần đăng ký đã hủy | Không thay đổi E, H, F |

Điểm quan trọng: **nhận chỗ đã được giữ không tiêu thụ thêm một chỗ trống**. Nếu lời mời của Bình đang giữ chỗ, Bình không cần chờ An hủy đăng ký mới được nhận. Ngược lại, một thông báo mời không gắn với chỗ giữ theo chính sách này là trạng thái sai cần phát hiện.

Các số đếm phải được đối chiếu ở những trạng thái nghiệp vụ đã có hiệu lực nhất quán. Màn hình cập nhật chậm không nhất thiết là vượt sức chứa, nhưng không được dùng lý do “chậm đồng bộ” để bỏ qua hai đăng ký cùng được xác nhận vào một suất cuối.

## 5. “Cùng thời điểm” phải được phân tích thành các thứ tự hợp lệ

### 5.1. Thời gian hiển thị không phải thứ tự quyết định

Cần phân biệt:

- Thời điểm sinh viên bấm nút trên thiết bị.
- Thời điểm hệ thống tiếp nhận yêu cầu.
- Thời điểm hệ thống quyết định có hiệu lực.
- Thời điểm phản hồi và thông báo đến sinh viên.

Hai thiết bị có thể sai lệch đồng hồ. Hai yêu cầu cùng nhãn 09:00:00 có thể có thứ tự quyết định khác nhau. Thông báo gửi sau cũng không chứng minh quyết định xảy ra sau.

Bộ nghiệm thu phải xác định được **mốc có hiệu lực** của quyết định và quy tắc phân xử. Đây là điểm mà việc nhận hoặc trả chỗ trở thành kết quả chính thức, không phải lựa chọn một công nghệ khóa cụ thể.

### 5.2. Hai thao tác độc lập và hai thao tác loại trừ nhau

**Trường hợp độc lập:** An hủy đăng ký đang có hiệu lực, Bình nhận lời mời đang giữ một chỗ khác. Có thể chấp nhận cả hai thứ tự sau nếu kết quả cuối và các quy tắc đều đúng:

```mermaid
flowchart TD
    S["Đầu ca: E=29, H=1, F=0"] --> A["An hủy có hiệu lực: E=28, H=1, F=1"]
    S --> B["Bình nhận có hiệu lực: E=30, H=0, F=0"]
    A --> AB["Bình nhận chỗ đã giữ: E=29, H=0, F=1"]
    B --> BA["An hủy có hiệu lực: E=29, H=0, F=1"]
    AB --> C["Cấp lời mời cho Chi: E=29, H=1, F=0"]
    BA --> C
    C --> V["Đối chiếu đăng ký, lời mời, thứ tự chờ và bằng chứng"]
```

Sơ đồ thể hiện hai thứ tự tiêu biểu của cùng dữ liệu, không phải hai ca cộng dồn. Cả hai giữ đúng quyền của Bình và đưa chỗ An trả cho người chờ kế tiếp.

**Trường hợp loại trừ nhau:** Bình nhận và từ chối cùng một lời mời, hoặc Bình nhận đúng lúc lời mời hết hạn. Chỉ một kết quả có thể thắng đối với cùng quyền nhận chỗ. Không được vừa tạo đăng ký cho Bình vừa giải phóng chính chỗ đó để cấp cho Chi.

Bộ nghiệm thu không nhất thiết ép một người luôn thắng trong mọi lần chạy cạnh tranh. Tuy nhiên, mỗi lần chạy phải có đúng một kết quả theo chính sách, có thể giải thích bằng thứ tự quyết định và không làm sai thứ tự ưu tiên.

### 5.3. Không gắn nhầm chỗ vừa trả với người vừa nhận

Có hai mô hình thường gặp:

- **Mời có giữ chỗ:** người được mời đã có quyền nhận một chỗ trong thời hạn. Trả một chỗ khác sẽ tạo cơ hội cho người kế tiếp.
- **Thông báo có chỗ nhưng không giữ chỗ:** người nhận thông báo vẫn phải cạnh tranh khi xác nhận. Mô hình này cần quy định và cách truyền đạt khác.

Bài học sử dụng mô hình thứ nhất. Nếu giao diện hứa “giữ chỗ đến 09:15” nhưng xử lý theo mô hình thứ hai, đó là lỗi nghiệp vụ dù tổng sĩ số chưa vượt 30.

## 6. Những điều luôn phải đúng

Dùng các điều kiện sau làm trục đối chiếu cho mọi kịch bản:

1. **Không vượt sức chứa:** số đăng ký đang chiếm chỗ cộng số chỗ giữ hợp lệ không vượt chỉ tiêu của lớp và từng nhóm chỉ tiêu nếu có.
2. **Không cấp trùng chỗ giữ:** một chỗ không đồng thời phục vụ hai lời mời còn hiệu lực.
3. **Không đăng ký trùng:** một sinh viên không có hai đăng ký đang có hiệu lực cho cùng lớp từ các lần bấm lặp hoặc gửi lại.
4. **Không giải phóng hai lần:** hủy, hết hạn hay từ chối lặp lại không làm tăng thêm số chỗ trống.
5. **Giữ quyền ưu tiên:** khi có người chờ hợp lệ, người ngoài không được chen vào theo chính sách minh họa.
6. **Giữ quyền của lời mời:** người nhận phải đúng người, đúng lớp, đúng kỳ, đúng lời mời và trong thời hạn.
7. **Kiểm tra điều kiện hiện hành:** kết quả phải dựa trên chương trình của khóa, dữ liệu học vụ chính thức và trạng thái lịch học có hiệu lực tại thời điểm được quy định.
8. **Kết quả không mâu thuẫn:** không cùng lúc báo “đăng ký thành công” và “lời mời đã hết hạn, chỗ đã giao cho người khác” cho cùng quyết định.
9. **Có đường đi tiếp:** khi chỗ trống và có người chờ hợp lệ, cơ chế điều phối phải tiếp tục cấp lời mời trong thời gian vận hành được cam kết.
10. **Truy vết được:** có đủ căn cứ giải thích ai được nhận, ai bị từ chối, theo quy tắc nào và chỗ được tính ra sao.

Điều 9 cần một ngưỡng đo được do cơ sở và đội vận hành thống nhất. Ví dụ, bộ nghiệm thu có thể chốt “cấp lời mời mới trong 30 giây sau khi chỗ trống có hiệu lực trong điều kiện vận hành kiểm thử”. Đây là cam kết riêng của ví dụ, không phải một chuẩn chung cho mọi hệ thống.

## 7. Tình huống chính: An trả chỗ, Bình nhận chỗ

### 7.1. Dữ liệu ban đầu

Lớp CSDL201-01 có C = 30:

- Có 29 đăng ký đang chiếm chỗ, trong đó có An.
- Bình có một lời mời còn hiệu lực đang giữ chỗ đến 09:15.
- Chi đứng đầu danh sách chờ còn lại, Dũng đứng sau Chi.
- Bình và Chi thuộc K25, đã hoàn thành CTDL101, không trùng lịch, đáp ứng các điều kiện đăng ký.
- Không có chỗ dành riêng, không thay đổi sức chứa, không có thay đổi điểm hoặc lịch trong ca này.
- Trạng thái đầu: **E = 29, H = 1, F = 0**.
- An được phép hủy. Yêu cầu hủy của An và yêu cầu nhận của Bình được đưa vào xử lý gần nhau lúc 09:00.

### 7.2. Các kết quả trung gian có thể chấp nhận

| Thứ tự có hiệu lực | Sau thao tác thứ nhất | Sau thao tác thứ hai | Sau khi mời Chi |
|---|---|---|---|
| An hủy, rồi Bình nhận | E=28, H=1, F=1 | E=29, H=0, F=1 | E=29, H=1, F=0 |
| Bình nhận, rồi An hủy | E=30, H=0, F=0 | E=29, H=0, F=1 | E=29, H=1, F=0 |

Việc cấp lời mời cho Chi cũng có thể xen giữa hai thao tác nếu mọi điều kiện vẫn được bảo đảm. Không phải mọi lần chạy đều phải có cùng nhật ký trung gian, nhưng kết quả sau khi điều phối ổn định phải đáp ứng:

- Đăng ký cũ của An đã hủy và không còn chiếm chỗ.
- Bình có đúng một đăng ký có hiệu lực; lời mời của Bình đã được sử dụng.
- Chi có đúng một lời mời còn hiệu lực giữ chỗ.
- Dũng vẫn chờ, chưa được cấp lời mời từ cùng suất đó.
- Tổng cuối: E = 29, H = 1, F = 0.
- Không phát sinh học phí hoặc quyền học trùng do xử lý lặp. Nếu bước học phí tách riêng, trạng thái tiếp theo phải đúng quy trình của cơ sở, không tự suy ra “đã đóng tiền”.

### 7.3. Dấu hiệu không đạt

- Từ chối Bình với lý do “lớp đã đầy” dù lời mời giữ chỗ của Bình còn hiệu lực và Bình đủ điều kiện.
- Tạo đăng ký cho Bình nhưng giữ nguyên chỗ giữ của lời mời đã sử dụng.
- An bị hủy hai lần làm Chi và Dũng cùng nhận hai lời mời từ một chỗ được trả.
- Chi bị bỏ qua, Dũng hoặc một sinh viên ngoài danh sách nhận chỗ mà không có lý do hợp lệ.
- Báo An đã hủy nhưng đăng ký vẫn chiếm chỗ vô thời hạn.
- Chỉ kiểm tra hai thông báo “thành công”, không kiểm tra lời mời, đăng ký và số chỗ cuối cùng.

## 8. Các ca cạnh tranh cần nghiệm thu riêng

### 8.1. Một chỗ trống, nhiều người có thể muốn nhận

Trạng thái đầu: E = 29, H = 0, F = 1. Chi đứng đầu danh sách chờ; Dũng đứng sau; Hạnh không có trong danh sách.

Khi quy trình cấp lời mời chạy đồng thời với yêu cầu đăng ký trực tiếp của Hạnh:

- Chỗ phải được điều phối cho Chi theo chính sách.
- Hạnh không được nhận chỗ chỉ vì truy cập nhanh hơn.
- Nếu nhiều tiến trình cùng xét Chi, chỉ có một lời mời giữ chỗ được cấp.
- Dũng không được có một lời mời giữ chỗ thứ hai khi không còn chỗ.
- Chi chưa xác nhận thì E vẫn là 29, H là 1; không được báo Chi đã đăng ký.

Không dùng ca này để kiểm tra bằng cách cho cả Chi và Dũng giữ hai lời mời hợp lệ từ trước trong một lớp chỉ còn một chỗ. Dữ liệu đầu vào đó đã vi phạm quy tắc sức chứa, trừ khi mục tiêu riêng là phát hiện và xử lý dữ liệu lỗi.

### 8.2. Nhận và từ chối cùng một lời mời

Bình mở hai cửa sổ: một cửa sổ nhận, một cửa sổ từ chối.

| Quyết định thắng trước | Kết quả bắt buộc | Yêu cầu đến sau |
|---|---|---|
| Nhận hợp lệ | Tạo đúng một đăng ký; lời mời chuyển sang đã nhận; không trả chỗ đó | Không được dùng lệnh từ chối lời mời cũ để hủy đăng ký đã tạo |
| Từ chối hợp lệ | Lời mời kết thúc; chỗ giữ được trả đúng một lần; xét người kế tiếp | Không được phục hồi lời mời và nhận chỗ bằng yêu cầu cũ |

Sau khi đã nhận thành công, muốn rút khỏi lớp phải thực hiện quy trình hủy đăng ký riêng và chịu các điều kiện, hậu quả của quy trình đó. Đây không còn là “từ chối lời mời”.

### 8.3. Nhận và hết hạn cùng ranh giới

Bình có hạn 09:15:00 theo thời gian quyết định do hệ thống quản lý. Theo MA-DKHP-2027.1:

- Quyết định lúc 09:14:59.999 có thể nhận nếu đủ điều kiện.
- Quyết định đúng 09:15:00 là quá hạn.
- Nếu nhận đã có hiệu lực trước hạn, tác vụ xử lý hết hạn chạy muộn không được thu hồi đăng ký.
- Nếu hết hạn đã có hiệu lực, yêu cầu nhận đến sau không được chiếm lại chỗ đã chuyển cho Chi.
- Nếu sinh viên bấm trước hạn nhưng quyết định sau hạn, phải trả kết quả quá hạn theo chính sách minh họa; lưu đủ mốc thời gian để giải thích.

Đừng chỉ thử “nhận trước hạn một phút” và “nhận sau hạn một phút”. Lỗi thường nằm ngay ranh giới, hoặc trong việc xử lý một yêu cầu đã chờ lâu.

### 8.4. Hủy đăng ký không được chấp nhận

An gửi hủy đúng lúc Bình nhận, nhưng An đã quá hạn hủy theo quy định áp dụng:

- Đăng ký của An vẫn có hiệu lực và vẫn chiếm chỗ.
- Không được cấp lời mời mới cho Chi từ yêu cầu hủy thất bại.
- Bình vẫn có thể nhận chỗ riêng đang được giữ nếu đủ điều kiện.
- Với trạng thái đầu E=29, H=1, F=0, kết quả sau Bình nhận là E=30, H=0, F=0.

Một yêu cầu hủy được tiếp nhận không đồng nghĩa chỗ đã trống. Nếu cần duyệt thủ công, phải chỉ rõ chỗ còn bị giữ trong khi chờ duyệt hay không.

### 8.5. Điều kiện học vụ thay đổi trong lúc chờ

Bình được mời sau khi kiểm tra sơ bộ, nhưng trước lúc nhận đã đăng ký thêm một lớp trùng lịch:

- Kiểm tra lại theo lịch đang có hiệu lực tại mốc quyết định.
- Theo chính sách minh họa, từ chối nhận, kết thúc lời mời, giải phóng chỗ giữ và xét người kế tiếp.
- Không tạo một đăng ký “thành công” rồi để sinh viên tự xử lý lỗi trùng lịch mà không có quy định cho phép.
- Nếu hai yêu cầu của Bình vào hai lớp trùng lịch chạy đồng thời, không được để cả hai cùng vượt qua dựa trên lịch cũ. Bộ nghiệm thu phải xét kết quả tổng thể của sinh viên, không chỉ số chỗ từng lớp.

Các biến thể cần kiểm tra gồm đạt tiên quyết sau cập nhật điểm chính thức, có quyết định công nhận tín chỉ, bị thay đổi trạng thái học vụ, hoặc học lại không đúng đối tượng. Mỗi biến thể phải chỉ rõ dữ kiện có hiệu lực trước hay sau quyết định. Không cộng dồn các biến thể thành một ca không thể xác định nguyên nhân.

### 8.6. Mất phản hồi rồi gửi lại

Bình đã nhận thành công nhưng mạng đứt trước khi phản hồi xuất hiện:

- Gửi lại cùng yêu cầu trả về kết quả của quyết định đã có, không tạo đăng ký mới.
- Làm mới trang thể hiện đúng trạng thái cuối.
- Lời mời đã sử dụng không được trôi về “đang chờ nhận” vì phản hồi cũ đến muộn.
- Học phí, thông báo và các quy trình liên quan không được tạo nghĩa vụ trùng do cùng sự kiện được xử lý lại.
- Một lỗi gửi thông báo không được tự động hủy một đăng ký đã có hiệu lực.

Tương tự, gửi lại yêu cầu hủy của An không làm tăng F thêm lần nữa. Nếu sinh viên tạo yêu cầu mới từ một cửa sổ cũ, quy tắc “một đăng ký đang có hiệu lực cho cùng sinh viên và lớp” vẫn phải ngăn trùng.

## 9. Bảng tiêu chí nghiệm thu

Bảng này tóm tắt các ca cốt lõi. Mỗi ca phải chuẩn bị dữ liệu riêng, ghi rõ thời hạn và không dựa vào kết quả còn sót của ca trước.

| Mã | Dữ kiện và cạnh tranh | Kết quả phải chứng minh |
|---|---|---|
| AC-01 | E=29, H=1; An hủy hợp lệ và Bình nhận lời mời còn hạn | Cả hai có hiệu lực; Bình đăng ký một lần; chỉ một chỗ mới được giải phóng từ An |
| AC-02 | Chạy lại AC-01 với thứ tự quyết định đảo ngược | Vẫn bảo toàn sức chứa, quyền nhận của Bình và quyền được xét của Chi |
| AC-03 | Một chỗ được trả; Chi và Dũng chờ đúng thứ tự; nhiều lượt điều phối cùng chạy | Chỉ Chi được cấp một lời mời giữ chỗ; không nhân đôi lời mời |
| AC-04 | Đăng ký trực tiếp của Hạnh cạnh tranh với điều phối danh sách chờ | Hạnh không vượt Chi theo chính sách ưu tiên danh sách chờ |
| AC-05 | Nhận và từ chối cùng lời mời | Một kết quả cuối duy nhất; không vừa đăng ký vừa trả lại cùng chỗ |
| AC-06 | Nhận trước, đúng và sau mốc hết hạn | Phân định đúng chính sách; không thu hồi một nhận đã có hiệu lực trước hạn bằng tác vụ hết hạn chạy sau |
| AC-07 | Yêu cầu hủy bị từ chối hoặc đang chờ duyệt | Không giải phóng chỗ khi hủy chưa có hiệu lực |
| AC-08 | Nhận thành công nhưng phản hồi bị mất, sau đó gửi lại | Một đăng ký, một lần chuyển chỗ giữ, kết quả gửi lại nhất quán |
| AC-09 | Hủy thành công nhưng phản hồi bị mất, sau đó gửi lại | Chỉ trả một chỗ; không phát thêm lời mời vượt số chỗ |
| AC-10 | Người nhận vừa có lịch trùng trước quyết định | Từ chối theo dữ liệu lịch có hiệu lực; xử lý lời mời và người chờ kế tiếp đúng quy định |
| AC-11 | Sinh viên K24 có công nhận tín chỉ đáp ứng CT-CNTT-K24-v3 | Không dùng nhầm điều kiện CTDL101 của K25 để từ chối |
| AC-12 | Điều kiện tiên quyết đang chờ phúc khảo, chưa có kết quả chính thức | Không tự coi đã đạt; lý do và trạng thái lời mời đúng chính sách |
| AC-13 | Nhận lời mời sai người, sai lớp, sai kỳ hoặc lời mời cũ | Không tạo đăng ký, không chiếm hoặc trả chỗ của người khác |
| AC-14 | Thông báo lời mời hoặc thông báo kết quả đến chậm, sai thứ tự | Không thay đổi quyền hoặc trạng thái đã có hiệu lực; trang tra cứu trả đúng trạng thái cuối |
| AC-15 | Có chỗ trống, có người chờ hợp lệ, lượt điều phối bị gián đoạn rồi phục hồi | Chỗ không bị bỏ quên; cấp lời mời trong ngưỡng đã cam kết hoặc ghi nhận vi phạm để xử lý |

AC-11 và AC-12 là hai tình huống độc lập. Chúng kiểm tra cách xác định điều kiện học vụ, không thay thế ca kiểm tra cạnh tranh suất cuối.

## 10. Sản phẩm mẫu: bộ nghiệm thu đầu-cuối

### Ca: trả một chỗ trong khi nhận một chỗ đã giữ

**Cho trước**

- Trường Minh An, chính sách MA-DKHP-2027.1, lớp CSDL201-01, kỳ HK1-2027.
- Sức chứa 30, có 29 đăng ký đang chiếm chỗ.
- An có đăng ký được phép hủy.
- Bình thuộc K25, đáp ứng CT-CNTT-K25-v2, có lời mời còn hạn và giữ một chỗ.
- Chi đủ điều kiện, đứng đầu danh sách chờ còn lại.
- Không có biến động dữ liệu học vụ, sức chứa hoặc lịch trong ca.
- Ngưỡng cấp lời mời mới là 30 giây trong điều kiện kiểm thử đã thống nhất.

**Khi**

- Đưa yêu cầu hủy của An và yêu cầu nhận của Bình vào xử lý cạnh tranh.
- Thực hiện biến thể mà hủy có hiệu lực trước và biến thể mà nhận có hiệu lực trước.
- Cho phép các bước điều phối và thông báo liên quan hoàn tất.

**Thì**

- An không còn đăng ký đang chiếm chỗ.
- Bình có một đăng ký có hiệu lực, lời mời chuyển sang đã nhận.
- Chỗ giữ cũ của Bình không còn được tính vào H.
- Chi được cấp một lời mời giữ một chỗ trong ngưỡng cam kết.
- E=29, H=1, F=0; không có lời mời giữ chỗ thứ hai từ chỗ An trả.
- Phản hồi của từng yêu cầu phù hợp quyết định có hiệu lực, không chỉ phù hợp trạng thái tạm thời.
- Có bằng chứng xác định chính sách, chương trình, thứ tự quyết định và các biến động số chỗ.

**Không đủ để kết luận đạt**

- Chỉ nhìn sĩ số cuối bằng 29.
- Chỉ thấy hai phản hồi thành công.
- Chỉ thấy một email mời Chi.
- Chỉ chạy hai thao tác liên tiếp rất nhanh mà không chứng minh có biến thể cạnh tranh.
- Chỉ có ảnh giao diện trong khi quyền giữ chỗ và danh sách đăng ký chính thức mâu thuẫn nhau.

### Hồ sơ kết quả mong đợi

Đây là mẫu đầu ra dùng để đối chiếu khi chạy ca, không phải nhật ký của một lần kiểm thử đã thực hiện. Gắn mỗi dòng với mã yêu cầu, mã quyết định và mốc có hiệu lực thực tế trong biên bản nghiệm thu.

| Hồ sơ phải đối chiếu | Trước xử lý | Sau khi hai thao tác và điều phối hoàn tất |
|---|---|---|
| Lần đăng ký của An | Có hiệu lực, chiếm một chỗ | Đã hủy, không chiếm chỗ; gửi hủy lại không làm tăng F |
| Lời mời của Bình | Còn hạn, giữ một chỗ | Đã nhận, không còn tính vào H; không được hết hạn hoặc từ chối để trả lại chỗ đã dùng |
| Lần đăng ký của Bình | Chưa có đăng ký có hiệu lực vào lớp | Đúng một đăng ký có hiệu lực, cùng lớp và kỳ với lời mời |
| Lời mời của Chi | Chưa có lời mời | Đúng một lời mời giữ chỗ, được cấp trong 30 giây từ khi chỗ An trả có hiệu lực |
| Mục chờ của Dũng | Sau Chi | Vẫn chờ, không có lời mời từ cùng chỗ An trả |
| Tổng sức chứa | E=29, H=1, F=0 | E=29, H=1, F=0; các hồ sơ chi tiết phải khớp tổng |

### Vì sao chọn bộ nghiệm thu này?

1. **Tách quyền của hai sinh viên:** An trả một đăng ký, Bình dùng chỗ đã giữ của mình. Nhờ đó không viết nhầm điều kiện “An phải hủy trước thì Bình mới được nhận”.
2. **Đối chiếu cả E và H:** Tổng E cuối không đủ phát hiện lời mời bị cấp trùng. Kiểm tra từng hồ sơ lời mời mới chứng minh một chỗ không bị hứa cho hai người.
3. **Chứng minh ưu tiên và tiến triển:** Chi phải được xét trước Dũng, đồng thời có ngưỡng 30 giây để phát hiện chỗ bị bỏ quên. Không vượt sức chứa nhưng không bao giờ mời Chi vẫn là không đạt.
4. **Gắn căn cứ quyết định với cơ sở và khóa:** Biên bản phải ghi CS-HN, MA-DKHP-2027.1 và CT-CNTT-K25-v2 của Bình/Chi; không lấy cùng mã lớp để suy rằng mọi khóa dùng cùng điều kiện.

**Nhánh ngoại lệ độc lập:** Nếu An đã quá hạn hủy nhưng Bình vẫn nhận hợp lệ, không dùng dòng kết quả “An đã hủy” của ca chính. Đăng ký của An giữ nguyên, Bình có đúng một đăng ký, lời mời của Bình đã nhận; kết quả E=30, H=0, F=0. Chi và Dũng vẫn chờ, không được cấp lời mời từ yêu cầu hủy bị từ chối. Ghi lý do từ chối và chính sách hủy áp dụng thay vì chỉ đánh dấu ca lỗi.

## 11. Chuẩn bị dữ liệu và bằng chứng

### 11.1. Dữ liệu trước khi chạy

Tối thiểu cần chốt:

- Cơ sở đào tạo, chính sách và phiên bản áp dụng cho đợt.
- Mã kỳ học, lớp học phần, sức chứa, giới hạn theo nhóm nếu có.
- Các lần đăng ký đang chiếm chỗ và trạng thái nào không chiếm chỗ.
- Các lời mời còn hiệu lực, hạn và người sở hữu.
- Thứ tự danh sách chờ, quy tắc ưu tiên, lý do bỏ qua từng người nếu có.
- Chương trình áp dụng cho từng khóa, kết quả tiên quyết, công nhận tín chỉ và lịch học dùng trong ca.
- Mốc thời gian quyết định được dùng khi xét hạn.
- Độ trễ chấp nhận được cho điều phối, màn hình và thông báo.

Không nhất thiết đưa tên thật, điểm chi tiết hay hồ sơ cá nhân vào biên bản nghiệm thu. Dùng dữ liệu kiểm thử và mã định danh phù hợp để hạn chế lộ thông tin sinh viên.

### 11.2. Bằng chứng sau khi chạy

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Quyết định hủy/nhận | Yêu cầu được chấp nhận hay từ chối? Có hiệu lực khi nào? |
| Mã yêu cầu và mã quyết định | Gửi lại có trỏ về cùng quyết định hay tạo thêm quyết định? |
| Lần đăng ký | Sinh viên nào đang chiếm chỗ? Đăng ký của An đã hủy chưa? |
| Lời mời và chỗ giữ | Lời mời nào đã sử dụng, hết hạn, bị từ chối, còn hiệu lực? |
| Danh sách chờ | Ai được xét tiếp và vì sao? Thứ tự có bị bỏ qua không? |
| Căn cứ học vụ | Chính sách, chương trình, lịch và dữ kiện điều kiện được dùng là gì? |
| Đối chiếu sức chứa | E, H, F có khớp các hồ sơ chi tiết không? |
| Lịch sử thông báo | Thông báo có sai, trùng hoặc đến sau trạng thái mới hơn không? |
| Diễn biến phục hồi | Khi gián đoạn hoặc gửi lại, có trả/cấp thêm chỗ hoặc bỏ quên người chờ không? |

Nhật ký cần đủ để phân biệt thứ tự khi nhiều quyết định có cùng nhãn thời gian hiển thị. Có thể sử dụng số thứ tự quyết định hoặc phiên bản trạng thái phù hợp. Không được suy thứ tự chắc chắn từ hai dòng nhật ký có cùng thời gian nhưng đến từ các nguồn không đồng bộ.

## 12. Tổ chức nghiệm thu tình huống đồng thời

### Bước 1: chốt câu hỏi nghiệp vụ trước

Phòng đào tạo và nhóm triển khai phải thống nhất:

- Có giữ chỗ khi mời không?
- Thời điểm nào xác định nhận trong hạn?
- Khi không đủ điều kiện lúc nhận, lời mời còn tồn tại hay kết thúc?
- Thứ tự chờ có đổi khi gửi lại, nhận lỗi hoặc đổi thông tin không?
- Chỗ vừa trả có được mở cho đăng ký trực tiếp hay bắt buộc đi qua danh sách chờ?
- Nếu thay đổi chỉ tiêu hoặc chính sách trong đợt, quy tắc chuyển tiếp là gì?

Không để người kiểm thử tự quyết định các câu trả lời này từ cách hệ thống đang chạy.

### Bước 2: kiểm tra các thao tác đơn lẻ

Xác minh riêng hủy, cấp lời mời, nhận, từ chối và hết hạn. Nếu hủy đơn lẻ đã giải phóng hai chỗ thì việc chạy đồng thời chỉ làm lỗi khó quan sát hơn.

### Bước 3: kiểm soát các thứ tự cạnh tranh

Chuẩn bị các ca có thứ tự quyết định khác nhau, kể cả ở ranh giới hết hạn. Dùng phương tiện kiểm thử đã được đội triển khai cung cấp để kiểm soát hoặc quan sát thứ tự, thay vì dựa vào hai người bấm nút “cùng lúc”.

Yêu cầu nghiệp vụ là kết quả và các điều luôn phải đúng. Không bắt buộc một loại cơ sở dữ liệu, cơ chế khóa hay kiến trúc triển khai chỉ để đạt tiêu chí.

### Bước 4: đối chiếu cả kết quả an toàn và khả năng tiếp tục phục vụ

- **An toàn:** không vượt chỉ tiêu, không trùng đăng ký, không mất thứ tự, không vừa nhận vừa trả một chỗ.
- **Tiến triển:** chỗ thực sự trống phải đến được người chờ hợp lệ tiếp theo trong thời gian đã cam kết.

Một hệ thống giữ mọi yêu cầu ở trạng thái chờ vô hạn có thể không vượt sĩ số nhưng vẫn không đạt nghiệp vụ.

### Bước 5: kiểm tra phục hồi và hiển thị

Lặp lại với mất phản hồi, xử lý lại sự kiện và thông báo chậm. Khi có trạng thái đang xử lý, giao diện phải diễn đạt trung thực, cho phép tra cứu quyết định cuối, không khẳng định thành công khi chưa có căn cứ.

Không lấy việc thao tác trên giao diện hết lỗi làm bằng chứng toàn bộ hồ sơ đã nhất quán.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Buộc chỉ An hoặc Bình thành công dù hai người dùng hai quyền độc lập | Nhầm cạnh tranh xử lý với tranh cùng một quyền; từ chối sai người có chỗ giữ | Sai: “Bình chờ An hủy”. Đúng: cho phép cả hai thứ tự ở mục 7, chỉ yêu cầu kết quả thắng duy nhất khi nhận và từ chối cùng lời mời |
| Chỉ kiểm tra sĩ số E cuối không vượt 30 | Bỏ sót H và quyền ưu tiên; E=29 vẫn có thể kèm hai lời mời cho một chỗ hoặc cấp sai người | Đối chiếu E+H+F=C với hồ sơ chi tiết, lời mời của Chi và lý do Dũng chưa được mời |
| Lấy thời gian bấm trên điện thoại hoặc thời gian email làm thứ tự quyết định | Đồng hồ thiết bị và thông báo có thể lệch; kết luận sai người trong hạn | Chốt mốc theo chính sách, ghi thời điểm quyết định và khóa thứ tự đáng tin cậy; chỉ dùng mốc tiếp nhận khi chính sách đã quy định rõ |
| Coi gửi yêu cầu hủy là đã trả chỗ | Hủy có thể bị từ chối hoặc cần duyệt; cấp lời mời mới khi đăng ký cũ còn chiếm chỗ làm vượt chỉ tiêu | Chỉ giảm E khi hủy có hiệu lực; ca hủy bị từ chối phải giữ E của An và không mời Chi từ yêu cầu đó |
| Gửi email lại thì cấp lại chỗ hoặc đặt lại hạn | Nhầm thông báo với quyền nhận; có thể nhân đôi lời mời, kéo dài ưu tiên sai | Gửi lại thông báo trỏ về lời mời hiện có, giữ nguyên hạn; gia hạn hoặc cấp mới phải có thao tác được chính sách cho phép và ghi nhận riêng |
| Cho nhận lại vì từng đăng ký, đã dự thi hoặc đang phúc khảo | Nhầm lần đăng ký cũ/lần thi với điều kiện hiện hành; bỏ qua học lại, giới hạn tín chỉ, lịch và chương trình áp dụng | Kiểm tra lại đúng cơ sở, khóa, phiên bản chương trình và chính sách; dùng điểm hoặc công nhận tín chỉ chính thức có hiệu lực, không tự coi phúc khảo đang chờ là đạt |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ tính số chỗ đến biên thời hạn, ưu tiên và phục hồi nhiều yêu cầu. Dùng MA-DKHP-2027.1 tại CS-HN, CSDL201-01, HK1-2027; giả định các sinh viên đủ điều kiện, trừ nơi nêu khác. Không chuyển kết quả của bài trước sang bài sau.

### Bài 1. Hai quyền độc lập (tình huống A)

Lớp có 30 chỗ, E=29, H=1, F=0. Bình giữ một chỗ còn hạn. An có đăng ký được phép hủy. Chi đứng đầu danh sách chờ còn lại. Bình nhận và An hủy gần như đồng thời.

1. Có phải Bình chỉ được nhận nếu An hủy trước không?
2. Sau khi cả hai thao tác có hiệu lực nhưng chưa cấp lời mời tiếp theo, E, H, F bằng bao nhiêu?
3. Sau khi cấp lời mời cho Chi, các số thay đổi ra sao?

**Đầu ra:** trả lời câu 1 và lập bảng E, H, F cho cả hai thứ tự quyết định, gồm trạng thái đầu, sau từng thao tác và sau khi mời Chi.

### Bài 2. Ranh giới hết hạn (tình huống B)

Lời mời của Bình hết hạn lúc 09:15:00. Yêu cầu nhận được tiếp nhận lúc 09:14:59, nhưng quyết định được đưa ra lúc 09:15:00. Tác vụ hết hạn cũng đang chạy.

1. Theo chính sách minh họa, Bình có được nhận không?
2. Tác vụ hết hạn chạy hai lần được phép giải phóng mấy chỗ?
3. Nếu Chi đã được cấp lời mời, một phản hồi nhận cũ của Bình đến muộn có được thay đổi quyền của Chi không?

**Đầu ra:** bảng kết quả cho ba sự kiện nhận, xử lý hết hạn lặp và phản hồi muộn; mỗi dòng nêu trạng thái lời mời, quyền giữ chỗ và lý do theo mốc quyết định.

### Bài 3. Suất cuối và quyền ưu tiên (tình huống C)

An hủy hợp lệ và tạo ra một chỗ trống. Chi là người chờ đầu tiên; Dũng đứng sau. Hạnh không có trong danh sách nhưng gửi đăng ký trực tiếp nhanh hơn bước cấp lời mời cho Chi.

1. Ai được xét chỗ trước?
2. Đăng ký trực tiếp của Hạnh thành công có thể được coi là đúng vì “không vượt sĩ số” không?
3. Nếu Chi được phát hiện không đủ tiên quyết theo đúng chương trình của khóa, cần bằng chứng gì để chuyển sang xét Dũng?

**Đầu ra:** hai tiêu chí Cho trước–Khi–Thì, một cho Chi đủ điều kiện và một cho Chi không đủ điều kiện; nêu rõ kết quả của yêu cầu Hạnh và căn cứ chuyển người chờ.

### Bài 4. Phục hồi và bảo toàn kết quả (tình huống D)

Bình đã nhận thành công nhưng mất phản hồi. Cửa sổ thứ nhất gửi lại yêu cầu nhận; cửa sổ thứ hai gửi một yêu cầu từ chối lời mời cũ.

1. Có được tạo thêm đăng ký không?
2. Yêu cầu từ chối có được dùng để hủy đăng ký vừa tạo không?
3. Sinh viên cần xem được trạng thái nào sau khi tải lại trang?

**Đầu ra:** bảng quyết định cho nhận ban đầu, nhận gửi lại và từ chối đến sau; thêm ba bằng chứng kiểm tra không trùng đăng ký, không trả chỗ và hiển thị đúng sau phục hồi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 (A).** Bình có chỗ giữ riêng nên không phụ thuộc An hủy trước. Các cột là trạng thái đầu → sau thao tác thứ nhất → sau thao tác thứ hai → sau khi mời Chi:

| Thứ tự | Đầu | Sau thứ nhất | Sau thứ hai | Mời Chi |
|---|---|---|---|---|
| An hủy rồi Bình nhận | E=29, H=1, F=0 | E=28, H=1, F=1 | E=29, H=0, F=1 | E=29, H=1, F=0 |
| Bình nhận rồi An hủy | E=29, H=1, F=0 | E=30, H=0, F=0 | E=29, H=0, F=1 | E=29, H=1, F=0 |

Nhận chỗ chuyển H thành E, còn hủy chuyển E thành F nên cả hai thứ tự bảo toàn 30 chỗ.

**Bài 2 (B).**

| Sự kiện | Kết quả và lý do |
|---|---|
| Quyết định nhận lúc 09:15:00 | Từ chối quá hạn vì chính sách đòi thời điểm quyết định nhỏ hơn hạn; tiếp nhận lúc 09:14:59 không đủ |
| Xử lý hết hạn, kể cả chạy hai lần | Lời mời Bình kết thúc và chỗ giữ chỉ được giải phóng một lần; nếu hết hạn đã được xử lý trong quyết định nhận bị từ chối thì không giải phóng lại |
| Phản hồi nhận cũ đến khi Chi đã có lời mời | Không thay đổi quyền của Chi, không phục hồi quyền Bình; phản hồi muộn không phải quyết định mới |

**Bài 3 (C).** Tiêu chí thứ nhất: Cho trước Chi đủ điều kiện, đứng trước Dũng, Hạnh ngoài danh sách và có đúng một chỗ An trả; Khi điều phối cạnh tranh với đăng ký trực tiếp của Hạnh; Thì Chi được cấp đúng một lời mời giữ chỗ, Dũng tiếp tục chờ và Hạnh không đăng ký thành công. Hạnh thành công vẫn sai ưu tiên dù không vượt sức chứa. Tiêu chí thứ hai: Cho trước Chi không đủ tiên quyết theo chương trình áp dụng; Khi xét Chi; Thì ghi lý do, cơ sở, phiên bản chương trình/chính sách, dữ kiện tiên quyết chính thức và quy tắc kết thúc mục chờ hoặc lời mời tương ứng; chỉ sau đó xét Dũng. Nếu Dũng đủ điều kiện thì cấp một lời mời cho Dũng, Hạnh vẫn không được chen ngang. Lý do bỏ qua phải giải thích được, không chỉ ghi “không hợp lệ”.

**Bài 4 (D).**

| Yêu cầu | Quyết định và ảnh hưởng |
|---|---|
| Nhận ban đầu đã thành công | Tạo đúng một đăng ký, lời mời đã sử dụng, H giảm một và E tăng một |
| Gửi lại cùng yêu cầu nhận | Trả về quyết định đã có, không đổi số chỗ hoặc tạo đăng ký mới |
| Từ chối lời mời đã sử dụng | Không được dùng để hủy đăng ký; muốn rút phải qua quy trình hủy riêng |

Ba bằng chứng: danh sách đăng ký chính thức có đúng một bản ghi có hiệu lực của Bình trong lớp/kỳ; lịch sử lời mời và số chỗ không có lần trả chỗ sau từ chối cũ; trang tra cứu sau tải lại khớp đăng ký có hiệu lực và lời mời đã sử dụng. Mất phản hồi không làm mất hiệu lực quyết định đã thành công.

</details>

## Câu hỏi tự kiểm tra

1. Mục danh sách chờ, lời mời giữ chỗ và lần đăng ký khác nhau ở quyền học như thế nào?
2. Vì sao hai kết quả có cùng nhãn thời gian hiển thị vẫn cần bằng chứng thứ tự quyết định?
3. Vì sao nhận một lời mời có giữ chỗ không được đồng thời giảm F thêm một lần?
4. Có chỗ trống và người chờ hợp lệ nhưng không cấp lời mời vô thời hạn thì có đạt nghiệm thu không?
5. Vì sao hai sinh viên K24 và K25 cùng chờ CSDL201-01 không nhất thiết dùng cùng điều kiện tiên quyết?
6. Lần thi lại hoặc yêu cầu phúc khảo đang chờ có tự tạo quyền nhận chỗ trong lớp không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mục chờ là nguyện vọng có thứ tự, chưa có quyền học; lời mời giữ chỗ là quyền xác nhận có hạn theo chính sách; lần đăng ký có hiệu lực mới xác lập trạng thái đăng ký chính thức. Không lấy email mời làm bằng chứng đã đăng ký.
2. Nhãn thời gian có thể làm tròn hoặc đến từ nguồn không đồng bộ. Cần mốc có hiệu lực và số thứ tự hoặc phiên bản đủ phân xử để biết quyền đã nhận hay hết hạn trước.
3. Chỗ đã chuyển từ F sang H khi cấp lời mời. Khi nhận chỉ chuyển H sang E; giảm F nữa sẽ tính cùng chỗ hai lần và làm sai đối chiếu sức chứa.
4. Không đạt, vì an toàn sức chứa chưa đủ. Phải chứng minh tiến triển trong ngưỡng đã thống nhất, ví dụ 30 giây của ca minh họa, và ghi vi phạm khi không đạt.
5. Căn cứ là chương trình theo khóa, cơ sở và phiên bản chính sách, không chỉ mã lớp. Trong ví dụ, K24 dùng CTDL100 hoặc công nhận tương đương hợp lệ theo CT-CNTT-K24-v3, còn K25 dùng CTDL101 theo CT-CNTT-K25-v2.
6. Không. Lần thi là hồ sơ đánh giá riêng và phúc khảo chưa chính thức không đổi ngay kết quả tiên quyết. Chỉ điểm hoặc quyết định công nhận tín chỉ có hiệu lực theo chương trình/chính sách mới được dùng, trừ quy định xét tạm được phê duyệt riêng.

</details>

## Checklist nghiệm thu

- [ ] Chốt cơ sở, kỳ, lớp học phần, phiên bản chính sách và chương trình đúng khóa cho từng người trong dữ liệu ca.
- [ ] Đối chiếu E, H, F với hồ sơ chi tiết ở trạng thái có hiệu lực, bảo đảm E+H+F=C và các số không âm.
- [ ] Chạy hai thứ tự hủy–nhận và nhận–hủy; không từ chối người có lời mời giữ chỗ còn hạn chỉ vì chưa hủy chỗ khác.
- [ ] Chứng minh một chỗ trả chỉ cấp một lời mời, không cho người ngoài danh sách vượt người chờ hợp lệ.
- [ ] Thử mốc trước, đúng và sau hạn nhận; tác vụ hết hạn chạy muộn không thu hồi đăng ký đã nhận hợp lệ.
- [ ] Thử hủy bị từ chối và hủy chờ duyệt; không giải phóng chỗ trước mốc hủy có hiệu lực đã quy định.
- [ ] Kiểm tra lại trùng lịch, tiên quyết, học lại và căn cứ công nhận tín chỉ; không coi phúc khảo đang chờ là kết quả đạt.
- [ ] Gửi lặp yêu cầu hủy, nhận và xử lý hết hạn; không tăng/giảm chỗ hoặc tạo đăng ký thêm.
- [ ] Thử nhận và từ chối cùng lời mời; chỉ một kết quả cuối, lệnh từ chối cũ không hủy đăng ký mới.
- [ ] Đối chiếu phản hồi muộn, thông báo và tra cứu sau phục hồi với quyết định chính thức, không đảo trạng thái theo email.
- [ ] Đo ngưỡng cấp lời mời tiếp theo từ lúc chỗ trống có hiệu lực; ghi vi phạm nếu quá 30 giây trong điều kiện ca mẫu.
- [ ] Lưu mã yêu cầu, quyết định, mốc hiệu lực và căn cứ học vụ đủ truy vết bằng dữ liệu kiểm thử, không đưa hồ sơ cá nhân không cần thiết vào biên bản.

## 15. Kết luận

Nghiệm thu “trả chỗ và nhận chỗ cùng thời điểm” không phải kiểm tra hai nút bấm cùng hiện thông báo thành công. Cần xác định quyền nào đang tồn tại, mốc nào làm quyết định có hiệu lực, sức chứa được tính thế nào và người chờ nào được hưởng chỗ tiếp theo.

Một bộ nghiệm thu tốt chứng minh đồng thời bốn điều: **không cấp quá chỗ, không mất quyền ưu tiên, không xử lý lặp thành nhiều kết quả và không bỏ quên chỗ trống**. Mọi quyết định nhận hoặc từ chối phải giải thích được bằng chính sách của cơ sở đào tạo và chương trình áp dụng cho đúng khóa.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu sự khác nhau giữa chờ, được mời và đăng ký, từ đó đặt câu hỏi nghiệm thu. Chúng không quy định chính sách cho Trường Minh An; hạn 15 phút, mốc quyết định, ưu tiên và ngưỡng 30 giây trong bài đều là giả định riêng.

1. [UBC Okanagan — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
   Tra cứu luồng lời mời, nhận/từ chối/rời danh sách chờ và xem xác nhận đăng ký; hữu ích khi phân biệt phản hồi thao tác với trạng thái đăng ký cuối.
2. [Oracle PeopleSoft Campus Solutions — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
   Tra cứu vị trí chờ, chuyển người đủ điều kiện vào lớp và thời điểm kiểm tra trùng lịch; dùng làm đối chiếu nghiệp vụ, không áp đặt cấu hình hoặc cơ chế kỹ thuật của PeopleSoft.
3. [Fordham University — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
   Tra cứu chỗ mở được dành cho người trong danh sách chờ, hạn lời mời và kiểm tra xung đột trước đăng ký; giúp nhận diện vì sao “hiện có chỗ” chưa đồng nghĩa người ngoài được đăng ký trực tiếp.
