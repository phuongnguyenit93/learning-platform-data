# Nghiệm thu phúc khảo làm thay đổi quyết định cảnh báo

> **Trọng tâm bài học:** Nghiệm thu toàn bộ chuỗi từ kết luận phúc khảo có hiệu lực đến điểm chính thức, bản tính cảnh báo, quyết định điều chỉnh và tác động tới người học. **Nguyên tắc cốt lõi:** Luôn truy đúng lần thi, lần đăng ký và chính sách của cơ sở áp dụng cho từng kỳ; điểm mới hay kết quả tính lại không tự thay thế quyết định đã ban hành.

## Mục tiêu học tập

- Phân biệt kết luận phúc khảo, kết quả tính lại học vụ và quyết định điều chỉnh đang có hiệu lực.
- Truy vết thay đổi từ lần thi đến lần đăng ký, kỳ học và chương trình áp dụng cho khóa, không sửa nhầm lần học lại.
- Tính toán GPA có trọng số trước/sau phúc khảo và kiểm chứng điều kiện cảnh báo theo đúng phiên bản chính sách.
- Xác định các kỳ phụ thuộc, hạn chế đăng ký và quyền lợi cần được xét lại sau điều chỉnh.
- Thiết kế bộ bằng chứng nghiệm thu cho xử lý lặp, kết luận đến muộn, bản tính lỗi thời và lỗi đồng bộ.

## 1. Mục tiêu và giới hạn nghiệp vụ

Một kết quả phúc khảo có thể làm điểm học phần tăng, giảm hoặc giữ nguyên. Khi kết quả đó được phê duyệt và có hiệu lực, quyết định cảnh báo học tập đã ban hành có thể không còn phù hợp với dữ liệu điểm mới. Nghiệm thu phải chứng minh được cả chuỗi: **đúng kết quả phúc khảo → đúng lần thi và lần đăng ký → đúng chỉ số học tập → đúng quyết định học vụ → đúng tác động tới người học**.

Bài này tập trung vào quản lý đào tạo trong module BUSINESS_DOMAIN_EDUCATION, ở giao điểm giữa quản lý điểm, xét tiến độ và cảnh báo. Không trình bày lại kỹ thuật BA cơ bản và cũng không hướng dẫn hội đồng chuyên môn chấm lại bài thi.

Điều kiện nghiệm thu bao trùm cả trường hợp điểm tăng, giảm hoặc không đổi; kết quả sát ngưỡng, dữ liệu đến muộn và xử lý lại phải giải thích được bằng cùng bộ căn cứ.

Mọi quy định và số liệu dưới đây là **giả định học tập của cơ sở CS-A**, không phải quy định áp dụng chung cho các cơ sở đào tạo.

## 2. Xác định đúng đối tượng bị thay đổi

| Đối tượng | Ví dụ định danh | Ý nghĩa khi nghiệm thu |
| --- | --- | --- |
| Cơ sở đào tạo | CS-A | Đơn vị ban hành và áp dụng quy chế; không lấy quy tắc của cơ sở khác |
| Chương trình áp dụng cho khóa | CNTT-K2025-v1 | Xác định học phần, số tín chỉ và quan hệ trong chương trình của người học |
| Học phần | CTDL, 3 tín chỉ | Đơn vị kiến thức; bản thân mã học phần không xác định người học đã học vào lần nào |
| Lớp học phần | CTDL-HK1-2026-03 | Lớp được mở trong một kỳ; có lịch học, giảng viên và danh sách người học |
| Kỳ học | HK1-2026 | Khoảng xét kết quả, có ngày khóa sổ và đợt xét riêng |
| Lần đăng ký | DK-1042 | Việc một người học đăng ký một lớp học phần cụ thể; học lại là một lần đăng ký khác |
| Lần thi | THI-1042-01 | Một lần đánh giá gắn với lần đăng ký; thi bổ sung hoặc thi lại phải có định danh riêng |
| Hồ sơ phúc khảo | PK-0081 | Yêu cầu, phạm vi xem xét, kết luận và phê duyệt thay đổi điểm |
| Quyết định cảnh báo | CB-HK1-SV017-v1 | Kết quả xét học vụ của người học cho một đợt; có lịch sử phiên bản và hiệu lực |

Không được dùng bộ khóa “người học + mã học phần” để ghi đè điểm. Người học có thể đã học CTDL ở hai kỳ, có hai lần đăng ký, mỗi lần có nhiều lần thi. Phúc khảo THI-1042-01 phải đi đúng vào DK-1042, không sửa điểm của lần học lại DK-2099.

Chuỗi liên kết cần kiểm tra:

```text
PK-0081
  → THI-1042-01
  → DK-1042
  → CTDL-HK1-2026-03
  → CTDL / HK1-2026
  → người học SV017, chương trình CNTT-K2025-v1, cơ sở CS-A
  → đợt xét học vụ và quyết định bị ảnh hưởng
```

Nếu phúc khảo làm thay đổi điểm một thành phần thi, hệ thống phải tính lại điểm học phần theo công thức được phê duyệt cho lớp và thời điểm áp dụng. Không được mặc định điểm thi mới chính là điểm học phần mới.

## 3. Chốt căn cứ chính sách trước khi chốt kết quả

Một bộ dữ liệu nghiệm thu cần ghi rõ cơ sở, chương trình áp dụng cho khóa, phiên bản quy chế, kỳ xét, ngày hiệu lực, quy tắc chuyển tiếp và thẩm quyền điều chỉnh quyết định. Chỉ ghi “theo quy chế hiện hành” là không đủ để tái dựng kết quả.

Trong ví dụ xuyên suốt, CS-A ban hành chính sách giả định **HV-CS-A-2026.1**, áp dụng cho HK1-2026 và HK2-2026 của khóa CNTT-K2025. Các điều kiện được cố ý đơn giản hóa:

