# Đổi đề tài, đổi nơi thực tập và gia hạn thực hiện

> **Trọng tâm bài học:** Phân tích hồ sơ thay đổi thực tập/khóa luận từ đề nghị đến khi kế hoạch mới thực sự có hiệu lực, bao gồm ảnh hưởng đến thời lượng, chỗ hướng dẫn và lịch đánh giá. **Nguyên tắc cốt lõi:** Chỉ áp dụng phần thay đổi đã đủ điều kiện và thẩm quyền theo chương trình của đúng khóa, đúng phiên bản chính sách; không ghi đè lịch sử hoặc biến gia hạn thành một lần đăng ký/lần thi mới.

## Mục tiêu học tập

- Phân biệt đổi đề tài, đổi nơi, gia hạn kế hoạch với học lại, phúc khảo và công nhận tín chỉ.
- Xác định hồ sơ, thẩm quyền và mốc hiệu lực của từng thành phần thay đổi.
- Tính tổng ngày gia hạn và số giờ còn thiếu từ hạn gốc và quyết định công nhận.
- Kiểm chứng kế hoạch mới với chương trình của khóa, xung đột lịch, suất hướng dẫn và trạng thái lần đánh giá.
- Thiết kế kết quả áp dụng đồng bộ có lưu phiên bản, bằng chứng và nhánh xử lý thất bại.

## 1. Phạm vi và kết quả cần đạt

Trong **BUSINESS_DOMAIN_EDUCATION**, đổi đề tài, đổi nơi thực tập và gia hạn là các nghiệp vụ điều chỉnh một kế hoạch đào tạo đang được thực hiện. Chúng liên quan đến người học, đơn vị tiếp nhận, người hướng dẫn, tiến độ, đánh giá và xét hoàn thành học phần. Bài này nằm trong chương **Thực tập và khóa luận**, tập trung vào cách mô hình hóa đúng những thay đổi đó, không nhắc lại kỹ thuật BA cơ bản.

Các hạn nộp, mức gia hạn và thẩm quyền trong bài là **quy tắc học tập giả định**, không phải quy định chung của các trường. Khi áp dụng, phải thay bằng chính sách có hiệu lực của đúng cơ sở đào tạo, đơn vị phụ trách, chương trình và khóa tuyển sinh.

## 2. Xác định đúng đối tượng đang thay đổi

Một yêu cầu “đổi thực tập” có thể tác động tới nhiều đối tượng khác nhau. Nếu gộp chúng thành một bản ghi duy nhất, hệ thống dễ ghi đè lịch sử hoặc vô tình tạo thêm nghĩa vụ học vụ.

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ |
|---|---|---|
| Học phần | Thành phần của chương trình, có mã, tín chỉ, chuẩn đầu ra và điều kiện tham gia | TT401, Thực tập tốt nghiệp, 4 tín chỉ |
| Lớp học phần | Lần tổ chức học phần trong một kỳ học, có đơn vị quản lý và giới hạn tiếp nhận | TT401-A, kỳ HK2-2026 |
| Kỳ học | Khung thời gian học vụ để tổ chức đăng ký, học tập và đánh giá | HK2-2026 |
| Lần đăng ký học phần | Việc một người học được ghi nhận theo học một học phần trong một lần cụ thể | DK-582 của người học SV-218 |
| Kế hoạch thực hiện | Đề tài, địa điểm, đơn vị tiếp nhận, người hướng dẫn và tiến độ của lần đăng ký | KH-582, phiên bản 1 |
| Lần thi/lần đánh giá | Một lần đánh giá được trường định danh, có lịch, kết quả và trạng thái riêng | DG-582-01, đợt bảo vệ lần đầu |

Với học phần thực tập hoặc khóa luận, có trường dùng bảo vệ, báo cáo, đánh giá quá trình hoặc kết hợp nhiều thành phần thay vì một bài thi. Cần làm rõ cách cơ sở đó định nghĩa **lần thi/lần đánh giá**, không tự xem mỗi lần sửa báo cáo là một lần thi mới.

### 2.1. Ba nghiệp vụ có bản chất khác nhau

- **Đổi đề tài:** thay đối tượng nghiên cứu, sản phẩm, phạm vi hoặc chuẩn đầu ra dự kiến. Một sửa lỗi chính tả trong tên đề tài không nhất thiết là đổi đề tài; ngưỡng phân loại phải có trong chính sách.
- **Đổi nơi thực tập:** thay đơn vị tiếp nhận hoặc địa điểm thực hiện. Chuyển phòng ban trong cùng doanh nghiệp có thể là điều chỉnh nội bộ hoặc một yêu cầu đổi nơi, tùy quy định và mức thay đổi công việc.
- **Gia hạn:** thay hạn hoàn thành được phép của một kế hoạch. Gia hạn không mặc nhiên mở thêm kỳ học, giữ chỗ trong lớp khác, tạo lần thi mới hoặc cho phép học lại.

Một yêu cầu có thể gồm cả ba thành phần. Phải lưu từng thành phần và kết quả của nó, thay vì chỉ có một trường “nội dung thay đổi”.

### 2.2. Những điều không được suy diễn

Được đổi nơi không có nghĩa là:

- Toàn bộ thời lượng tại nơi cũ được công nhận.
- Hợp đồng, cam kết bảo mật hoặc nghĩa vụ bàn giao tại nơi cũ tự chấm dứt.
- Đề tài cũ vẫn phù hợp với công việc mới.
- Người hướng dẫn mới đã đồng ý nhận.
- Mốc bảo vệ, lần đăng ký và học phí tự động thay đổi.

Tương tự, được gia hạn kế hoạch không đồng nghĩa đã đạt học phần hoặc đủ điều kiện xét tốt nghiệp.

## 3. Gắn quyết định với chương trình và phiên bản chính sách

Một kiểm tra hợp lệ cần biết ít nhất:

1. Cơ sở đào tạo và đơn vị có thẩm quyền.
2. Chương trình đào tạo được áp dụng cho người học.
3. Khóa tuyển sinh và phiên bản chương trình tương ứng.
4. Học phần, lớp học phần, kỳ học, lần đăng ký đang xét.
5. Bộ chính sách điều chỉnh thực tập/khóa luận và thời điểm hiệu lực.
6. Quy tắc chuyển tiếp khi chính sách thay đổi giữa quá trình xử lý.

Có thể lưu căn cứ trên hồ sơ như sau:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Cơ sở đào tạo | Trường Minh Hải, giả định |
| Đơn vị học thuật | Khoa Công nghệ |
| Chương trình áp dụng | CNTT-K2023-v2 |
| Khóa tuyển sinh | 2023 |
| Học phần | TT401 |
| Lần đăng ký | DK-582 |
| Chính sách xử lý | MH-TT-2026.1 |
| Căn cứ chọn phiên bản | Ngày nộp hồ sơ đầy đủ, theo điều khoản chuyển tiếp của chính sách |

Không phải trường nào cũng chọn phiên bản chính sách theo ngày nộp. Có nơi dùng ngày tiếp nhận hợp lệ, ngày phê duyệt hoặc áp dụng chuyển tiếp riêng cho từng nhóm. Hệ thống phải triển khai đúng quy tắc đã được xác nhận, đồng thời lưu căn cứ chọn phiên bản.

Khi hồ sơ kéo dài qua ngày chính sách mới có hiệu lực:

- Không âm thầm chạy lại hồ sơ theo bộ quy tắc mới.
- Xác định hồ sơ có thuộc diện chuyển tiếp hay không.
- Nếu phải đánh giá lại, lưu phiên bản cũ, phiên bản mới, kết quả thay đổi và người xác nhận.
- Giữ nguyên căn cứ của quyết định đã ban hành, trừ khi có một quyết định điều chỉnh hợp lệ.