| Nội dung | Quy tắc giả định dùng trong bài |
| --- | --- |
| Tập học phần xét GPA kỳ | Các lần đăng ký hợp lệ trong kỳ đang xét, có điểm học phần chính thức; ví dụ không có học lại, miễn học hay công nhận tín chỉ |
| Điểm học phần | Sau tổng hợp thành phần và chuyển đổi, lưu trên thang 4; dùng giá trị chính thức này để xét |
| GPA kỳ | Tổng của tín chỉ nhân điểm thang 4, chia tổng tín chỉ thuộc tập xét |
| So ngưỡng | Dùng giá trị tính toán trước khi làm tròn hiển thị; cảnh báo nếu GPA kỳ **nhỏ hơn 2,00** |
| Cấp cảnh báo | Nếu kỳ này dưới ngưỡng: cấp bằng số kỳ liên tiếp dưới ngưỡng tính tới kỳ này; nếu không dưới ngưỡng: cấp 0 và ngắt chuỗi |
| Phúc khảo | Chỉ kết luận đã được người có thẩm quyền phê duyệt và đã có hiệu lực mới làm thay đổi điểm chính thức |
| Điều chỉnh hồi tố | Được phép xét lại kỳ gốc bằng chính sách áp dụng cho kỳ gốc; bản quy chế mới không tự thay thế căn cứ cũ |
| Quyết định đã ban hành | Phải có quyết định điều chỉnh hoặc thu hồi theo thẩm quyền; dữ liệu tính lại không tự hủy văn bản đã ban hành |
| Tác động kỳ sau | Phải xác định và xét lại các kỳ phụ thuộc trong cùng chuỗi; không mặc định chỉ sửa kỳ có phúc khảo |

Ở một cơ sở khác, cảnh báo có thể dựa thêm vào tín chỉ không đạt, GPA tích lũy, thời gian học, số lần cảnh báo hoặc điều kiện riêng theo năm học. Khi đó phải đưa toàn bộ điều kiện vào bộ quy tắc và dữ liệu kiểm thử. Không sao chép duy nhất ngưỡng 2,00 từ ví dụ này.

Chương trình theo khóa còn quyết định số tín chỉ và các điều kiện học tiếp. Nếu việc được công nhận đạt một học phần ảnh hưởng điều kiện tiên quyết, cần đánh giá bằng chương trình áp dụng cho người học. Việc sửa cảnh báo không tự cấp chỗ trong lớp, bỏ qua trùng lịch hay thay thế quy trình đăng ký.

## 4. Ba lớp kết quả không được nhập làm một

### 4.1. Kết luận phúc khảo

Kết luận xác định điểm nào thay đổi, điểm cũ, điểm mới, căn cứ, người phê duyệt và thời điểm hiệu lực. Hồ sơ đang tiếp nhận, đang chấm hoặc mới có đề xuất chưa đủ điều kiện sửa điểm chính thức.

### 4.2. Kết quả tính lại học vụ

Đây là bản tính từ tập dữ liệu điểm và phiên bản chính sách đã xác định. Nó có thể cho thấy cần giữ nguyên, giảm cấp, tăng cấp hoặc thu hồi cảnh báo. Bản tính phải lưu được dấu vết đầu vào; một nhãn “đã tính lại” không đủ làm bằng chứng.

### 4.3. Quyết định điều chỉnh có hiệu lực

Nếu quyết định cũ đã được ban hành, cần cơ chế có thẩm quyền để thay thế hoặc thu hồi. Trước thời điểm đó, phải phân biệt:

- **Kết quả đề xuất sau tính lại:** điều hệ thống tính ra từ điểm mới.
- **Quyết định đang có hiệu lực:** điều đang chi phối trạng thái học vụ.
- **Hồ sơ chờ điều chỉnh:** công việc còn phải xử lý để hai lớp trên khớp nhau.

Nghiệm thu không được kết luận hoàn tất chỉ vì màn hình GPA đã đổi trong khi quyết định cảnh báo và các hạn chế phụ thuộc vẫn giữ nguyên, không có trạng thái chờ xử lý.

## 5. Sản phẩm mẫu: nghiệm thu từ cảnh báo sang không cảnh báo

### 5.1. Dữ kiện

SV017 thuộc CS-A, chương trình CNTT-K2025-v1. HK1-2026 có ba lần đăng ký hợp lệ; tất cả đều được đưa vào GPA kỳ theo HV-CS-A-2026.1:

| Lần đăng ký / học phần | Số tín chỉ | Điểm học phần thang 4 trước phúc khảo | Điểm học phần sau phúc khảo |
| --- | ---: | ---: | ---: |
| DK-1042 / CTDL | 3 | 1,0 | 2,0 |
| DK-1043 / CSDL | 3 | 2,0 | 2,0 |
| DK-1044 / TOAN | 4 | 2,0 | 2,0 |
| Tổng | 10 | | |

PK-0081 chỉ liên quan THI-1042-01 của DK-1042. Kết luận đã có hiệu lực; sau tính lại thành phần và chuyển đổi, điểm học phần CTDL chính thức đổi từ 1,0 sang 2,0. Điểm của hai lần đăng ký còn lại không đổi. Kỳ ngay trước HK1-2026 không có cảnh báo.

Trước phúc khảo:

```text
Tổng điểm có trọng số = 3 × 1,0 + 3 × 2,0 + 4 × 2,0 = 17
GPA kỳ = 17 / 10 = 1,70
1,70 < 2,00 → cảnh báo cấp 1
```

Sau phúc khảo:

```text
Tổng điểm có trọng số = 3 × 2,0 + 3 × 2,0 + 4 × 2,0 = 20
GPA kỳ = 20 / 10 = 2,00
2,00 không nhỏ hơn 2,00 → không cảnh báo, cấp 0
```

Không được chia trung bình cho ba học phần vì số tín chỉ khác nhau. Không được cộng thêm 3 tín chỉ vào mẫu số sau phúc khảo: đây vẫn là DK-1042, không phải một lần đăng ký mới.

### 5.2. Kết quả phải nghiệm thu

Giả sử CB-HK1-SV017-v1 đã ban hành khi GPA là 1,70:

1. Điểm chính thức mới của DK-1042 được lưu với liên kết tới kết luận PK-0081; điểm cũ vẫn truy xuất được trong lịch sử.
2. Bản tính mới lưu GPA 2,00, chính sách HV-CS-A-2026.1 và tập ba lần đăng ký ở trên.
3. Hệ thống xác định cần thu hồi hoặc điều chỉnh cảnh báo cấp 1, thay vì âm thầm xóa quyết định cũ.
4. Khi người có thẩm quyền phê duyệt văn bản điều chỉnh, bản gốc được đánh dấu đã bị thu hồi hoặc thay thế theo mô hình của CS-A; chỉ một kết quả hiện hành áp dụng cho cùng phạm vi xét.
5. Cổng người học, hồ sơ đào tạo và các chức năng phụ thuộc thống nhất trạng thái mới, hoặc thể hiện rõ phần việc còn chờ đồng bộ.
6. Thông báo điều chỉnh chỉ được gửi khi kết quả công bố đã đủ điều kiện; có tham chiếu tới quyết định cũ để người học hiểu điều gì thay đổi.

GPA tăng không phải điều kiện đủ để thu hồi cảnh báo nếu chính sách còn một điều kiện khác vẫn vi phạm. Với chính sách nhiều tiêu chí, phải ghi rõ tiêu chí nào đã hết vi phạm và tiêu chí nào vẫn còn.

### 5.3. Hồ sơ đầu ra hoàn chỉnh và tiêu chí chấp nhận

Sản phẩm mẫu sau mô tả hồ sơ giả định khi cán bộ có thẩm quyền đã phê duyệt điều chỉnh và các kênh đã đối soát thành công; không coi đây là kết quả được tự động phê duyệt chỉ vì phép tính đạt ngưỡng.

| Thành phần hồ sơ | Giá trị hoặc kết quả cần lưu |
| --- | --- |
| Phạm vi xét | SV017; CS-A; CNTT-K2025-v1; HK1-2026; HV-CS-A-2026.1 |
| Căn cứ sửa điểm | PK-0081, phiên bản kết luận đã phê duyệt và có hiệu lực; liên kết THI-1042-01 → DK-1042 → CTDL-HK1-2026-03 |
| Dữ liệu trước/sau | DK-1042: 3 tín chỉ, 1,0 → 2,0; DK-1043: 3 tín chỉ, 2,0; DK-1044: 4 tín chỉ, 2,0; lưu phiên bản tập điểm đủ để tái dựng cả hai lần tính |
| Bản tính học vụ | Tổng tín chỉ 10 không đổi; tổng có trọng số 17 → 20; GPA 1,70 → 2,00; điều kiện GPA < 2,00 chuyển từ đúng sang sai; cấp 1 → cấp 0 |
| Quyết định | CB-HK1-SV017-v1 được lưu nguyên bản; văn bản điều chỉnh CB-HK1-SV017-v2 liên kết bản gốc, ghi người phê duyệt và mốc hiệu lực; v1 không còn được trình bày như kết quả hiện hành |
| Tác động và truyền đạt | Rà soát từng hạn chế có căn cứ từ v1, các kỳ phụ thuộc và quyền lợi liên quan; lưu kết quả hoặc đầu việc chờ có chủ xử lý. Cổng người học và hồ sơ đào tạo đã khớp v2; thông báo điều chỉnh liên kết văn bản cũ, không công khai chứng cứ chấm thi ngoài phạm vi cho phép |
| Dấu vết kết thúc | Lưu mã kết luận và phiên bản đã áp dụng, bản tính, chuỗi quyết định, kết quả đồng bộ/thông báo và đối soát; nhận lại cùng kết luận không sinh thêm tác động đã hoàn tất |

Bộ tiêu chí chấp nhận cho chính hồ sơ này:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
| --- | --- | --- | --- |
| NT-01 | PK-0081 đã phê duyệt, có hiệu lực và đúng THI-1042-01 | Áp dụng kết luận | Chỉ điểm thuộc DK-1042 được tính lại; không sửa một lần đăng ký CTDL khác |
| NT-02 | Tập điểm gồm ba lần đăng ký và 10 tín chỉ như trên | Tái tính HK1 | Lưu 20/10 = 2,00, cấp đề xuất 0, cùng phiên bản chính sách và tập dữ liệu đầu vào |
| NT-03 | v1 còn hiệu lực, v2 mới là hồ sơ chờ | Người học xem kết quả | Thấy rõ quyết định đang hiệu lực và đề xuất đang chờ; không nhận thông báo “đã thu hồi” |
| NT-04 | Bản tính còn khớp phiên bản điểm và v2 đã được phê duyệt có hiệu lực | Áp dụng điều chỉnh | v1 được đánh dấu bị thay thế/thu hồi theo văn bản; cùng phạm vi chỉ có một kết quả hiện hành |
| NT-05 | v2 có hiệu lực nhưng gửi thông báo thất bại | Thử gửi lại | Không tạo v3, không quay về điểm cũ; chỉ hoàn tất đầu việc truyền đạt còn thiếu rồi đối soát |
| NT-06 | Phiên bản PK-0081 đã được áp dụng đủ một lần | Nhận lại cùng kết luận | Trả được hồ sơ đã xử lý, không nhân đôi điểm, quyết định hoặc thông báo đã thành công |

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Lưu hai tập điểm thay vì ghi đè:** cho phép chứng minh v1 có căn cứ tại thời điểm ban hành và v2 có căn cứ sau phúc khảo.
2. **Tách bản tính và quyết định:** bảo vệ thẩm quyền học vụ; phép tính cấp 0 chỉ là đề xuất cho đến khi thủ tục điều chỉnh có hiệu lực.
3. **Theo dõi từng tác động phụ thuộc:** một lỗi thông báo không phủ định hiệu lực quyết định, và việc gỡ hạn chế có căn cứ cảnh báo không xóa một hạn chế độc lập.

Nhánh biên NT-05 cho phép nghiệm thu riêng phần điều chỉnh học vụ đã có hiệu lực, nhưng không kết luận toàn bộ truyền đạt đã hoàn tất. Nếu xuất hiện điểm mới trong lúc v2 đang chờ duyệt, giữ nguyên hồ sơ có hiệu lực, đánh dấu bản tính lỗi thời và tái tính trước khi duyệt; không dùng một kết quả 2,00 đã mất căn cứ.

## 6. Trình tự xử lý cần được chứng minh

```mermaid
flowchart TD
    A["Nhận kết luận phúc khảo"] --> B{"Đã phê duyệt và có hiệu lực?"}
    B -->|Chưa| C["Giữ điểm chính thức và quyết định hiện hành"]
    B -->|Rồi| D["Kiểm tra phiên bản kết luận, lần thi và lần đăng ký"]
    D --> E["Cập nhật đúng điểm và chụp tập dữ liệu nhất quán"]
    E --> F["Tính lại kỳ gốc và các kỳ phụ thuộc theo chính sách"]
    F --> G{"Bản tính còn khớp dữ liệu khi duyệt?"}
    G -->|Không| E
    G -->|Có| H["Thẩm quyền xem xét điều chỉnh quyết định"]
    H --> I{"Được duyệt và đến mốc hiệu lực?"}
    I -->|Chưa| J["Lưu đề xuất hoặc lý do từ chối, giữ quyết định hiện hành"]
    I -->|Rồi| K["Áp dụng văn bản điều chỉnh và tác động đúng căn cứ"]
    K --> L["Đối soát hồ sơ, cổng người học và thông báo"]
    L --> M{"Còn lỗi đồng bộ?"}
    M -->|Có| N["Giữ hiệu lực, theo dõi và thử lại phần việc còn thiếu"]
    N --> L
    M -->|Không| O["Kết thúc trong phạm vi nghiệm thu đã duyệt"]
```