Một quy tắc “gia hạn tối đa 30 ngày” không đủ để triển khai nếu chưa biết: ngày lịch hay ngày làm việc, tính từ hạn nào, cộng dồn thế nào, giới hạn tuyệt đối ra sao và trường hợp đặc biệt do ai quyết định.

## 4. Bộ dữ kiện thực hành thống nhất

Các ví dụ trong bài dùng **Trường Minh Hải** và chính sách giả định **MH-TT-2026.1**. Đây là dữ kiện bài tập, không đại diện cho cơ sở đào tạo có thật.

### 4.1. Tình trạng ban đầu

| Dữ kiện | Giá trị |
|---|---|
| Người học | SV-218, chương trình CNTT-K2023-v2 |
| Học phần/lớp | TT401 / TT401-A |
| Kỳ học | HK2-2026 |
| Lần đăng ký | DK-582, đang thực hiện |
| Kế hoạch hiện hành | KH-582-v1 |
| Đề tài | Theo dõi thiết bị phòng thực hành |
| Đơn vị tiếp nhận | Công ty An Bình, giả định |
| Hạn hoàn thành ban đầu | 31/05/2026 |
| Thời lượng phải được công nhận | 240 giờ |
| Thời lượng đã thực hiện có xác nhận | 120 giờ |
| Người hướng dẫn trường | GV-32 |
| Lần đánh giá | Chưa bắt đầu; lịch dự kiến 10/06/2026 |

### 4.2. Quy tắc giả định dùng trong bài

| Mã | Nội dung |
|---|---|
| R1 | Đổi nơi hoặc thay đổi lớn đề tài phải được khoa phê duyệt trước khi kế hoạch mới có hiệu lực. Thời điểm hiệu lực không sớm hơn lúc phê duyệt. |
| R2 | Công việc và đề tài mới phải đáp ứng chuẩn đầu ra của TT401 trong CNTT-K2023-v2; người hướng dẫn trường và đơn vị tiếp nhận mới phải xác nhận phần thuộc trách nhiệm của mình. |
| R3 | Giờ tại nơi cũ chỉ được đưa vào tổng giờ được công nhận khi có xác nhận và quyết định công nhận phần công việc đó. Không tính một khoảng thời gian hai lần. |
| R4 | Hồ sơ thông thường phải nộp đầy đủ không muộn hơn 20/05/2026. Sau hạn chỉ được tiếp nhận theo luồng ngoại lệ có căn cứ. |
| R5 | Tổng số ngày gia hạn thông thường không quá 30 ngày lịch so với hạn ban đầu 31/05/2026; hạn sau điều chỉnh không quá 30/06/2026. Các lần gia hạn trước không bị xóa khỏi mức đã sử dụng. |
| R6 | Khoa phê duyệt thay đổi chuyên môn. Đơn vị quản lý đào tạo có thẩm quyền phê duyệt gia hạn. Nếu hồ sơ gồm cả hai thì cần đủ hai kết quả theo thứ tự xử lý đã quy định. |
| R7 | Gia hạn không tự đổi lớp, kỳ học hoặc lần đăng ký. Nếu không còn đáp ứng điều kiện của lần đăng ký hiện tại, phải chuyển sang quy trình xử lý học vụ riêng. |
| R8 | Sau khi lần đánh giá đã bắt đầu, hồ sơ không đi theo luồng điều chỉnh thông thường. Sai sót hoặc nhu cầu thay đổi phải được đơn vị có thẩm quyền phân loại và quyết định cách xử lý. |
| R9 | Với hồ sơ yêu cầu áp dụng đồng bộ, chỉ áp dụng kế hoạch mới khi toàn bộ thành phần được duyệt và đủ điều kiện. Không áp dụng một phần bằng suy đoán. |

Quy tắc giả định còn yêu cầu kiểm tra xung đột lịch học, lịch thực tập và lịch đánh giá trước khi áp dụng. Đợt đánh giá sau chỉ là phương án cho tới khi có lịch chính thức và đủ điều kiện tham gia.

## 5. Quy trình từ đề nghị đến áp dụng

### Bước 1: Ghi nhận yêu cầu và bản kế hoạch gốc

Người học chọn đúng lần đăng ký. Hồ sơ phải ghi rõ:

- Loại thay đổi, lý do và phần nội dung bị ảnh hưởng.
- Kế hoạch hiện tại được tham chiếu bằng mã và phiên bản.
- Đề xuất đề tài mới, nơi mới, khoảng thời gian mới, hạn mới.
- Các thành phần bắt buộc phải đi cùng nhau.
- Chứng cứ, xác nhận và đề xuất công nhận công việc đã làm.
- Ảnh hưởng dự kiến đến đánh giá và tốt nghiệp, nếu đã biết.

Hệ thống giữ nguyên kế hoạch đang hiệu lực khi người học mới lưu nháp hoặc gửi yêu cầu.

### Bước 2: Kiểm tra tiếp nhận

Bộ phận phụ trách kiểm tra quyền nộp, hồ sơ đầy đủ, thời hạn, trạng thái học tập và trạng thái lần đánh giá. Cần phân biệt:

- **Thiếu hồ sơ:** yêu cầu bổ sung, chưa đủ căn cứ thẩm định.
- **Không thuộc luồng thông thường:** chuyển phân loại ngoại lệ hoặc trả kết quả có lý do theo chính sách.
- **Không đủ điều kiện:** có kết luận rõ ràng dựa trên quy tắc, không chỉ báo “không hợp lệ”.

Lưu riêng ngày gửi lần đầu và ngày hồ sơ được xác định đầy đủ. Chúng phục vụ các quy tắc khác nhau và không được ghi đè cho nhau.

### Bước 3: Thẩm định chuyên môn và khả năng tiếp nhận

Người hướng dẫn/khoa đánh giá:

- Đề tài mới có còn đạt chuẩn đầu ra không.
- Phần đã làm có thể sử dụng tiếp hay phải thực hiện lại.
- Nơi mới có nhiệm vụ, người hướng dẫn và điều kiện phù hợp không.
- Tổng tiến độ có khả thi với số giờ còn thiếu không.
- Số chỗ tiếp nhận, năng lực hướng dẫn và giới hạn an toàn có đáp ứng không.

Xác nhận của doanh nghiệp là đầu vào nghiệp vụ, không thay thế quyết định học vụ của trường.

### Bước 4: Thẩm định tiến độ và ảnh hưởng học vụ

Đơn vị quản lý đào tạo kiểm tra hạn mới, mức gia hạn đã dùng, lịch đánh giá, học phần song song và khả năng hoàn thành chương trình. Nếu phải xử lý học phí hoặc học lại, hồ sơ chỉ ghi nhận nhu cầu chuyển tiếp cho quy trình tương ứng; không tự tạo khoản thu hay lần đăng ký mới nếu chưa có căn cứ.

### Bước 5: Ra quyết định

Quyết định cần chỉ rõ:

- Chấp thuận/từ chối từng thành phần.
- Nội dung được duyệt khác gì so với đề nghị.
- Điều kiện phải hoàn thành trước khi áp dụng.
- Ngày hiệu lực, người ký, căn cứ chính sách.
- Phần công việc/giờ được công nhận và phần không được công nhận.
- Những nghĩa vụ hoặc quy trình vẫn còn mở.

“Duyệt có điều kiện” phải có điều kiện đo được, người xác nhận và hạn thực hiện. Ví dụ: có văn bản tiếp nhận trước 17:00 ngày 21/05, không dùng câu mơ hồ “bổ sung sau”.

### Bước 6: Áp dụng và đồng bộ kết quả

Chỉ chuyển sang **đã áp dụng** khi kế hoạch hiệu lực đã được cập nhật nhất quán. Sau đó mới thực hiện các cập nhật phụ thuộc như phân công hướng dẫn, lịch, thông báo và nhiệm vụ bàn giao.

Nếu quyết định đã được ban hành nhưng cập nhật thất bại, phải hiển thị “đã duyệt, chưa áp dụng” và đưa vào xử lý. Không báo hoàn tất chỉ vì đã có chữ ký.

## 6. Thiết kế trạng thái mà không trộn quyết định với thực hiện

Một mô hình đơn giản cho hồ sơ:

```mermaid
flowchart TD
    A["Nháp, tham chiếu kế hoạch gốc"] --> B["Đã nộp"]
    B --> C{"Đủ hồ sơ và thuộc luồng thông thường?"}
    C -->|Thiếu hồ sơ| D["Chờ bổ sung"]
    D --> B
    C -->|Cần ngoại lệ| E["Phân loại và chuyển đúng thẩm quyền"]
    C -->|Có| F["Thẩm định chuyên môn và tiến độ"]
    F --> G["Phê duyệt từng thành phần"]
    G -->|Bị từ chối| H["Ghi kết quả, không tự đổi kế hoạch"]
    G -->|Đủ phê duyệt| I["Đã duyệt, chờ áp dụng"]
    I --> J{"Phiên bản, xác nhận, chỗ và lịch còn hợp lệ?"}
    J -->|Không| K["Chờ xử lý điều kiện hoặc thẩm định lại"]
    K --> F
    J -->|Có| L["Áp dụng đồng bộ, lưu kế hoạch mới"]
    L --> M["Ghi kết quả và gửi thông báo đúng phạm vi"]
```

Các kết thúc khác gồm: bị từ chối, người học rút yêu cầu, hết hiệu lực theo chính sách, hoặc quyết định bị thay thế bằng quyết định mới.

Không dùng một trạng thái cho tất cả đối tượng:

| Đối tượng | Ví dụ trạng thái riêng |
|---|---|
| Hồ sơ | Chờ bổ sung |
| Thành phần gia hạn | Đã được đơn vị đào tạo chấp thuận |
| Thành phần đổi nơi | Chưa có xác nhận tiếp nhận |
| Kế hoạch mới | Chưa hiệu lực |
| Kế hoạch cũ | Đang hiệu lực |
| Lần đăng ký | Đang thực hiện |
| Lần đánh giá | Chưa bắt đầu |

Hồ sơ có thể đang chờ bổ sung trong khi lần đăng ký vẫn tiếp tục thực hiện. “Rút hồ sơ thay đổi” không đồng nghĩa “rút học phần”.

Sau khi áp dụng, không cho người học sửa trực tiếp kế hoạch mới như một bản nháp. Muốn điều chỉnh tiếp phải tạo yêu cầu mới tham chiếu phiên bản đang có hiệu lực. Hủy hoặc đảo một quyết định đã áp dụng cũng phải có căn cứ, thẩm quyền và lưu lịch sử; không xóa dấu vết.

## 7. Quy tắc riêng cho từng loại thay đổi

### 7.1. Đổi đề tài

Cần xác định trường đang quản lý:

- Tên đề tài hiển thị.
- Mục tiêu, phạm vi và sản phẩm.
- Chuẩn đầu ra được đáp ứng.
- Dữ liệu được phép sử dụng và điều kiện bảo mật.
- Người hướng dẫn và tiêu chí đánh giá.

Nếu người học chỉ sửa tên cho rõ nhưng không đổi nội dung, có thể dùng luồng hiệu chỉnh theo chính sách. Nếu đổi từ xây dựng hệ thống sang khảo sát tổ chức, phải thẩm định lại mức phù hợp, không coi là đổi tên.

Sản phẩm và nhật ký cũ được giữ làm bằng chứng quá trình. Việc sử dụng lại kết quả phải được chấp thuận nếu ảnh hưởng cách đánh giá. Không tự chuyển điểm quá trình của đề tài cũ sang đề tài mới.

### 7.2. Đổi nơi thực tập

Tách **đơn vị tiếp nhận** khỏi **địa điểm làm việc** và **bộ phận thực tập**. Công ty có nhiều chi nhánh hoặc làm việc kết hợp có thể cần những thuộc tính khác nhau.

Dữ kiện quan trọng gồm ngày kết thúc tại nơi cũ, ngày bắt đầu nơi mới, người xác nhận, nhiệm vụ, thời lượng dự kiến, thỏa thuận liên quan và trạng thái bàn giao.

Đặc biệt, phải tách ba con số:

1. Giờ người học tự khai.
2. Giờ đã được nơi thực tập xác nhận.
3. Giờ được trường công nhận cho học phần.

Ba số này có thể khác nhau. Chỉ số thứ ba được dùng khi chính sách yêu cầu tính thời lượng hoàn thành. Khi có ngày chồng lấn giữa hai nơi, không cộng hai nhật ký một cách máy móc; kiểm tra khoảng thời gian và chứng cứ trước.

Nếu nơi cũ ngừng hoạt động hoặc không thể cung cấp xác nhận, đó là ngoại lệ cần loại bằng chứng thay thế và thẩm quyền xem xét. Không giả định “không có xác nhận thì luôn bằng 0” nếu chưa có quy định.

### 7.3. Gia hạn thực hiện

Hồ sơ gia hạn cần phân biệt:

- Hạn ban đầu.
- Hạn đang hiệu lực.
- Hạn được đề nghị.
- Hạn được phê duyệt.
- Tổng mức gia hạn đã sử dụng.
- Hạn tuyệt đối hoặc điều kiện kết thúc theo chính sách.

Theo R5, gia hạn đến 15/06 dùng 15 ngày; sau đó đến 25/06 dùng tổng cộng 25 ngày so với 31/05, không phải bắt đầu lại một “quỹ 30 ngày”. Đề nghị tiếp đến 05/07 vượt cả tổng số ngày lẫn hạn tuyệt đối của luồng thông thường.

Cần chốt cách tính ngày và múi giờ. Hạn nộp điện tử lúc 23:59, hạn bàn giao trong giờ hành chính và ngày kết thúc kế hoạch là những mốc khác nhau.

Gia hạn có thể dẫn đến không kịp đợt bảo vệ hoặc đợt xét tốt nghiệp hiện tại. Kết quả tư vấn cần thể hiện ảnh hưởng này trước khi người học xác nhận yêu cầu; không hứa chắc ngày tốt nghiệp khi các điều kiện khác chưa được kiểm tra.

## 8. Hồ sơ kết hợp và phê duyệt một phần

Xét hồ sơ YC-021 gồm:

- Đổi đề tài sang “Theo dõi vận chuyển hàng”.
- Chuyển sang Công ty Bình Minh, giả định.
- Gia hạn đến 25/06/2026.
- Đề nghị áp dụng đồng bộ vì đề tài mới chỉ thực hiện được ở nơi mới.

Nếu đổi đề tài được duyệt nhưng nơi mới từ chối tiếp nhận, đề tài mới chưa thể áp dụng. Nếu chỉ gia hạn được duyệt, không được tự hiểu rằng người học đồng ý tiếp tục nơi cũ.

Phải chốt trước một trong hai cách xử lý:

| Cách xử lý | Hệ quả nghiệp vụ |
|---|---|
| Áp dụng đồng bộ | Chỉ tạo kế hoạch hiệu lực mới khi mọi thành phần cần thiết đều hợp lệ; nếu thiếu thì kế hoạch cũ giữ nguyên |
| Cho phép áp dụng độc lập | Mỗi thành phần có điều kiện, ngày hiệu lực và kết quả riêng; chỉ áp dụng khi không tạo một kế hoạch mâu thuẫn |

Không chọn “áp dụng độc lập” chỉ để quy trình dễ hoàn tất. Cần xác nhận rằng người học chấp nhận phương án tách và người có thẩm quyền cho phép. Ví dụ, hạn mới được duyệt nhưng vẫn giữ nơi cũ chỉ có ý nghĩa nếu nơi cũ còn khả năng tiếp nhận.