Sơ đồ tách hiệu lực học vụ khỏi việc chuyển thông báo: vòng thử lại chỉ xử lý đầu việc chưa thành công, không tạo thêm quyết định. Cùng mã kết luận phải kiểm tra cả phiên bản và quan hệ thay thế trước khi áp dụng.


### Bước 1: Tiếp nhận đúng kết luận

Xác nhận hồ sơ đã được phê duyệt, có hiệu lực, không bị hủy và chưa có kết luận mới hơn thay thế. Kiểm tra phạm vi điểm được phép thay đổi và định danh lần thi. Không lấy nội dung yêu cầu phúc khảo của người học làm kết quả chính thức.

### Bước 2: Cập nhật kết quả học phần

Tính lại đúng thành phần, đúng trọng số, quy tắc làm tròn và chuyển thang điểm. Giữ nguyên số tín chỉ, lớp học phần và lần đăng ký trừ khi có một quyết định độc lập cho phép thay đổi. Tách các trường hợp:

- Điểm thi đổi nhưng điểm học phần sau làm tròn không đổi.
- Điểm học phần đổi nhưng điểm thang 4 không đổi.
- Điểm thang 4 đổi nhưng không vượt qua bất kỳ điều kiện cảnh báo nào.
- Điểm mới thay đổi thực sự kết luận học vụ.

Cả bốn trường hợp đều cần dấu vết xử lý; không phải cả bốn đều cần quyết định cảnh báo mới.

### Bước 3: Xác định phạm vi phụ thuộc

Bắt đầu từ kỳ có lần đăng ký bị sửa. Xác định chỉ số kỳ, chỉ số tích lũy nếu quy chế dùng tới, cấp cảnh báo và các kỳ sau phụ thuộc lịch sử đó. Nếu lần học lại có quy tắc chọn điểm riêng, phải xác định việc sửa điểm lần học trước có làm thay đổi điểm được chọn cho GPA tích lũy hay không.

Không tự đổi cách chọn điểm thành “lấy điểm cao nhất” hoặc “lấy điểm mới nhất”. Đó là quy định của cơ sở và phiên bản chính sách, không phải thuộc tính cố định của học lại.

### Bước 4: Tính lại có đối chiếu

Bản tính cần ghi:

- Kỳ xét, người học, cơ sở và chương trình theo khóa.
- Phiên bản chính sách, quy tắc chuyển tiếp nếu có.
- Phiên bản dữ liệu điểm cũ và mới hoặc bản chụp đủ để tái tính.
- Tập lần đăng ký được tính, bị loại và lý do loại.
- Chỉ số trước/sau, điều kiện bị kích hoạt và cấp cảnh báo trước/sau.
- Kết luận cần giữ nguyên, điều chỉnh hay thu hồi; các kỳ và quyết định liên quan.

Nếu có một thay đổi điểm khác xảy ra trong lúc tính lại, phải phát hiện bản tính đã cũ. Không phê duyệt kết quả dựa trên hỗn hợp điểm cũ và điểm mới.

### Bước 5: Phê duyệt điều chỉnh

Cán bộ có thẩm quyền xem được chênh lệch và căn cứ, không chỉ một nút “đồng ý”. Nếu bị từ chối vì hồ sơ không hợp lệ hoặc thiếu căn cứ, hệ thống lưu rõ lý do và trạng thái; không tự hoàn tác điểm phúc khảo đã có hiệu lực nếu chưa có quyết định riêng.

### Bước 6: Áp dụng và đối soát

Kết quả hiện hành, lịch sử quyết định và việc đồng bộ tới chức năng phụ thuộc phải nhất quán. Một lỗi gửi thông báo không được khiến điểm quay về cũ hoặc sinh thêm quyết định lần hai. Hệ thống cần phân biệt “đã có hiệu lực, chờ thông báo” với “chưa có hiệu lực”.

## 7. Ảnh hưởng đến chuỗi cảnh báo ở các kỳ sau

Giả sử HK2-2026 đã được xét với GPA kỳ 1,80. Theo quy tắc liên tiếp của HV-CS-A-2026.1:

| Thời điểm xét | Kết quả HK1-2026 | Kết quả HK2-2026 |
| --- | --- | --- |
| Trước phúc khảo | GPA 1,70, cảnh báo cấp 1 | GPA 1,80, cảnh báo cấp 2 |
| Sau điều chỉnh hợp lệ | GPA 2,00, cấp 0 | GPA vẫn 1,80 nhưng cảnh báo cấp 1 |

Phúc khảo không làm GPA HK2 đổi, nhưng làm điểm bắt đầu chuỗi cảnh báo thay đổi. Nếu chỉ thu hồi quyết định HK1 mà giữ cấp 2 ở HK2 thì chuỗi không còn đúng theo chính sách giả định.

Trình tự xét lại phải đi theo thứ tự phụ thuộc của các kỳ. Nếu HK2 có một quy chế mới, phần tính cho HK2 phải dùng phiên bản áp dụng cho HK2 và điều khoản chuyển tiếp tương ứng; không ép toàn bộ chuỗi về một phiên bản duy nhất.

Các tác động cần lập danh sách để kiểm tra, nếu CS-A thực sự sử dụng chúng:

| Tác động phụ thuộc | Điều cần kiểm tra |
| --- | --- |
| Giới hạn tín chỉ đăng ký | Gỡ đúng hạn chế do quyết định cũ gây ra; không gỡ hạn chế có căn cứ độc lập |
| Điều kiện học tiếp hoặc xét thôi học | Xét lại bằng hồ sơ và thẩm quyền tương ứng, không tự suy từ một GPA mới |
| Cố vấn học tập | Cập nhật danh sách cần tư vấn và kế hoạch hỗ trợ, không xóa lịch sử đã tư vấn |
| Xét học bổng hoặc tốt nghiệp | Chuyển yêu cầu xét lại nếu còn trong phạm vi cho phép; không tự cấp kết quả |
| Báo cáo học vụ | Phân biệt số liệu đã công bố tại thời điểm cũ với số liệu hiện hành sau điều chỉnh |

Không tự hủy lần đăng ký học lại mà người học đã thực hiện khi còn chịu cảnh báo. Không tự hoàn học phí hoặc cấp suất ở lớp đã đủ chỗ. Những việc này có quy trình và căn cứ riêng.

## 8. Ma trận tình huống nghiệm thu

Bảng dưới dùng chính sách giả định ở phần 3. Khi áp dụng thực tế phải bổ sung các tiêu chí của chính cơ sở.

| Tình huống | Kết quả mong đợi | Bằng chứng cần xem |
| --- | --- | --- |
| Phúc khảo còn đang chấm | Điểm chính thức và quyết định có hiệu lực không đổi | Trạng thái hồ sơ, không có bản ghi điểm chính thức mới |
| Kết luận đã phê duyệt nhưng chưa đến ngày hiệu lực | Có thể chuẩn bị bản tính dự kiến, chưa áp dụng như kết quả chính thức | Thời điểm hiệu lực và trạng thái dự kiến |
| Điểm mới đưa GPA từ 1,70 lên 2,00 | Đề xuất cấp 0; sau phê duyệt, quyết định cũ được điều chỉnh đúng thẩm quyền | Bản tính 20/10, văn bản điều chỉnh, trạng thái hiện hành |
| Điểm tăng nhưng GPA vẫn dưới 2,00 | Giữ kết luận cảnh báo nếu các điều kiện còn nguyên; lưu lần đánh giá lại | Chỉ số mới và lý do không đổi kết luận |
| GPA chính xác 1,995, hiển thị 2,00 | Vẫn dưới ngưỡng theo quy tắc so sánh của ví dụ | Giá trị trước làm tròn và điều kiện so sánh |
| Phúc khảo làm điểm giảm, GPA từ đạt xuống dưới ngưỡng | Xử lý cảnh báo theo cùng chính sách và quyền điều chỉnh; không chỉ hỗ trợ chiều tăng điểm | Kết luận hợp lệ, bản tính và luồng phê duyệt |
| Sửa lần thi của kỳ cũ có một lần đăng ký học lại ở kỳ mới | Chỉ sửa đúng lần thi; tác động tích lũy theo quy tắc chọn điểm được cấu hình | Hai lần đăng ký tách biệt và căn cứ chọn điểm |
| Nhận lại cùng kết luận PK-0081 | Không nhân đôi điểm, quyết định hoặc thông báo | Cùng phiên bản kết luận chỉ có một tác động nghiệp vụ tương ứng |
| Một kết luận mới thay thế kết luận cũ | Dùng kết luận có hiệu lực đúng thứ tự; không để bản cũ đến muộn ghi đè bản mới | Chuỗi thay thế, thời điểm hiệu lực, phiên bản dữ liệu |
| Lỗi đồng bộ cổng người học sau khi điều chỉnh có hiệu lực | Hồ sơ điều chỉnh không bị mất; hiển thị trạng thái chờ và có thể xử lý lại an toàn | Nhật ký đồng bộ và kết quả đối soát sau thử lại |
| Có hai thay đổi điểm đồng thời | Không công bố bản tính đã lỗi thời; kết quả cuối dựa trên tập điểm nhất quán | Phiên bản đầu vào trước khi phê duyệt |
| Người không có quyền điều chỉnh cố thao tác | Bị từ chối; điểm hợp lệ và quyết định không bị sửa trái quyền | Vai trò, phạm vi cơ sở, nhật ký truy cập |

Ở tình huống sát ngưỡng 1,995, bộ dữ liệu chi tiết phải tạo được đúng giá trị đó theo thang điểm và độ chính xác mà CS-A cho phép. Nếu bảng chuyển đổi điểm của cơ sở không thể sinh giá trị này, chọn một giá trị sát ngưỡng khác có thể tái tạo, không dựng một đầu vào bất khả thi.

Nếu mẫu số GPA bằng 0, không chia cho 0 và không mặc định “không cảnh báo”. Cần trạng thái chưa đủ căn cứ hoặc quy tắc riêng của chính sách đã được xác nhận.

## 9. Đối chiếu lịch sử và hiện tại

Một hồ sơ đạt yêu cầu phải trả lời được hai câu hỏi khác nhau:

1. **Tại ngày ban hành ban đầu, vì sao SV017 bị cảnh báo?**  
   Bằng tập điểm cũ, GPA 1,70, chính sách HV-CS-A-2026.1 và CB-HK1-SV017-v1.
2. **Hiện tại, vì sao SV017 không còn bị cảnh báo ở HK1?**  
   Bằng PK-0081 đã có hiệu lực, điểm mới, GPA 2,00 và quyết định điều chỉnh liên kết với bản gốc.

Không chỉnh nội dung văn bản đã ký để trông như SV017 chưa từng bị cảnh báo. Không xóa dòng lịch sử để làm báo cáo “sạch”. Cũng không để màn hình hiện hành tiếp tục trình bày quyết định hết hiệu lực như đang áp dụng.

Cần tách thời điểm điểm mới có hiệu lực về mặt nghiệp vụ với thời điểm hệ thống nhận và ghi nhận kết luận. Sự khác nhau này giải thích được vì sao một quyết định ban hành trước khi nhận phúc khảo có căn cứ lúc đó nhưng sau này phải điều chỉnh.

Quyền xem cũng cần tách theo nhiệm vụ. Người học được xem hồ sơ và kết quả của mình; cán bộ đào tạo xem phạm vi được phân công. Bằng chứng chấm thi hoặc nhận xét chuyên môn không tự xuất hiện trong thông báo cảnh báo nếu không được phép công bố.

## 10. Điều kiện kết thúc và các lỗi không được chấp nhận

### Điều kiện kết thúc

Một đợt nghiệm thu chỉ có thể kết luận chuỗi xử lý hoàn tất khi:

- Điểm sau phúc khảo được ghi đúng đối tượng, có phê duyệt và hiệu lực rõ ràng.
- Chỉ số và kết luận học vụ tái tính được từ dữ liệu đã lưu.
- Quyết định cũ và mới liên kết đầy đủ, không có hai trạng thái hiệu lực mâu thuẫn trong cùng phạm vi.
- Các kỳ phụ thuộc đã được xử lý, hoặc có danh sách phần việc chờ được cơ sở chấp thuận với người chịu trách nhiệm rõ ràng.
- Các hạn chế phụ thuộc đã được áp dụng/gỡ đúng căn cứ; quyền lợi chưa thể khôi phục tự động đã chuyển sang quy trình xử lý phù hợp.
- Thông báo và dữ liệu các kênh đã đối soát, hoặc hiển thị rõ lỗi còn tồn tại và phương án xử lý.
- Xử lý lại cùng một sự kiện không tạo tác động lặp, và kết luận cũ không thể ghi đè kết luận mới hơn.