Nếu nội dung quyết định khác đề xuất, phải cho thấy khác biệt. Việc người học cần xác nhận lại hay chỉ được thông báo là quy tắc của cơ sở, không mặc định giống nhau.

## 9. Điều kiện giao thoa với các nghiệp vụ đào tạo khác

| Nghiệp vụ liên quan | Câu hỏi bắt buộc làm rõ |
|---|---|
| Chương trình và tiên quyết | Chương trình của đúng khóa yêu cầu học phần/điểm nào? Thay đổi có làm mất điều kiện tiếp tục của lần đăng ký hiện tại không? |
| Xếp lịch | Lịch nơi mới có trùng học phần đang học, lịch thi hoặc lịch bảo vệ không? Xung đột nào được giải quyết, ai chấp thuận? |
| Năng lực tiếp nhận | Nơi thực tập hoặc giảng viên còn chỗ không? Kết quả kiểm tra có được bảo đảm đến lúc áp dụng không? |
| Danh sách chờ | Hết chỗ thì vào hàng chờ theo tiêu chí nào? Đứng hàng chờ không đồng nghĩa đã đổi nơi thành công |
| Học lại | Nếu phải học lại, lần đăng ký mới được tạo theo quy trình nào? Dữ liệu cũ được tham chiếu, không ghi đè |
| Đánh giá và phúc khảo | Đổi kế hoạch không sửa điểm đã chốt. Khiếu nại điểm hoặc phúc khảo đi theo luồng tương ứng |
| Công nhận tín chỉ | Công nhận thời lượng thực tập không đồng nghĩa công nhận tín chỉ từ nơi khác; quyết định công nhận tín chỉ phải chỉ rõ học phần được thay thế |
| Học phí | Thay đổi nào phát sinh phí theo chính sách? Ai quyết định, khoản thu gắn với lần đăng ký nào? |
| Tốt nghiệp | Hạn mới có vượt mốc chốt kết quả của đợt xét không? Còn thiếu điều kiện nào khác? |

### 9.1. Suất cuối và danh sách chờ

Giả sử người hướng dẫn GV-45 còn một suất nhận khóa luận, hai hồ sơ cùng được thẩm định. Hai thông báo “còn chỗ” tại thời điểm kiểm tra không đủ để bảo đảm cả hai hồ sơ đều áp dụng được.

Cần có quy tắc giữ chỗ và xác nhận chỗ tại thời điểm áp dụng. Chỉ một hồ sơ được gán suất cuối; hồ sơ còn lại nhận kết quả hết chỗ, vào danh sách chờ hoặc chọn người hướng dẫn khác theo chính sách. Không để cả hai thành công rồi yêu cầu cán bộ tự sửa dữ liệu.

Việc giữ chỗ cần hạn hết hiệu lực và điều kiện giải phóng. Ưu tiên danh sách chờ phải dựa trên quy tắc công bố, không tự ưu tiên theo người bấm duyệt nhanh hơn nếu trường chưa quy định như vậy.

### 9.2. Trùng lịch và thay đổi đợt đánh giá

Dời hạn báo cáo đến 25/06 không làm lịch đánh giá dự kiến 10/06 tự chuyển thành 26/06. Phải xác định đợt đánh giá phù hợp, điều kiện tham gia, khả năng bố trí hội đồng và xung đột lịch của người học.

Nếu lần đánh giá đã bắt đầu, hệ thống chặn luồng thông thường theo R8 và chuyển đúng thẩm quyền. Không tự xóa lịch sử lần đánh giá để mở lại việc sửa đề tài.

## 10. Mô hình thông tin tối thiểu

Không cần đưa toàn bộ thiết kế kỹ thuật vào yêu cầu nghiệp vụ, nhưng phải thể hiện được các nhóm thông tin và quan hệ sau.

### 10.1. Các bản ghi cốt lõi

| Bản ghi | Nội dung chính |
|---|---|
| Hồ sơ thay đổi | Mã hồ sơ, người học, lần đăng ký, phiên bản kế hoạch gốc, ngày gửi, ngày đủ hồ sơ, trạng thái, chính sách áp dụng |
| Thành phần yêu cầu | Loại thay đổi, giá trị cũ/mới, phụ thuộc thành phần khác, kết quả thẩm định, quyết định |
| Phiên bản kế hoạch | Đề tài, nơi thực tập, hướng dẫn, tiến độ, khoảng hiệu lực, hồ sơ làm phát sinh |
| Xác nhận tiếp nhận | Đơn vị, người xác nhận, nhiệm vụ, thời gian, năng lực tiếp nhận, hiệu lực của xác nhận |
| Công nhận phần đã làm | Minh chứng, phạm vi công nhận, số giờ, người duyệt, tránh trùng với phần đã công nhận |
| Quyết định | Số/mã, người có thẩm quyền, thời điểm ban hành, căn cứ, nội dung, điều kiện, hiệu lực |
| Nhật ký xử lý | Người thao tác, thời điểm, hành động, trạng thái trước/sau, lý do và bản ghi liên quan |

Giữ mã đơn vị/người hướng dẫn ổn định cùng thông tin hiển thị tại thời điểm quyết định. Nếu doanh nghiệp đổi tên sau đó, hồ sơ cũ vẫn phải đọc được đúng bối cảnh đã phê duyệt.

### 10.2. Các bất biến cần diễn đạt rõ

- Mỗi thời điểm chỉ có một phiên bản kế hoạch đang hiệu lực cho cùng phạm vi thực hiện của lần đăng ký.
- Khoảng hiệu lực kế hoạch cũ và mới không chồng lấn ngoài các trường hợp chuyển tiếp được quy định rõ.
- Không có kế hoạch mới hiệu lực trước khi đủ thẩm quyền và điều kiện.
- Tổng giờ được công nhận không cộng trùng cùng công việc/khoảng thời gian.
- Phê duyệt trên phiên bản cũ không được âm thầm áp dụng lên một kế hoạch đã thay đổi.
- Gửi lại cùng một thao tác áp dụng không tạo thêm phiên bản, thêm suất hướng dẫn hoặc thêm khoản thu.
- Bản chốt điểm hoặc lần đánh giá đã diễn ra không bị thay đổi ngầm qua hồ sơ điều chỉnh kế hoạch.

“Không có khoảng trống trong lịch sử” khác với “người học phải thực tập liên tục”. Có thể có khoảng nghỉ thực tế; lịch sử vẫn phải thể hiện chính xác rằng giai đoạn đó chưa có hoạt động được công nhận.

## 11. Sản phẩm mẫu: chuyển nơi, đổi đề tài và xin thêm thời gian

### 11.1. Hồ sơ đề nghị

Ngày 12/05/2026, SV-218 gửi YC-021 và hoàn thiện hồ sơ cùng ngày:

- Nơi cũ thay đổi nhiệm vụ, không còn công việc phù hợp với đề tài.
- Nơi mới xác nhận có thể tiếp nhận từ 21/05 đến 25/06.
- Đề tài mới phù hợp nhiệm vụ tại nơi mới.
- Đề nghị gia hạn từ 31/05 đến 25/06.
- 120 giờ tại nơi cũ đã có xác nhận; khoa cần quyết định mức công nhận.
- Nơi mới đề xuất 120 giờ theo lịch cụ thể, không chỉ dựa trên số ngày của khoảng thời gian.
- Ba thành phần yêu cầu áp dụng đồng bộ.

### 11.2. Phân tích trước phê duyệt