Nếu còn quyết định kỳ sau chưa được xét lại, chỉ được nghiệm thu phần đã hoàn tất theo phạm vi được duyệt, không tuyên bố toàn bộ chuỗi đã xong.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Sửa mọi điểm cùng mã học phần | Dùng khóa người học + học phần làm lẫn lần học trước và lần học lại | Sai: sửa cả DK-1042 và DK-2099. Đúng: truy PK-0081 → THI-1042-01 → DK-1042, giữ DK-2099 nguyên trạng |
| Sửa điểm thành phần rồi coi là điểm học phần mới | Bỏ qua trọng số, làm tròn hoặc bảng chuyển đổi nên GPA sai | Tính lại theo công thức áp dụng cho lớp; lưu cả điểm thành phần và điểm học phần chính thức trước/sau, kể cả khi thang 4 không đổi |
| So ngưỡng bằng GPA hiển thị | Giá trị 1,995 hiển thị 2,00 có thể bị coi nhầm là đạt | Theo HV-CS-A-2026.1, so giá trị trước làm tròn với 2,00; ghi riêng số dùng để so và số trình bày |
| Dùng quy chế mới nhất cho mọi kỳ | Không lưu phiên bản và điều khoản chuyển tiếp nên xét sai kỳ cũ | Lưu chính sách áp dụng từng kỳ, căn cứ hồi tố nếu có; tái dựng kỳ gốc theo đúng phiên bản được phép |
| Xóa cảnh báo cũ khi bản tính ra cấp 0 | Nhập kết quả tính với hiệu lực pháp lý nội bộ, mất lịch sử quyết định | Giữ v1; lập hồ sơ điều chỉnh/thu hồi có thẩm quyền, chỉ đổi trạng thái hiện hành khi văn bản mới có hiệu lực |
| Gỡ tất cả hạn chế đăng ký | Chỉ nhìn nhãn cảnh báo, bỏ qua căn cứ độc lập nên cấp quyền sai | Liệt kê từng hạn chế và căn cứ; chỉ cập nhật phần bị tác động, kiểm tra lại giới hạn theo cấp mới |
| Chỉ sửa kỳ có phúc khảo | Không xét quan hệ liên tiếp nên HK2 vẫn giữ cấp 2 dù chuỗi đã ngắt | Lập danh sách kỳ phụ thuộc và xét theo thứ tự; ở ví dụ, HK1 cấp 0 kéo HK2 về cấp 1, không đổi GPA HK2 |
| Gửi “đã thu hồi” từ hồ sơ mới đề xuất | Không phân biệt chờ duyệt với có hiệu lực, gây hiểu nhầm quyền đăng ký | Chỉ công bố thu hồi sau phê duyệt và hiệu lực; lỗi thông báo được thử lại riêng, không sinh quyết định mới |

## Bài thực hành

Bốn bài là các ca độc lập, không cộng dồn người học hoặc thay đổi điểm giữa các bài. Nếu không ghi khác, dùng CS-A, chương trình CNTT-K2025-v1 và HV-CS-A-2026.1; ngưỡng GPA < 2,00, cấp cảnh báo theo chuỗi kỳ liên tiếp như phần 3.

### Bài 1 — Tính lại có trọng số

SV021 có ba lần đăng ký hợp lệ trong HK1-2026: DK-2101 có 2 tín chỉ, điểm 1,0; DK-2102 có 3 tín chỉ, điểm 2,0; DK-2103 có 5 tín chỉ, điểm 2,0. Kỳ trước không có cảnh báo. Kết luận phúc khảo đã phê duyệt, có hiệu lực cho đúng lần thi của DK-2101 làm điểm học phần chính thức từ 1,0 lên 2,0; hai điểm còn lại không đổi. Quyết định cảnh báo cấp 1 cũ đã ban hành, hồ sơ điều chỉnh chưa duyệt.

**Đầu ra:** Tính GPA trước/sau, cấp đề xuất và trạng thái có hiệu lực; chỉ ra vì sao mẫu số không đổi sau phúc khảo.

### Bài 2 — Không đủ căn cứ tính

SV022 ở HK1-2026 có DK-2201 và DK-2202, mỗi lần 3 tín chỉ. Cả hai chưa có điểm học phần chính thức; một hồ sơ phúc khảo mới là dự thảo, chưa được phê duyệt. Không có lần đăng ký nào khác thuộc tập xét và cơ sở chưa quy định kết luận cảnh báo cho tập tín chỉ bằng 0.

**Đầu ra:** Xác định điểm nào được sửa, tổng tín chỉ thuộc tập GPA, trạng thái kết quả tính và hai loại bằng chứng cần bổ sung. Có được gán GPA = 0 hoặc “không cảnh báo” không? Giải thích.

### Bài 3 — Kết luận đến ngược thứ tự và bản tính lỗi thời

SV023 có DK-2301: 3 tín chỉ, điểm 1,0; DK-2302: 3 tín chỉ, điểm 2,0; DK-2303: 4 tín chỉ, điểm 2,0; kỳ trước không cảnh báo. PK-0320-v1 đã có hiệu lực đổi điểm DK-2301 từ 1,0 lên 2,0; bản tính A dùng tập điểm phiên bản 8, GPA 2,00, đề xuất cấp 0 và đang chờ duyệt. Sau đó PK-0320-v2 được phê duyệt, có hiệu lực và ghi rõ thay thế v1; điểm DK-2301 chính thức là 1,5, tạo tập điểm phiên bản 9. Ngay sau đó hệ thống nhận lại v1 rồi nhận lặp v2. Quyết định cảnh báo cấp 1 cũ chưa được điều chỉnh.

**Đầu ra:** Tính kết quả từ phiên bản 9; lập bảng xử lý ba đầu việc: duyệt A, nhận lại v1, nhận lặp v2. Nêu bằng chứng để ngăn ghi đè và tác động lặp, đồng thời giữ được lịch sử.

### Bài 4 — Tổng hợp chuỗi cảnh báo và giới hạn đăng ký

Giữ nguyên dữ kiện SV017, CS-A và HV-CS-A-2026.1. Giả sử:

- Cảnh báo HK1 cấp 1 và HK2 cấp 2 đã được ban hành.
- GPA HK2 là 1,80, không có thay đổi điểm ở HK2.
- PK-0081 đã có hiệu lực, đưa điểm CTDL của DK-1042 từ 1,0 lên 2,0.
- Hệ thống đã tính được GPA HK1 là 2,00, nhưng chưa có người có thẩm quyền phê duyệt điều chỉnh hai quyết định.
- Chức năng đăng ký đang áp dụng một hạn chế do cảnh báo và một hạn chế độc lập khác vẫn hợp lệ.

**Đầu ra:** Lập bảng đề xuất cho HK1/HK2; xác định trạng thái được hiển thị trước phê duyệt, phạm vi gỡ hạn chế sau phê duyệt và bộ hồ sơ lưu để giải thích quyết định cũ, tránh tác động lặp khi nhận lại PK-0081.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Trước sửa: (2 × 1,0 + 3 × 2,0 + 5 × 2,0) / 10 = 18/10 = 1,80, cấp 1. Sau sửa: (2 × 2,0 + 3 × 2,0 + 5 × 2,0) / 10 = 20/10 = 2,00, đề xuất cấp 0 vì bằng ngưỡng không phải nhỏ hơn ngưỡng. Quyết định cũ vẫn hiệu lực cho tới khi điều chỉnh được duyệt và có hiệu lực; màn hình phải tách phần đề xuất. Tổng tín chỉ vẫn là 10 vì sửa điểm trong DK-2101, không tạo thêm lần đăng ký.

**Bài 2.** Chưa sửa điểm chính thức: dự thảo phúc khảo không phải kết luận có hiệu lực. Tổng tín chỉ thuộc tập GPA là 0, khác tổng 6 tín chỉ đã đăng ký; không được chia cho 0, tự gán GPA = 0 hay suy thành không cảnh báo. Lưu trạng thái chưa đủ căn cứ và chuyển cán bộ xử lý. Cần (1) kết luận có phê duyệt, hiệu lực và liên kết lần thi/lần đăng ký cùng điểm chính thức sau tổng hợp; (2) xác nhận chính sách của CS-A về trường hợp chưa có tín chỉ đủ điều kiện xét và phạm vi/đợt xét tương ứng. Thiếu cả dữ liệu lẫn quy tắc thì không tự đặt kết luận học vụ.

**Bài 3.** Phiên bản 9 cho GPA = (3 × 1,5 + 3 × 2,0 + 4 × 2,0) / 10 = 18,5/10 = 1,85, đề xuất cấp 1 do kỳ trước không cảnh báo.

| Đầu việc | Xử lý và lý do |
| --- | --- |
| Duyệt bản tính A | Chặn duyệt bản tính lỗi thời dùng phiên bản 8; tính lại từ phiên bản 9 và lưu việc đánh giá lại. Không lập văn bản thu hồi dựa trên GPA 2,00 đã mất căn cứ |
| Nhận lại v1 | Không ghi điểm 2,0 trở lại vì v1 đã bị v2 thay thế; lưu kết quả tiếp nhận bản cũ, không xóa v1 khỏi lịch sử |
| Nhận lặp v2 | Nếu phiên bản 9 đã phản ánh v2, xác nhận tác động đã áp dụng và chỉ tiếp tục đầu việc còn thiếu; không cộng điểm hoặc sinh bản điều chỉnh/thông báo lặp |

Bằng chứng gồm mã hồ sơ và phiên bản kết luận, liên kết v2 thay thế v1, hiệu lực, định danh lần thi/lần đăng ký, phiên bản tập điểm và bản tính, dấu vết đã áp dụng từng tác động. Quyết định cấp 1 cũ vẫn đang hiệu lực; kết quả tính lại cũng đề xuất cấp 1 nên lưu đánh giá cùng lý do giữ nguyên, không bắt buộc tạo một văn bản mới chỉ vì đã nhận phúc khảo.

**Bài 4.** Kết quả đề xuất:

| Kỳ | GPA mới | Cấp đề xuất | Lý do |
| --- | ---: | ---: | --- |
| HK1-2026 | 2,00 | 0 | Không nhỏ hơn 2,00 nên ngắt chuỗi |
| HK2-2026 | 1,80 | 1 | Vẫn dưới ngưỡng, nhưng chuỗi bắt đầu lại từ HK2 |

Chưa được hiển thị “không còn cảnh báo” như trạng thái có hiệu lực khi chưa duyệt điều chỉnh; phải tách đề xuất khỏi quyết định đang áp dụng. Sau phê duyệt có hiệu lực, chỉ thay đổi hạn chế có căn cứ là quyết định đã điều chỉnh; hạn chế độc lập vẫn còn. Cần đối chiếu giới hạn tương ứng cấp cảnh báo hiện hành, không mặc định mọi hạn chế do cảnh báo đều biến mất.

Lưu kết luận và phiên bản PK-0081, liên kết lần thi/lần đăng ký, điểm trước/sau, tập điểm và chính sách dùng để tính, các bản tính HK1/HK2, chuỗi quyết định thay thế, người phê duyệt, thời điểm hiệu lực và kết quả đồng bộ/thông báo. Cùng một phiên bản kết luận không được tạo lại tác động đã áp dụng; nhờ lịch sử này có thể giải thích vì sao quyết định cũ đúng theo dữ liệu lúc ban hành.

</details>

## Câu hỏi tự kiểm tra

1. Học phần, lớp học phần, lần đăng ký và lần thi khác nhau thế nào khi truy một kết luận phúc khảo?
2. Vì sao điểm thi tăng nhưng kết luận cảnh báo có thể giữ nguyên dù xử lý hoàn toàn hợp lệ?
3. Quy chế mới ban hành có mặc nhiên áp dụng cho kỳ học cũ đang được xét lại không?
4. Vì sao cần lưu cả thời điểm hiệu lực nghiệp vụ lẫn thời điểm hệ thống nhận kết luận?
5. Nếu điều chỉnh cảnh báo làm người học đủ điều kiện học tiếp, có được bỏ qua tiên quyết, trùng lịch hoặc cấp luôn suất cuối của lớp không?
6. Dữ liệu công nhận tín chỉ có thể được đưa vào GPA giống một lần học lại mà không cần căn cứ riêng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Học phần** là đơn vị kiến thức; **lớp học phần** là lần mở trong một kỳ; **lần đăng ký** nối một người học với lớp đó; **lần thi** là một lần đánh giá thuộc lần đăng ký. Phải theo đầy đủ liên kết vì cùng học phần có thể được học lại và thi nhiều lần; chỉ mã học phần không đủ định vị điểm cần sửa.
2. Điểm thi có thể bị triệt tiêu khác biệt khi tổng hợp, làm tròn hoặc đổi thang; GPA có thể tăng nhưng vẫn dưới ngưỡng, hoặc một tiêu chí cảnh báo khác vẫn vi phạm. Vì vậy phải kiểm tra từng tầng kết quả và toàn bộ điều kiện của chính sách, không suy từ chiều tăng điểm.
3. Không. Cần chính sách áp dụng cho kỳ gốc và điều khoản chuyển tiếp/hồi tố hợp lệ của cơ sở. Dùng bản mới nhất chỉ vì đang xét lại hôm nay sẽ làm sai căn cứ của kỳ cũ.
4. Hai mốc giải thích được điểm mới áp dụng cho giai đoạn nào và hệ thống biết nó từ lúc nào. Nhờ đó có thể tái dựng quyết định được ban hành trước khi nhận kết luận và lý do phải điều chỉnh sau đó, thay vì coi lịch sử cũ là dữ liệu sai cần xóa.
5. Không. Phải kiểm chứng tiên quyết bằng chương trình áp dụng cho khóa và điểm chính thức mới; kiểm tra lịch, sức chứa và thứ tự danh sách chờ theo quy trình đăng ký riêng. Hai người cùng tranh suất cuối vẫn phải được phân xử theo quy tắc đã duyệt; thay đổi cảnh báo không tạo quyền vượt hàng hoặc tự hủy một lần đăng ký học lại.
6. Không. Công nhận tín chỉ cần quyết định và quy tắc về học phần tương đương, số tín chỉ, thang điểm và việc có tính GPA hay không của đúng cơ sở/chương trình/phiên bản. Không tự tạo một lần thi hay lần đăng ký học lại để hợp thức hóa tín chỉ được công nhận.

</details>

## Checklist nghiệm thu

- [ ] Kết luận phúc khảo có phê duyệt, mốc hiệu lực và quan hệ thay thế rõ; không áp dụng dự thảo hoặc bản cũ đã bị thay thế.
- [ ] Truy đúng lần thi → lần đăng ký → lớp học phần → kỳ học; lần học lại khác không bị ghi đè.
- [ ] Hồ sơ ghi CS-A hoặc cơ sở thực tế, chương trình theo khóa, chính sách từng kỳ và điều khoản chuyển tiếp áp dụng.
- [ ] Điểm học phần được tính lại theo thành phần/trọng số/chuyển thang đúng, số tín chỉ và tập lần đăng ký không bị cộng lặp.
- [ ] GPA trước/sau tái tính được; so ngưỡng dùng độ chính xác theo chính sách, có ca bằng ngưỡng và ca không có tín chỉ đủ điều kiện xét.
- [ ] Các kỳ phụ thuộc được xét theo thứ tự; mỗi cấp cảnh báo mới có căn cứ, không chỉ cập nhật kỳ có điểm đổi.
- [ ] Bản tính có phiên bản dữ liệu đầu vào; một thay đổi điểm mới trước duyệt làm bản tính cũ bị chặn hoặc phải tái tính.
- [ ] Văn bản gốc không bị xóa/sửa nội dung đã ký; quyết định điều chỉnh liên kết bản gốc, đúng thẩm quyền và chỉ một kết quả hiện hành trong cùng phạm vi.
- [ ] Mỗi hạn chế đăng ký có căn cứ riêng; tiên quyết, trùng lịch, sức chứa/danh sách chờ và tín chỉ công nhận không bị bỏ qua vì cảnh báo được điều chỉnh.
- [ ] Nhận lặp kết luận hoặc lỗi thông báo không tạo tác động lặp; lần thử lại có thể chỉ rõ phần việc chưa xong.
- [ ] Cổng người học, hồ sơ và thông báo đã đối soát hoặc có đầu việc chờ được chấp thuận; quyền xem không làm lộ chứng cứ chấm thi ngoài phạm vi.
- [ ] Biên bản kết thúc ghi phạm vi hoàn tất, kết quả trước/sau và trách nhiệm xử lý phần còn chờ; không nghiệm thu toàn chuỗi khi kỳ phụ thuộc chưa xử lý.

## 12. Kết luận

Nghiệm thu phúc khảo tác động cảnh báo không dừng ở việc “điểm đã tăng”. Điều cần chứng minh là **đúng điểm, đúng lần học, đúng kỳ, đúng chính sách của cơ sở, đúng chuỗi quyết định và đúng quyền lợi bị ảnh hưởng**. Kết quả mới phải có thể áp dụng an toàn, trong khi lịch sử cũ vẫn đủ căn cứ để giải thích.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** ([cổng Bộ GDĐT](https://moet.gov.vn/)). Tra cứu phần đánh giá kết quả học tập, xử lý kết quả học tập theo tín chỉ và trách nhiệm cụ thể hóa quy chế của cơ sở; khi triển khai phải đối chiếu bản đang có hiệu lực và văn bản nội bộ áp dụng cho khóa/kỳ.
2. **European Commission — ECTS Users’ Guide 2015** ([cổng giáo dục của Ủy ban châu Âu](https://education.ec.europa.eu/)). Tra cứu phần tích lũy, chuyển đổi và công nhận tín chỉ cùng bảng ghi kết quả học tập để thiết kế bằng chứng trước/sau; không dùng ECTS để thay thế quy định cảnh báo của cơ sở tại Việt Nam.
3. **1EdTech — Comprehensive Learner Record (CLR) Standard 2.0** ([1EdTech](https://www.1edtech.org/)). Tra cứu cách biểu diễn thành tích học tập, đơn vị cấp và dữ liệu kiểm chứng khi chuyển hồ sơ kết quả; tiêu chuẩn hỗ trợ biểu diễn hồ sơ, không tự quyết định thẩm quyền phúc khảo hay điều kiện thu hồi cảnh báo.

Các nguồn trên là khung đối chiếu, không phải căn cứ cho ngưỡng 2,00 hoặc quy tắc cấp cảnh báo giả định của CS-A. Hồ sơ nghiệm thu triển khai thực tế vẫn phải đính kèm quy chế học vụ, quy trình phúc khảo và quy định điều chỉnh quyết định đúng phiên bản của cơ sở; không dùng văn bản nội bộ chưa được xác nhận.