1. **Đúng chương trình:** so sánh đề tài và công việc mới với chuẩn đầu ra của TT401 trong CNTT-K2023-v2, không lấy chuẩn từ chương trình khóa sau.
2. **Đúng hạn:** ngày đầy đủ 12/05 không vượt mốc 20/05 của R4.
3. **Thời lượng:** nếu khoa công nhận đủ 120 giờ cũ và kế hoạch mới có 120 giờ hợp lệ, tổng dự kiến là 240 giờ. Đây mới là dự kiến, chưa xác nhận hoàn thành.
4. **Gia hạn:** từ 31/05 đến 25/06 là 25 ngày lịch; không vượt 30 ngày và không vượt 30/06.
5. **Lịch:** bảo vệ dự kiến 10/06 không còn phù hợp. Cần bỏ phương án lịch cũ theo đúng quy trình và xác định đợt sau, không hứa một ngày chưa có.
6. **Chỗ tiếp nhận:** xác nhận rằng nơi mới và người hướng dẫn còn chỗ lúc áp dụng.
7. **Đánh giá:** lần đánh giá chưa bắt đầu nên không thuộc chặn của R8.

### 11.3. Kết quả hợp lệ minh họa

Ngày 18/05, khoa chấp thuận đề tài, nơi mới và công nhận 120 giờ cũ. Ngày 19/05, đơn vị đào tạo chấp thuận hạn 25/06. Các xác nhận vẫn còn hiệu lực; kế hoạch mới có hiệu lực ngày 21/05.

Kết quả cần ghi nhận:

- DK-582 vẫn là lần đăng ký hiện tại.
- KH-582-v1 được giữ trong lịch sử, kết thúc hiệu lực khi KH-582-v2 bắt đầu.
- KH-582-v2 ghi nơi mới, đề tài mới, lịch thực hiện và hạn mới.
- 120 giờ đã được công nhận được tham chiếu một lần, không sao chép thành giờ mới.
- Đợt đánh giá tiếp theo còn chờ sắp lịch chính thức.
- Chưa phát sinh kết luận đạt học phần hay đủ điều kiện tốt nghiệp.

### 11.4. Nhánh không đạt thời lượng

Nếu khoa chỉ công nhận 100 giờ cũ, tổng kế hoạch là 100 + 120 = 220 giờ, thiếu 20 giờ. Không được duyệt thành “đủ 240 giờ” chỉ vì người học đã từng làm 120 giờ ở nơi cũ.

Hướng xử lý là bổ sung một lịch thực hiện 20 giờ khả thi, vẫn trong hạn và không trùng lịch; hoặc điều chỉnh phương án theo luồng phù hợp. Không mặc định cho gia hạn vượt chính sách. Phần được công nhận, phần cần thực hiện thêm và quyết định cuối cùng phải nhất quán.

### 11.5. Phiếu kết quả và tiêu chí chấp nhận đầu-cuối

Với nhánh hợp lệ ở 11.3, bổ sung giả định minh họa đã kiểm chứng trước ngày hiệu lực: kế hoạch gốc vẫn là KH-582-v1; lịch thực hiện mới không trùng lịch học/thi; chỗ tại Bình Minh và suất GV-32 được xác nhận; điều kiện tiếp tục DK-582 theo CNTT-K2023-v2 vẫn đạt. Các xác nhận và phê duyệt có mã tham chiếu trong hồ sơ YC-021.

**Phiếu kết quả áp dụng YC-021 tại ngày 21/05/2026:**

| Nội dung chốt | Kết quả cần lưu |
|---|---|
| Căn cứ | Trường Minh Hải; CNTT-K2023-v2; MH-TT-2026.1; ngày đủ hồ sơ 12/05 |
| Phạm vi | TT401 / TT401-A / HK2-2026 / DK-582; áp dụng đồng bộ cả ba thành phần |
| Đề tài và nơi mới | Theo dõi vận chuyển hàng; Công ty Bình Minh; giữ hướng dẫn trường GV-32 |
| Thẩm quyền | Phê duyệt khoa ngày 18/05 và đơn vị đào tạo ngày 19/05, tham chiếu quyết định gốc |
| Phiên bản hiệu lực | KH-582-v2 bắt đầu 21/05; KH-582-v1 kết thúc ngay trước thời điểm đó và vẫn tra cứu được |
| Tiến độ | Hạn 25/06; tổng gia hạn 25 ngày so với 31/05; kế hoạch thực hiện tại nơi mới từ 21/05 đến 25/06 |
| Thời lượng | Công nhận 120 giờ cũ một lần; 120 giờ mới là kế hoạch phải thực hiện và xác nhận, không phải giờ đã hoàn thành |
| Đánh giá và học vụ | Lịch 10/06 chỉ là phương án cũ không còn phù hợp; đợt tiếp theo chờ lịch chính thức; không tạo lần đăng ký, điểm hoặc khoản thu mới |
| Kết quả xử lý | YC-021 đã áp dụng; nhật ký ghi người thao tác, thời điểm, phiên bản trước/sau; trạng thái gửi thông báo theo dõi riêng |

Các tiêu chí chấp nhận để nghiệm thu phiếu trên:

| Mã | Given — Điều kiện ban đầu | When — Hành động | Then — Kết quả kiểm chứng |
|---|---|---|---|
| AC1 | Đủ hai phê duyệt, đúng KH-582-v1, các xác nhận và điều kiện vẫn hợp lệ | Cán bộ áp dụng ngày 21/05 | Tạo đúng một KH-582-v2, giữ DK-582 và lịch sử v1; tham chiếu 120 giờ công nhận, không kết luận hoàn thành 240 giờ |
| AC2 | Cùng hồ sơ đồng bộ nhưng gia hạn bị từ chối | Cán bộ yêu cầu áp dụng đổi nơi | Không áp dụng riêng; KH-582-v1 giữ hiệu lực, nêu thành phần chưa đạt để xử lý lại |
| AC3 | Đã được duyệt nhưng xác nhận nơi mới bị rút trước khi áp dụng | Cán bộ áp dụng | Tạm dừng, lưu lý do và chuyển thẩm quyền điều chỉnh; không gán một nơi khác dưới quyết định cũ |
| AC4 | YC-021 đã áp dụng thành công | Gửi lại thao tác áp dụng YC-021 | Trả lại kết quả đã có, không tạo v3, không cấp thêm suất hoặc nhân đôi giờ công nhận |

Ba lựa chọn thiết kế có chủ đích là: **giữ DK-582** vì đây là điều chỉnh kế hoạch chứ không phải học lại; **tách giờ công nhận khỏi giờ dự kiến** để không báo đạt học phần sớm; **kiểm tra lại điều kiện lúc áp dụng** vì chỗ, xác nhận và phiên bản có thể đổi sau lúc duyệt. Nhánh 11.4 và AC2–AC3 cho thấy đủ phê duyệt riêng lẻ chưa bảo đảm có một kế hoạch mới khả thi.

## 12. Xử lý ngoại lệ và thay đổi đồng thời

### 12.1. Nơi mới rút tiếp nhận trước ngày hiệu lực

Nếu sau quyết định nhưng trước khi áp dụng, nơi mới rút xác nhận:

- Tạm dừng áp dụng và ghi nguyên nhân.
- Kiểm tra quyết định có còn điều kiện thực hiện hay không.
- Chuyển người có thẩm quyền điều chỉnh/thay thế quyết định.
- Không tự đổi sang một doanh nghiệp khác dưới cùng nội dung đã được duyệt.

Nếu quyết định đã áp dụng và hoạt động mới đã bắt đầu, đây là tình huống khác: cần hồ sơ tiếp theo, xác định phần công việc đã thực hiện và trách nhiệm chuyển tiếp.

### 12.2. Hai hồ sơ cùng thay đổi một kế hoạch

Xét nhánh thay thế độc lập với kết quả ở 11.3: YC-021 được lập trên KH-582-v1. Trong lúc thẩm định, một hồ sơ điều chỉnh người hướng dẫn được áp dụng, tạo KH-582-v2. YC-021 không được ghi đè trở lại người hướng dẫn cũ.

Hệ thống cần phát hiện phiên bản gốc đã thay đổi, nêu chênh lệch và yêu cầu tái xác nhận các phần bị ảnh hưởng. Có thể tiếp tục nếu thẩm quyền xác nhận kế hoạch hợp nhất; không mặc định hủy toàn bộ hoặc tự gộp mọi thay đổi.

### 12.3. Quá hạn do sự cố nơi thực tập

Phải phân biệt ngày xảy ra sự cố, ngày người học biết, ngày báo trường và ngày hồ sơ đầy đủ. Một lý do có vẻ hợp lý không tự tạo quyền ngoại lệ.

Luồng ngoại lệ phải xác định loại bằng chứng, thẩm quyền, giới hạn được vượt và hệ quả học vụ. Người duyệt cần biết họ đang chấp thuận ngoại lệ với điều khoản nào, không chỉ thấy một nút “bỏ qua kiểm tra”.

### 12.4. Đã có điểm hoặc có phúc khảo

Nếu đã có kết quả, trước tiên phân loại bản chất yêu cầu:

- Sai dữ liệu hành chính của đề tài.
- Khiếu nại quy trình đánh giá.
- Phúc khảo kết quả theo chính sách.
- Đăng ký học lại hoặc thực hiện lại.
- Yêu cầu ngoại lệ khác.

Không dùng đổi đề tài để xóa kết quả không đạt. Kết quả phúc khảo liên kết với lần đánh giá gốc; quyết định thực hiện lại liên kết với lần đăng ký/lần đánh giá phù hợp do quy định xác định.

## 13. Ma trận kiểm chứng nghiệp vụ

Dùng các tình huống sau để kiểm tra yêu cầu, không chỉ kiểm tra màn hình có lưu được dữ liệu hay không.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Chỉ sửa tên nhưng không đổi nội dung | Được phân loại theo ngưỡng chính sách; không tự chạy luồng thay đổi lớn |
| Đổi nơi, không đổi đề tài | Vẫn thẩm định sự phù hợp của công việc và xác nhận tiếp nhận |
| Gia hạn đến 25/06, chưa từng gia hạn | Tính 25 ngày từ hạn gốc; không tự tạo kỳ hoặc lần đăng ký mới |
| Đã gia hạn đến 15/06, xin đến 25/06 | Tổng sử dụng 25 ngày, không tính thành 10 ngày tổng cộng |
| Xin đến 05/07 | Không qua luồng gia hạn thông thường theo R5 |
| Hồ sơ đủ ngày 21/05 | Không lách hạn bằng ngày lưu nháp; xử lý theo ngoại lệ R4 |
| Đổi nơi và đề tài phải đi cùng nhau, nơi mới từ chối | Không áp dụng riêng đề tài; hiển thị phụ thuộc bị thiếu |
| Hai hồ sơ tranh suất hướng dẫn cuối | Chỉ một hồ sơ được xác nhận suất; hồ sơ còn lại theo luồng hết chỗ/hàng chờ |
| Lịch nơi mới trùng lớp học phần bắt buộc | Không tự bỏ lịch học; cần phương án giải quyết được chấp thuận |
| Lần đánh giá đã bắt đầu | Không cho đi qua luồng điều chỉnh thông thường |
| Chính sách mới có hiệu lực giữa lúc xử lý | Chọn phiên bản theo điều khoản chuyển tiếp, lưu căn cứ |
| Cán bộ bấm áp dụng hai lần | Chỉ có một kết quả áp dụng, không nhân đôi dữ liệu phụ thuộc |
| Kế hoạch gốc đã đổi phiên bản | Chặn ghi đè mù; yêu cầu rà soát các phần bị ảnh hưởng |
| 120 giờ khai báo nhưng chỉ 100 giờ được công nhận | Tính hoàn thành từ 100 giờ theo quyết định, không từ số khai báo |
| Đã duyệt nhưng cập nhật kế hoạch thất bại | Không báo hoàn tất; theo dõi trạng thái chờ xử lý áp dụng |
| Đề nghị rút hồ sơ sau khi đã áp dụng | Không xóa kế hoạch đã hiệu lực; yêu cầu xử lý điều chỉnh hợp lệ |

Mỗi tình huống cần kèm vai trò thao tác, chính sách áp dụng, trạng thái trước/sau, dữ liệu lịch sử còn lại và thông báo cho bên liên quan.

## 14. Thông báo, phân quyền và bằng chứng

### 14.1. Thông báo có ý nghĩa nghiệp vụ

Người học cần biết rõ:

- Hồ sơ đang thiếu gì, ai cần xác nhận và hạn bổ sung.
- Phần nào được duyệt hoặc bị từ chối, căn cứ nào được sử dụng.
- Kế hoạch mới đã hiệu lực hay mới chỉ được duyệt.
- Lịch đánh giá nào vẫn chưa được xác nhận.
- Công việc, thời lượng hoặc điều kiện nào còn thiếu.

Nơi thực tập chỉ cần thông tin liên quan đến tiếp nhận, công việc và xác nhận của họ. Không gửi toàn bộ bảng điểm, thông tin học phí hoặc lý do cá nhân nhạy cảm nếu không cần cho nhiệm vụ.

Thông báo thất bại không được làm mất quyết định. Cần tách trạng thái cập nhật học vụ và trạng thái gửi thông báo, có cơ chế xử lý thông báo chưa đến nơi.

### 14.2. Phân quyền theo trách nhiệm

- Người học đề nghị và cung cấp hồ sơ, không tự công nhận giờ.
- Người hướng dẫn thẩm định phần chuyên môn trong phạm vi được giao.
- Đơn vị tiếp nhận xác nhận phần việc và thời gian thực tế của họ.
- Khoa và đơn vị đào tạo ra quyết định theo thẩm quyền.
- Bộ phận tài chính xử lý nghĩa vụ tài chính qua quy trình được phép.

Lịch sử cần ghi nhận cả hành động của cán bộ thực hiện thay người học và căn cứ được thực hiện thay. Không để thao tác thay đổi nhân danh một người khác mà không có dấu vết.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa trực tiếp nơi thực tập trong kế hoạch đang hiệu lực | Coi hồ sơ thay đổi là chỉnh dữ liệu hành chính; mất dấu công việc trước chuyển nơi | Tạo hồ sơ tham chiếu phiên bản gốc, phê duyệt rồi tạo phiên bản mới với mốc hiệu lực rõ ràng |
| Gia hạn lần hai lấy 25/06 trừ 15/06 rồi kết luận mới dùng 10 ngày | Quên hạn gốc và mức đã sử dụng; có thể cho vượt giới hạn cộng dồn | Theo R5 tính tổng từ 31/05: 25 ngày; 10 ngày chỉ là phần tăng thêm của lần hai |
| Cộng 120 giờ tự khai với 120 giờ dự kiến và đánh dấu đủ thời lượng | Trộn giờ khai báo, giờ công nhận và kế hoạch; người học bị báo hoàn thành sớm | Lưu ba loại giờ riêng; chỉ công nhận phần có quyết định, kiểm tra trùng khoảng thời gian và xác nhận phần mới sau khi thực hiện |
| Một chữ ký khoa làm cả gia hạn và đổi nơi được áp dụng | Gộp thẩm quyền; kế hoạch có thể hiệu lực dù đơn vị đào tạo chưa duyệt hạn | Ghi kết quả riêng từng thành phần; R6 và R9 yêu cầu đủ thẩm quyền trước khi áp dụng đồng bộ |
| Hai hồ sơ đều lấy suất hướng dẫn cuối vì lần kiểm tra trước còn chỗ | Kiểm tra chỗ mà không có quy tắc xác nhận tại lúc áp dụng; vượt năng lực hướng dẫn | Chỉ xác nhận một suất còn hiệu lực; hồ sơ kia vào luồng hết chỗ/hàng chờ, có tiêu chí ưu tiên và hạn giữ chỗ rõ ràng |
| Dùng đổi đề tài để xóa điểm không đạt hoặc kết quả phúc khảo | Nhầm điều chỉnh kế hoạch với xử lý kết quả; phá lịch sử đánh giá | Giữ lần đánh giá và điểm gốc; phân loại sang phúc khảo/học lại theo đúng chính sách, liên kết lần đăng ký phù hợp |
| Áp dụng hồ sơ đã duyệt trên phiên bản kế hoạch cũ | Không so sánh phiên bản; có thể ghi đè người hướng dẫn đã được đổi ở hồ sơ khác | Chặn ghi đè, hiển thị chênh lệch và yêu cầu tái xác nhận kế hoạch hợp nhất trong phạm vi thẩm quyền |

## Bài thực hành

Các bài là **bốn ca độc lập**, không cộng dồn quyết định, giờ hoặc mức gia hạn giữa các ca. Trừ dữ kiện ghi riêng, dùng Trường Minh Hải, TT401 yêu cầu 240 giờ, chương trình CNTT-K2023-v2 và R1–R9 của MH-TT-2026.1.

### Bài 1. Phân loại phạm vi điều chỉnh

SV-220 đang học TT401-A trong HK2-2026 qua DK-620, kế hoạch KH-620-v1. Ngày 15/05 hồ sơ đầy đủ đề nghị đổi sang Công ty Bình Minh, giữ nguyên đề tài và hạn 31/05; lần đánh giá chưa bắt đầu. Hồ sơ chưa được duyệt và chưa có kết quả thẩm định công việc nơi mới.

**Đầu ra:** Lập bảng cho học phần, lớp học phần, kỳ học, lần đăng ký, kế hoạch và lần đánh giá: bản ghi nào giữ nguyên, bản ghi nào chỉ có thể thay sau phê duyệt? Nêu ít nhất ba kiểm tra còn thiếu trước áp dụng. Không tự suy ra phải tạo lần thi mới từ việc đổi nơi.

### Bài 2. Kiểm tra hai loại hạn

SV-221 có hạn ban đầu 31/05 và đã được gia hạn đến 15/06. Hồ sơ xin đến 30/06 được lưu nháp 19/05 nhưng chỉ đủ tài liệu ngày 21/05. Không có phê duyệt ngoại lệ; lần đánh giá chưa bắt đầu.

**Đầu ra:** Tính phần tăng thêm và tổng gia hạn; kết luận riêng việc đáp ứng R5 và việc tiếp nhận thông thường theo R4. Nêu trạng thái kế hoạch hiện tại và đường xử lý, không thay ngày đầy đủ bằng ngày nháp.

### Bài 3. Chặn ghi đè và áp dụng lặp

YC-023 được lập trên KH-622-v1 để đổi đề tài, đã đủ phê duyệt cho nội dung v1. Trước khi áp dụng, YC-022 hợp lệ đổi người hướng dẫn từ GV-32 sang GV-45 và tạo KH-622-v2. Chưa có ai tái xác nhận nội dung hợp nhất của YC-023.

**Đầu ra:** Viết hai tiêu chí Given–When–Then: một cho lần áp dụng YC-023 lúc này; một cho trường hợp sau khi tái xác nhận và áp dụng thành công nhưng cán bộ gửi lại cùng thao tác. Chỉ rõ người hướng dẫn phải được bảo toàn và số phiên bản mới được phép phát sinh.

### Bài 4. Tổng hợp thay đổi đồng bộ

Tiếp tục sử dụng Trường Minh Hải và MH-TT-2026.1, nhưng xét **một ca độc lập**, không cộng dồn với YC-021:

- SV-219 có hạn ban đầu 31/05/2026 và đã được gia hạn đến 15/06.
- Kế hoạch đang hiệu lực là KH-619-v2.
- Ngày 18/05, hồ sơ đầy đủ đề nghị đổi nơi, đổi đề tài và gia hạn đến 25/06; yêu cầu áp dụng đồng bộ.
- Khoa chỉ công nhận 90 giờ tại nơi cũ. Nơi mới đề xuất 140 giờ.
- Học phần yêu cầu 240 giờ được công nhận.
- Lịch ở nơi mới có một buổi trùng với lớp học phần người học đang đăng ký.
- Người hướng dẫn dự kiến còn một suất; một hồ sơ khác đang chờ xác nhận suất đó.
- Lần đánh giá chưa bắt đầu.

**Đầu ra:** Viết phiếu kết luận gồm sáu nội dung:

1. Tổng mức gia hạn đến 25/06 và khả năng qua kiểm tra R5.
2. Thiếu bao nhiêu giờ; còn cần điều kiện gì trước khi áp dụng?
3. Những thành phần nào không thể coi là đã hoàn tất chỉ từ thông tin trên?
4. Kết quả cần có khi hồ sơ khác chiếm suất hướng dẫn trước.
5. Nếu đổi nơi được duyệt nhưng gia hạn bị từ chối, kế hoạch nào tiếp tục hiệu lực?
6. Dữ liệu nào phải giữ để chứng minh quyết định sau này?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án của bốn bài thực hành</summary>

**Bài 1.**

| Đối tượng | Kết luận từ dữ kiện đã có |
|---|---|
| Học phần | Giữ TT401, không đổi chuẩn đầu ra theo nơi mới |
| Lớp học phần | Giữ TT401-A, không tự chuyển lớp |
| Kỳ học | Giữ HK2-2026, không mở kỳ học mới |
| Lần đăng ký | Giữ DK-620, không coi đổi nơi là học lại |
| Kế hoạch | KH-620-v1 vẫn hiệu lực; phiên bản kế tiếp chỉ được áp dụng sau phê duyệt và đủ điều kiện |
| Lần đánh giá | Giữ định danh/trạng thái hiện có, không tạo lần mới chỉ vì đổi nơi |

Cần kiểm tra công việc nơi mới với chuẩn đầu ra của CNTT-K2023-v2, xác nhận tiếp nhận/hướng dẫn, chỗ, lịch và quyết định công nhận phần đã làm nếu có. R1–R3 yêu cầu thẩm định thực chất, không cho phép suy ra đủ điều kiện từ việc hồ sơ đã đầy đủ.

**Bài 2.** Phần tăng thêm từ 15/06 đến 30/06 là 15 ngày; tổng từ 31/05 là 30 ngày. Đề nghị đạt hai giới hạn ngày của R5, nhưng ngày đầy đủ 21/05 muộn hơn 20/05 nên không qua tiếp nhận thông thường theo R4. Giữ hạn đã duyệt 15/06; chuyển phân loại ngoại lệ có căn cứ và thẩm quyền, không tự duyệt đến 30/06 vì đạt R5 không thay thế R4.

**Bài 3.** Tiêu chí thứ nhất: *Given* YC-023 tham chiếu v1 nhưng kế hoạch hiện hành là v2/GV-45, *When* áp dụng YC-023, *Then* không tạo v3, không trả người hướng dẫn về GV-32; lưu chênh lệch và yêu cầu tái xác nhận phần hợp nhất. Tiêu chí thứ hai: *Given* đã tái xác nhận kế hoạch vẫn giữ GV-45 và áp dụng hợp lệ thành v3, *When* gửi lại cùng thao tác YC-023, *Then* trả kết quả v3 đã có, không tạo v4 và không cấp thêm suất. Hai tiêu chí bảo vệ cả thay đổi hợp lệ trước đó lẫn tính duy nhất của kết quả áp dụng.

**Bài 4.**

1. Tổng gia hạn là **25 ngày lịch so với 31/05**, gồm 15 ngày đã dùng và 10 ngày tăng thêm. Về ngày, đề nghị không vượt R5; chưa đủ để kết luận toàn bộ hồ sơ được duyệt.
2. Tổng dự kiến 90 + 140 = **230 giờ**, thiếu **10 giờ**. Cần kế hoạch bổ sung khả thi, kiểm tra xung đột và đủ xác nhận, không chỉ sửa số tổng.
3. Chưa có kết quả bảo đảm suất hướng dẫn, phương án giải quyết buổi trùng lịch, đủ thời lượng và đủ các phê duyệt. Xác nhận nơi mới không thay thế những kiểm tra này.
4. Nếu không còn suất, hồ sơ chưa được áp dụng. Chuyển phương án hướng dẫn hoặc danh sách chờ đúng chính sách; không cấp vượt suất để hoàn tất hồ sơ.
5. Vì yêu cầu áp dụng đồng bộ, không tự áp dụng phần đổi nơi. KH-619-v2 tiếp tục là kế hoạch hiệu lực cho tới khi có quyết định và phương án hợp lệ khác.
6. Cần giữ phiên bản kế hoạch gốc, đề nghị, chính sách/căn cứ chuyển tiếp, bằng chứng công nhận 90 giờ, lịch, tình trạng suất, thẩm định, quyết định và các lần áp dụng hoặc thất bại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã duyệt” và “đã áp dụng” không nên là cùng một trạng thái?
2. Công nhận 120 giờ tại nơi cũ có tự động tương đương công nhận tín chỉ TT401 không?
3. Nếu chính sách mới có hiệu lực khi hồ sơ đang thẩm định, cần căn cứ nào để chọn phiên bản xử lý?
4. Một người học rút hồ sơ đổi nơi có đồng thời rút lần đăng ký học phần không? Vì sao?
5. Gia hạn hạn báo cáo có tự động dời lịch bảo vệ hoặc làm mất điểm đã chốt không?
6. Khi nơi thực tập mới cần xác nhận tiếp nhận, vì sao không nên gửi toàn bộ bảng điểm và lý do cá nhân của người học?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Quyết định là căn cứ cho phép, còn áp dụng là việc kế hoạch đã cập nhật nhất quán. Có thể đã duyệt nhưng mất chỗ, xác nhận bị rút hoặc cập nhật thất bại; gộp trạng thái sẽ báo hoàn tất sai.
2. Không. Đó là công nhận phần thời lượng trong kế hoạch; công nhận tín chỉ cần căn cứ, phạm vi học phần thay thế và thẩm quyền riêng, không thể suy ra chỉ từ số giờ.
3. Dùng điều khoản hiệu lực và chuyển tiếp của đúng cơ sở/chương trình, kèm mốc chọn phiên bản đã quy định. Không tự chọn ngày nộp hay chính sách mới nhất; nếu phải đổi bộ quy tắc, lưu kết quả đánh giá lại và người xác nhận.
4. Không. Hồ sơ thay đổi và lần đăng ký là hai đối tượng có vòng đời riêng; rút đề nghị không tự chấm dứt quyền/nghĩa vụ của DK đang thực hiện.
5. Không. Lịch đánh giá phải được bố trí và kiểm tra điều kiện riêng; điểm/lần đánh giá đã phát sinh phải được giữ, sửa theo luồng có thẩm quyền như phúc khảo chứ không qua gia hạn kế hoạch.
6. Đơn vị tiếp nhận chỉ cần thông tin để quyết định tiếp nhận và xác nhận phần việc. Giới hạn đúng phạm vi giúp tránh lộ dữ liệu không cần thiết; trường vẫn giữ hồ sơ học vụ đầy đủ theo phân quyền của mình.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ định danh đủ học phần, lớp học phần, kỳ học, lần đăng ký và lần đánh giá liên quan, không gộp các đối tượng này.
- [ ] Quy tắc và căn cứ chuyển tiếp truy được về cơ sở đào tạo, chương trình của khóa và phiên bản chính sách cụ thể.
- [ ] Ngày gửi, ngày hồ sơ đầy đủ, hạn gốc và hạn đang hiệu lực được lưu riêng; phép tính gia hạn không đặt lại mức đã dùng.
- [ ] Đề tài và công việc mới đã đối chiếu chuẩn đầu ra/điều kiện tiếp tục của đúng chương trình áp dụng.
- [ ] Giờ khai báo, giờ xác nhận, giờ công nhận và giờ kế hoạch được phân biệt; không tính trùng một công việc/khoảng thời gian.
- [ ] Mỗi thành phần có đúng thẩm quyền; hồ sơ áp dụng đồng bộ chưa đủ một thành phần thì chưa tạo kế hoạch hiệu lực mới.
- [ ] Lịch thực tập mới đã kiểm tra với lịch lớp học phần, thi/bảo vệ; đợt đánh giá chưa xác nhận không được báo là lịch chính thức.
- [ ] Suất tiếp nhận/hướng dẫn được xác nhận tại lúc áp dụng; tình huống tranh suất cuối chỉ có một kết quả cấp suất và có đường xử lý hàng chờ.
- [ ] Áp dụng trên phiên bản kế hoạch cũ bị phát hiện; gửi lại cùng thao tác không nhân đôi phiên bản, giờ công nhận, suất hoặc khoản thu.
- [ ] Nhánh nơi mới rút xác nhận, thiếu giờ, lần đánh giá đã bắt đầu và cập nhật thất bại có kết quả, căn cứ và người xử lý rõ ràng.
- [ ] Kết quả học lại, phúc khảo, công nhận tín chỉ, học phí và tốt nghiệp không bị thay đổi ngầm qua hồ sơ điều chỉnh kế hoạch.
- [ ] Nhật ký và kế hoạch cũ còn tra cứu được; thông báo được gửi đúng phạm vi dữ liệu và trạng thái gửi tách khỏi kết quả áp dụng.

## Điểm chốt

Một hồ sơ đổi đề tài, đổi nơi thực tập hoặc gia hạn chỉ hoàn tất khi **quyết định có căn cứ và kế hoạch hiệu lực phản ánh đúng quyết định đó**. Phân tích tốt cần giữ tách biệt:

- Đề nghị với quyết định, quyết định với việc đã áp dụng.
- Học phần với lớp học phần, kỳ học, lần đăng ký và lần đánh giá.
- Giờ đã làm với giờ được công nhận.
- Gia hạn tiến độ với học lại, sửa điểm, phúc khảo và xét tốt nghiệp.
- Quy tắc thông thường với ngoại lệ có thẩm quyền.
- Kế hoạch hiện tại với toàn bộ lịch sử đã phát sinh.

Các ràng buộc phải truy được về đúng cơ sở đào tạo, chương trình của khóa và phiên bản chính sách. Khi đó, thay đổi có thể được xử lý linh hoạt mà không đánh mất tính nhất quán của hồ sơ đào tạo.

## Tài liệu tham khảo

Các nguồn sau phục vụ tra cứu khung đào tạo và cách ghi nhận thay đổi; **không phải căn cứ cho các con số R1–R9 của Trường Minh Hải giả định**. Khi triển khai, phải bổ sung quy chế thực tập/khóa luận, biểu mẫu, phân cấp phê duyệt và phiên bản chính sách chính thức của cơ sở đang phân tích.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung tổ chức đào tạo, đánh giá, công nhận kết quả học tập và trách nhiệm quy định cụ thể của cơ sở; không lấy văn bản khung để tự đặt số ngày gia hạn thực tập. Tra cứu theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission — ECTS Users' Guide 2015.** Tra cứu liên hệ giữa chuẩn đầu ra, khối lượng học tập, tín chỉ và công nhận kết quả để phân biệt công nhận phần thực tập với công nhận tín chỉ. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/), tìm mục European Credit Transfer and Accumulation System và Users' Guide.
3. **European Commission — Erasmus+ Learning Agreement for Traineeships, Guidelines on how to use the Learning Agreement for Traineeships.** Tra cứu phần thay đổi trong thời gian thực tập, trách nhiệm xác nhận của các bên và ghi nhận kết quả sau thực tập; dùng để đối chiếu cấu trúc hồ sơ thay đổi, không áp đặt quy tắc Erasmus+ cho một chương trình trong nước. Nguồn chính thức: [Erasmus+](https://erasmus-plus.ec.europa.eu/), mục Learning Agreements.
