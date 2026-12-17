# Kiểm tra chương trình có lộ trình hoàn thành khả thi

> **Trọng tâm bài học:** Chứng minh có một lộ trình hoàn thành bằng tổ hợp học phần, kỳ học và lớp học phần hợp lệ, thay vì chỉ cộng đủ tín chỉ. **Nguyên tắc cốt lõi:** Mọi kết luận phải gắn với chương trình áp dụng cho khóa, phiên bản chính sách của cơ sở và các điều kiện đã xác nhận; suất chờ hay kết quả dự kiến không được biến thành quyền đã có.

## Mục tiêu học tập

- Chốt đúng chương trình, khóa tuyển sinh và phiên bản chính sách trước khi kiểm tra.
- Phân biệt các tầng khả thi và mức độ chắc chắn của kết luận.
- Xây dựng một lộ trình làm bằng chứng, thay vì chỉ khẳng định “đủ tín chỉ”.
- Nhận diện nút thắt về tiên quyết, lịch mở, suất học và tiến độ công nhận kết quả.
- Kiểm tra các biến cố học lại, phúc khảo, công nhận tín chỉ và tranh suất cuối mà không cộng nhầm kết quả.

## 1. Phạm vi kiểm tra

Một chương trình có đủ học phần và đủ tín chỉ vẫn có thể khiến người học không tìm được đường hoàn thành: chuỗi tiên quyết dài hơn thời gian còn lại, học phần bắt buộc chỉ mở vào kỳ không phù hợp, hai lớp duy nhất trùng lịch, hoặc nhiều sinh viên cùng phụ thuộc vào một số ít chỗ thực tập.

Trong phân tích nghiệp vụ giáo dục và đào tạo, kiểm tra tính khả thi cần trả lời ba câu hỏi khác nhau:

1. **Cấu trúc chương trình có đường hoàn thành không?** Các nhóm kiến thức, quan hệ tiên quyết và quy tắc tích lũy có cho phép đạt yêu cầu không?
2. **Một người học cụ thể có đi được đường đó trong thời hạn không?** Phải xét kết quả đã có, tín chỉ được công nhận, số kỳ còn lại và chính sách áp dụng cho người đó.
3. **Cơ sở đào tạo có cung cấp đủ điều kiện thực hiện không?** Cần lớp học phần thực sự mở, lịch phù hợp, giảng viên, phòng học và số chỗ, không chỉ một danh mục dự kiến.

Bài học tập trung vào việc kiểm chứng các câu hỏi này trong miền nghiệp vụ đào tạo. Các kỹ thuật BA nền tảng như phỏng vấn, viết use case hay quản lý yêu cầu đã thuộc module BUSINESS_ANALYSIS, nên không trình bày lại ở đây.

> Các quy tắc, mã học phần và con số trong tình huống dưới đây đều là dữ liệu học tập giả định. Chúng không mô tả quy chế chung của mọi trường hoặc quy định pháp luật hiện hành.

## 2. Đối tượng nghiệp vụ phải tách riêng

| Khái niệm | Ý nghĩa trong kiểm tra lộ trình | Nhầm lẫn cần tránh |
|---|---|---|
| Chương trình đào tạo | Bộ yêu cầu hoàn thành, nhóm học phần và quan hệ giữa chúng | Dùng chương trình mới nhất cho mọi khóa |
| Chương trình áp dụng cho khóa | Phiên bản gắn với một khóa, ngành, hình thức đào tạo và các quyết định chuyển tiếp hợp lệ | Chỉ dùng mã ngành để chọn chương trình |
| Học phần | Đơn vị kiến thức có mã, số tín chỉ, điều kiện học và quy tắc công nhận | Cho rằng có học phần trong danh mục nghĩa là kỳ nào cũng học được |
| Kỳ học | Khoảng thời gian đào tạo có lịch đăng ký, học, thi và chốt kết quả | Đồng nhất kỳ học với một lần mở lớp |
| Lớp học phần | Một lần tổ chức dạy một học phần trong kỳ, có lịch, sức chứa và trạng thái mở | Chỉ so mã học phần để kết luận không trùng lịch |
| Lần đăng ký | Việc một người học đăng ký một lớp học phần, có trạng thái và kết quả riêng | Ghi đè lần học trước khi sinh viên học lại |
| Lần thi | Một lần đánh giá gắn với lần đăng ký theo chính sách của cơ sở | Cứ thi thêm là phát sinh thêm một lần đăng ký hoặc thêm tín chỉ |
| Kết quả được công nhận | Kết quả nội bộ hoặc tín chỉ bên ngoài đã được chấp thuận cho mục đích cụ thể | Đếm đề nghị công nhận chưa duyệt là tín chỉ đã tích lũy |

Một học phần có thể có nhiều lớp trong cùng kỳ. Một sinh viên có thể có nhiều lần đăng ký học phần đó qua các kỳ, và một lần đăng ký có thể có nhiều lần thi nếu chính sách cho phép. Việc hoàn thành một yêu cầu chương trình phải dựa trên **kết quả có hiệu lực**, không dựa trên số dòng đăng ký hay số lần thi.

Ví dụ: sinh viên đăng ký `C` ở kỳ 2, thi lần đầu chưa đạt, sau đó thi lại trong cùng lần đăng ký và đạt. Nếu chính sách cho phép, yêu cầu `C` được hoàn thành một lần với 3 tín chỉ. Nếu phải học lại `C` ở kỳ 4, đó là lần đăng ký mới; không được cộng thành 6 tín chỉ tích lũy cho cùng một yêu cầu chỉ được tính một lần.

## 3. Khóa phạm vi và phiên bản trước khi tính

Mỗi kết luận phải có một hồ sơ đầu vào có thể truy vết:

| Nhóm dữ liệu | Nội dung cần chốt |
|---|---|
| Cơ sở đào tạo | Đơn vị ban hành và thực hiện quy tắc, cơ sở hoặc địa điểm nếu ảnh hưởng lịch và mở lớp |
| Đối tượng áp dụng | Khóa tuyển sinh, ngành, chuyên ngành, hình thức đào tạo, người học hoặc tập người học |
| Chương trình | Mã phiên bản, tổng tín chỉ, nhóm bắt buộc/tự chọn, yêu cầu ngoài tín chỉ |
| Chính sách học vụ | Mã phiên bản, hiệu lực, phạm vi áp dụng, quy tắc chuyển tiếp và ngoại lệ đã duyệt |
| Thời hạn | Kỳ bắt đầu, kỳ phải hoàn tất, thời điểm chốt kết quả để được xét hoàn thành |
| Dữ liệu kết quả | Những lần đăng ký và lần thi nào đã chốt, phúc khảo nào đang chờ, quyết định công nhận nào đã có hiệu lực |
| Dữ liệu cung ứng | Lịch mở dự kiến hay đã xác nhận, lớp mở thực tế, số chỗ, lịch học và lịch thi |
| Thời điểm kiểm tra | Ảnh chụp dữ liệu tại thời điểm nào, dữ liệu nào có thể thay đổi sau đó |

Không chỉ lưu một trường `policyVersion` chung nếu quyết định đang dùng nhiều bộ quy tắc. Có thể phải truy vết riêng chính sách đăng ký, công nhận tín chỉ, xử lý kết quả thi và xét tốt nghiệp, cùng quan hệ áp dụng giữa chúng.

Các câu hỏi cần làm rõ gồm:

- Điều kiện tiên quyết được kiểm tra tại lúc đăng ký, lúc bắt đầu lớp hay một mốc khác?
- Kết quả cần ở trạng thái nào mới được dùng: điểm tạm, điểm đã duyệt hay kết quả đã chốt?
- Học lại dùng kết quả cao nhất, kết quả gần nhất hay quy tắc khác khi xét từng mục đích?
- Học phần thay thế có thỏa điều kiện tiên quyết, yêu cầu tốt nghiệp và cách tính điểm trung bình giống nhau không?
- Một quyết định đổi chương trình có áp dụng cho khóa cũ không? Có cần lựa chọn hoặc quyết định cá nhân không?

Không tự suy ra câu trả lời từ tên trường dữ liệu. Nếu chưa xác định được quy tắc áp dụng, kết luận phải là **chưa đủ dữ liệu**, thay vì tự chọn quy tắc có lợi nhất để tạo một lộ trình.

## 4. Bốn tầng kiểm tra tính khả thi

### 4.1. Khả thi về cấu trúc

Kiểm tra xem có thể thỏa toàn bộ yêu cầu chương trình về mặt logic hay không:

- Tổng và từng nhóm tín chỉ có thể đạt đồng thời.
- Các học phần tự chọn được phép kết hợp với nhau.
- Các quan hệ bắt buộc không tạo mâu thuẫn.
- Học phần ngừng dạy có đường thay thế hợp lệ cho khóa đang học.
- Không tính một học phần hai lần trong hai nhóm nếu chương trình không cho phép.

Ví dụ: nhóm tự chọn yêu cầu 6 tín chỉ, danh mục có hai học phần 3 tín chỉ, nhưng chính sách cấm tính đồng thời vì nội dung tương đương. Nhìn tổng danh mục sẽ thấy 6; thực tế nhóm chỉ có thể tích lũy 3.

### 4.2. Khả thi theo thời gian

Thêm thứ tự kỳ, chuỗi tiên quyết, kỳ mở, tải học và thời hạn hoàn thành. Một chuỗi sáu học phần phải học nối tiếp cần ít nhất sáu kỳ nếu mỗi học phần chiếm một kỳ và kết quả được dùng ở kỳ ngay sau. Tổng tín chỉ nhỏ không làm chuỗi này ngắn lại.

Nếu có các đợt học ngắn trong cùng một kỳ, phải dùng mốc bắt đầu, kết thúc và chốt kết quả thực tế. Không suy ra có thể học nối tiếp chỉ vì hai học phần cùng gắn nhãn “kỳ 3”.

### 4.3. Khả thi về tổ chức đào tạo

Thêm lớp học phần có thể chọn, lịch học, lịch thi, chỗ học, thực tập, giảng viên và điều kiện cơ sở vật chất. Phương án sử dụng hai lớp trùng lịch không phải lộ trình thực hiện được, dù các học phần hoàn toàn hợp lệ về tiên quyết.

Lịch thi có thể được xếp sau lịch đăng ký. Khi chưa có lịch thi, phải ghi rõ phần kiểm tra còn thiếu hoặc cơ chế bảo đảm của cơ sở, không mặc nhiên kết luận “không trùng”.

### 4.4. Khả thi có dự phòng

Thử một số biến cố được xác định trước: không đạt học phần trên chuỗi quan trọng, lớp bị hủy, hết suất, kết quả bị chậm hoặc hồ sơ công nhận không được duyệt.

Một lộ trình có đường đi trong điều kiện mọi học phần đều đạt là **khả thi danh nghĩa**. Nó chưa chứng minh sinh viên còn đường hoàn thành sau một lần học lại. Báo cáo phải nói rõ đã thử những biến cố nào; không gọi một phương án là “an toàn” khi chỉ kiểm tra tình huống thuận lợi.

## 5. Mô hình hóa ràng buộc phục vụ kiểm tra

### 5.1. Nhóm yêu cầu và số tín chỉ

Mỗi yêu cầu cần thể hiện:

- Phải hoàn thành toàn bộ danh sách, chọn một, chọn một số lượng, hay đạt một khoảng tín chỉ.
- Có được tính chéo giữa các nhóm không.
- Học phần tương đương hoặc thay thế nào được chấp nhận, áp dụng cho khóa và thời gian nào.
- Có yêu cầu riêng như thực tập, đồ án, chuẩn năng lực hoặc nghĩa vụ tài chính không.

Tách rõ **đạt yêu cầu học thuật** với **đủ điều kiện ra quyết định tốt nghiệp**. Nếu mô hình chỉ kiểm tra học phần, kết luận phải giới hạn ở phần học phần. Không tự bỏ qua chuẩn đầu ra, hồ sơ, học phí hay điều kiện khác nếu chương trình thực tế có quy định.

### 5.2. Quan hệ giữa học phần

| Loại ràng buộc | Cách hiểu cần xác nhận | Ảnh hưởng đến lộ trình |
|---|---|---|
| Tiên quyết `A → B` | Phải có kết quả `A` đủ điều kiện trước mốc kiểm tra của `B` | Tạo khoảng cách thời gian tối thiểu |
| Điều kiện AND | `B` cần cả `A1` và `A2` | Phải chờ điều kiện hoàn thành muộn hơn |
| Điều kiện OR | `B` chấp nhận một trong các nhánh hợp lệ | Chọn nhánh có thể thực hiện, không ép học cả hai |
| Song hành | Được hoặc buộc học cùng thời gian theo định nghĩa của cơ sở | Kiểm tra tải và lịch của cả nhóm |
| Ngưỡng tín chỉ | Cần một số tín chỉ đã tích lũy trước mốc xác định | Không thay bằng số tín chỉ đang đăng ký |
| Loại trừ/tương đương | Hai học phần không được tính đồng thời hoặc chỉ thay thế có điều kiện | Tránh cộng trùng và chọn sai nhánh |

Với đồ thị **chỉ gồm tiên quyết nghiêm ngặt**, chu trình `A → B → A` là mâu thuẫn nếu người học chưa có kết quả hoặc một đường miễn/thay thế hợp lệ để thỏa các điều kiện. Tuy nhiên, không được đánh đồng mọi chu trình hiển thị với lỗi:

- Hai học phần có quan hệ song hành có thể là một nhóm học cùng kỳ.
- Một nhánh OR khác có thể giúp đi vào chuỗi mà không cần nhánh gây vòng.
- Một học phần tương đương đã được công nhận có thể thỏa điều kiện cho người học cụ thể.

Do đó, phát hiện chu trình là tín hiệu cần phân tích đúng loại quan hệ và logic điều kiện. Nó không thay thế việc kiểm chứng đầy đủ các lựa chọn của chương trình.

### 5.3. Thời gian, kết quả và tải học

Đối với từng lần đăng ký dự kiến, cần kiểm tra đồng thời:

1. Người học được phép đăng ký tại mốc áp dụng.
2. Tất cả điều kiện tiên quyết và ngưỡng tín chỉ đã được thỏa bằng dữ liệu hợp lệ.
3. Học phần có lớp hoặc kế hoạch mở phù hợp trong khoảng thời gian đó.
4. Tổng tải học không vượt mức áp dụng cho người học, kể cả phần học lại nếu chính sách tính vào tải.
5. Lịch học, lịch thi và điều kiện di chuyển không mâu thuẫn theo quy tắc cơ sở.
6. Có chỗ hoặc có trạng thái điều kiện được công khai, như “đang chờ suất”.

Nên giữ ba đại lượng riêng: **tín chỉ đăng ký trong kỳ**, **tín chỉ tích lũy được công nhận**, và **tín chỉ được phân bổ vào từng yêu cầu chương trình**. Chúng có thể khác nhau. Người học học lại một học phần 3 tín chỉ vẫn dùng tải học của kỳ đó, nhưng không vì thế được cộng thêm 3 tín chỉ tích lũy lần thứ hai.

### 5.4. Những điều kiện tối thiểu để một phương án hợp lệ

Gọi một phương án là bảng phân bổ các lần đăng ký dự kiến vào kỳ và lớp. Phương án chỉ được chấp nhận khi:

```text
Đúng chương trình và chính sách áp dụng
AND mọi yêu cầu hoàn thành được thỏa
AND mọi điều kiện đăng ký được thỏa tại đúng mốc
AND mọi kỳ có tải học hợp lệ
AND các lớp được chọn có thể tổ chức và không xung đột lịch
AND việc sử dụng chỗ học không vượt phần cung ứng được phép
AND kết quả cần thiết có hiệu lực trước hạn xét hoàn thành.
```

Nếu lớp hoặc kết quả chưa được xác nhận, vẫn có thể lập phương án **có điều kiện**, nhưng phải giữ nguyên nhãn điều kiện đó ở kết luận. Không chuyển một giả định thành dữ kiện chỉ vì hệ thống đã tìm được lịch.

## 6. Sản phẩm mẫu: kiểm tra chương trình giả định của khóa K26

### 6.1. Hồ sơ tình huống

Cơ sở đào tạo **Minh An, giả định**, muốn kiểm tra một chương trình rút gọn dùng cho thực hành phân tích:

| Thuộc tính | Giá trị |
|---|---|
| Chương trình áp dụng | `CT-MA-K26-v1.0`, khóa K26 |
| Chính sách học vụ | `HV-MA-2026-v1.0`, chỉ dùng cho tình huống này |
| Quy mô yêu cầu | 36 tín chỉ: 30 bắt buộc và 6 tự chọn |
| Thời gian kiểm tra | Sáu kỳ chính `P1` đến `P6`; không có kỳ phụ trong mô hình |
| Tải học | Tối đa 6 tín chỉ mỗi kỳ; không đặt mức tải tối thiểu trong bài tập |
| Điều kiện tiên quyết | Phải đạt trước lúc đăng ký kỳ tiếp theo |
| Thời điểm kết quả | Giả định kết quả được chốt trước đợt đăng ký kỳ kế tiếp |
| Học phần tự chọn | Chọn hai học phần khác nhau trong `X`, `Y`, `Z`; mỗi học phần tính tối đa một lần |
| Sinh viên ban đầu | Chưa tích lũy và chưa được công nhận tín chỉ nào |
| Ranh giới kết luận | Hoàn thành phần yêu cầu học phần; không mô hình hóa thêm điều kiện tốt nghiệp ngoài bảng |

`P1`, `P3`, `P5` là các kỳ thứ nhất của từng năm học; `P2`, `P4`, `P6` là các kỳ thứ hai. “Kỳ lẻ/chẵn” bên dưới chỉ là cách gọi ngắn cho lịch mở trong tình huống, không phải quy tắc của mọi trường.

### 6.2. Danh mục và điều kiện

Tất cả học phần có 3 tín chỉ.

| Mã | Học phần | Nhóm | Điều kiện trước đăng ký | Kỳ có kế hoạch mở |
|---|---|---|---|---|
| A | Nền tảng ngành | Bắt buộc | Không | P1, P3, P5 |
| B | Toán ứng dụng | Bắt buộc | Không | P1 đến P6 |
| C | Lập trình | Bắt buộc | Đạt A | P2, P4, P6 |
| D | Cơ sở dữ liệu | Bắt buộc | Đạt A | P2, P4, P6 |
| E | Thuật toán | Bắt buộc | Đạt C | P3, P5 |
| F | Thiết kế phần mềm | Bắt buộc | Đạt cả C và D | P3, P5 |
| G | Hệ thống ứng dụng | Bắt buộc | Đạt E | P4, P6 |
| H | Đồ án nghiệp vụ | Bắt buộc | Đạt cả E và F | P4, P6 |
| I | Thực tập | Bắt buộc | Đạt H và tích lũy ít nhất 24 tín chỉ | P5 |
| J | Đồ án kết thúc | Bắt buộc | Đạt I | P6 |
| X | Chuyên đề phân tích | Tự chọn | Đạt B | P3, P5 |
| Y | Chuyên đề dữ liệu | Tự chọn | Đạt B | P2, P4, P6 |
| Z | Chuyên đề phát triển | Tự chọn | Đạt C | P3, P5 |

Mười học phần bắt buộc tạo thành 30 tín chỉ. Nhóm tự chọn có danh mục 9 tín chỉ nhưng chỉ cần chọn 6 tín chỉ theo quy tắc trên. Không được dùng cả 9 tín chỉ trong danh mục để kết luận người học đã có 39 tín chỉ.

Sơ đồ sau biểu diễn các tiên quyết của phần bắt buộc trong đúng tình huống này. Các mũi tên cùng đi vào một học phần là điều kiện **AND**, không phải các lựa chọn thay thế. Riêng `I` còn phải thỏa ngưỡng 24 tín chỉ đã tích lũy trước đăng ký.

```mermaid
flowchart LR
    A["A: Nền tảng ngành"] --> C["C: Lập trình"]
    A --> D["D: Cơ sở dữ liệu"]
    C --> E["E: Thuật toán"]
    C --> F["F: Thiết kế phần mềm"]
    D --> F
    E --> G["G: Hệ thống ứng dụng"]
    E --> H["H: Đồ án nghiệp vụ"]
    F --> H
    H --> I["I: Thực tập"]
    T["Ít nhất 24 tín chỉ đã tích lũy"] --> I
    I --> J["J: Đồ án kết thúc"]
```

Sơ đồ không thay thế bảng chương trình: `B` vẫn bắt buộc dù không nằm trên chuỗi tiên quyết này; nhóm tự chọn, kỳ mở, lịch và tải học vẫn phải kiểm tra riêng.

### 6.3. Bằng chứng có một lộ trình hoàn thành

Giả định tất cả học phần đều đạt ngay trong lần đăng ký dự kiến và các lớp cần thiết có thể mở:

| Kỳ | Các học phần | Tải kỳ | Tích lũy cuối kỳ | Điều kiện đáng chú ý |
|---|---|---:|---:|---|
| P1 | A, B | 6 | 6 | Chưa có tiên quyết |
| P2 | C, D | 6 | 12 | A đã đạt ở P1 |
| P3 | E, F | 6 | 18 | C, D đã đạt ở P2 |
| P4 | G, H | 6 | 24 | E, F đã đạt ở P3 |
| P5 | I, X | 6 | 30 | H và 24 tín chỉ đã có; B đã đạt |
| P6 | J, Y | 6 | 36 | I đã đạt; B đã đạt |

Kiểm tra số học: `6 kỳ × 6 tín chỉ = 36 tín chỉ`, gồm đủ 10 học phần bắt buộc và hai tự chọn `X`, `Y`.

Chuỗi `A → C → E → H → I → J` đã chiếm sáu kỳ liên tiếp. `H` còn cần `F`, và `F` cần cả `C`, `D`; bảng trên cũng thỏa nhánh này. Tại lúc đăng ký `I` ở P5, sinh viên đã có 24 tín chỉ sau P4, không phải đợi tính thêm tín chỉ của chính `I`.

Kết luận ở bước này: **có một lộ trình danh nghĩa hoàn thành phần học phần trong P6 theo kế hoạch mở đã nêu**. Chưa thể kết luận bảo đảm có suất hoặc đã kiểm tra lịch thực tế.

### 6.4. Bổ sung lớp và lịch để nâng mức bằng chứng

Giả sử các lớp P1 đến P4 đã được xác nhận đủ chỗ, không trùng lịch học hoặc thi cho lộ trình trên. Với P5 và P6, dữ liệu bổ sung là:

| Kỳ | Lớp học phần | Lịch học | Trạng thái tại thời điểm kiểm tra |
|---|---|---|---|
| P5 | I-05 | Sáng thứ Hai | Còn chỗ, đã xác nhận mở |
| P5 | X-05 | Chiều thứ Ba | Còn đúng một chỗ, đã xác nhận mở |
| P5 | Z-05 | Sáng thứ Hai, trùng I-05 | Còn chỗ, đã xác nhận mở |
| P6 | J-06 | Sáng thứ Hai | Đã xác nhận kế hoạch mở; chưa cấp suất cá nhân |
| P6 | Y-06 | Chiều thứ Ba | Đã xác nhận kế hoạch mở; chưa cấp suất cá nhân |

Giả định riêng cho bài tập: lịch thi của các lớp trong phương án không trùng, không có thời gian di chuyển bắt buộc và các lớp học theo tuần giống nhau. Trong dữ liệu thật, phải so cả ngày hiệu lực, tuần học, ca học, địa điểm và các buổi ngoại lệ; hai nhãn “thứ Hai” chưa đủ để kết luận trùng hay không trùng.

Ở đây:

- Nhánh `I-05 + X-05` không trùng lịch học, nhưng chưa bảo đảm suất `X-05` khi chưa đăng ký thành công.
- `Z-05` hợp lệ về tín chỉ tự chọn nhưng không thể thay `X-05` trong cùng phương án P5 vì trùng `I-05`.
- Các lớp P6 mới là cung ứng tương lai, chưa phải suất đã được giữ cho sinh viên.

Vì vậy, báo cáo phải ghi **khả thi có điều kiện về suất X-05 và cung ứng P6**. Không ghi “đã bảo đảm tốt nghiệp đúng hạn”.

### 6.5. Báo cáo đầu ra và lý do thiết kế

Sau khi đi từ hồ sơ đầu vào, phân bổ yêu cầu, dựng sáu kỳ rồi kiểm tra lớp, sản phẩm bàn giao có thể là báo cáo sau. Đây là **kế hoạch cho người học ban đầu**, chưa phải lịch sử đăng ký hay kết quả đã đạt.

| Trường báo cáo | Nội dung hoàn chỉnh cho ca cơ sở |
|---|---|
| Phạm vi áp dụng | Minh An giả định; K26; `CT-MA-K26-v1.0`; `HV-MA-2026-v1.0` |
| Ảnh chụp đầu vào | Người học chưa có kết quả; kế hoạch P1–P6 và trạng thái lớp đúng như mục 6.1–6.4; báo cáo thực tế phải ghi thêm thời điểm lấy dữ liệu |
| Yêu cầu cần hoàn thành | 10 học phần bắt buộc, 30 tín chỉ; 2 học phần khác nhau trong X/Y/Z, 6 tín chỉ; mỗi kết quả chỉ phân bổ một lần theo quy tắc tình huống |
| Phương án được chọn | P1: A,B; P2: C,D; P3: E,F; P4: G,H; P5: I-05,X-05; P6: J-06,Y-06; tải mỗi kỳ 6, cuối P6 đủ 36 tín chỉ nếu đều đạt |
| Mốc kiểm chứng quan trọng | H và 24 tín chỉ có sau P4, trước đăng ký I; chuỗi A–C–E–H–I–J đi qua sáu kỳ; lịch thi không trùng theo giả định bài tập |
| Kết luận | Khả thi có điều kiện cho phần yêu cầu học phần đến P6; không xác nhận đủ mọi điều kiện tốt nghiệp |
| Phụ thuộc chưa hoàn tất | Chưa xác nhận suất cá nhân X-05, J-06, Y-06; các kết quả tương lai đều là giả định đạt |
| Sự kiện cần kiểm tra lại | Không đạt trên chuỗi tiên quyết, thay đổi kết quả/công nhận/chính sách, hết suất, đổi lịch hoặc hủy lớp; đầu mối đào tạo cần rà lại lộ trình trước khi xác nhận đăng ký liên quan |

Ba lựa chọn thiết kế quyết định chất lượng báo cáo:

1. **Tách kế hoạch khỏi dữ kiện đã có:** Bảng lộ trình chứng minh một đường đi dưới giả định đạt, không tạo ra lần đăng ký hay tín chỉ thực tế. Nhờ đó kết luận không hứa trước kết quả thi.
2. **Kiểm tra tại mốc sử dụng:** Ngưỡng của I được kiểm tra bằng 24 tín chỉ sau P4, không cộng trước I hoặc X ở P5. Điều này ngăn lộ trình tự dùng kết quả tương lai để mở chính nó.
3. **Tách phù hợp học thuật khỏi quyền có suất:** X-05 phù hợp lịch nhưng còn tranh chỗ; J-06 và Y-06 là cung ứng tương lai. Các phụ thuộc được giữ ngay trong kết luận để người tư vấn không hiểu nhầm thành bảo đảm.

**Nhánh ngoại lệ đầu-cuối:** Nếu X-05 hết chỗ và người học chỉ vào danh sách chờ, giữ nguyên các yêu cầu còn thiếu, đánh dấu nhánh P5 chưa có suất, loại thay thế trực tiếp bằng Z-05 vì trùng I-05, rồi tìm lại tổ hợp trên toàn thời gian còn lại. Nếu người học sau đó được gọi nhận suất X-05, phải kiểm tra lại điều kiện, lịch, tải và thời hạn chấp nhận theo chính sách trước khi xác nhận. Chỉ sau xác nhận mới cập nhật thành đã có suất X-05; các giả định đạt và cung ứng P6 vẫn còn. Không suy từ thất bại một nhánh thành không thể hoàn thành toàn chương trình.

## 7. Cách tiến hành kiểm tra và giải thích kết quả

### Bước 1: Chụp trạng thái người học và quy tắc áp dụng

Chọn chương trình của khóa, chính sách hiệu lực và các quyết định cá nhân đã duyệt. Phân loại kết quả thành đã có hiệu lực, đang chờ xác nhận, chưa đạt, đang học hoặc chưa đăng ký. Ghi lại thời điểm chụp dữ liệu.

Không sử dụng điểm của lần thi đã bị thay thế hoặc quyết định công nhận đã bị thu hồi như kết quả còn hiệu lực. Quy tắc lựa chọn kết quả cần đúng mục đích: kết quả dùng xét tiên quyết có thể không trùng quy tắc tính điểm trung bình.

### Bước 2: Tính phần yêu cầu còn thiếu

Phân bổ kết quả hợp lệ vào yêu cầu bắt buộc và từng nhóm tự chọn. Xử lý tương đương, thay thế và giới hạn dùng chung trước khi trừ số tín chỉ còn thiếu.

Một quyết định công nhận 3 tín chỉ có thể chỉ giảm yêu cầu ở một nhóm nhất định. Không tự chuyển sang nhóm khác để làm đẹp tổng.

### Bước 3: Kiểm tra mâu thuẫn cấu trúc

Tìm học phần bắt buộc không còn đường mở hoặc thay thế, chu trình tiên quyết nghiêm ngặt, nhóm tự chọn không có đủ tổ hợp hợp lệ và các ngưỡng không thể đạt trước mốc cần dùng.

Ví dụ: nếu `I` yêu cầu 36 tín chỉ tích lũy trước đăng ký trong khi chính `I` và `J` chiếm 6 tín chỉ bắt buộc cuối cùng, chương trình 36 tín chỉ có thể tự khóa nếu không có nguồn tích lũy bổ sung được chấp nhận. Cần xác minh ý nghĩa ngưỡng và cách tính, không âm thầm tính tín chỉ tương lai.

### Bước 4: Dựng phương án theo thời gian

Xếp học phần vào các kỳ có thể mở, kiểm tra tiên quyết, tải học và các lựa chọn tự chọn. Tìm phương án hoàn tất trước hạn. Có thể thử nhiều nhánh, nhưng không kết luận vô nghiệm chỉ vì chiến lược “chọn học phần sớm nhất” đã thất bại.

Với các quan hệ tiên quyết đơn giản, chuỗi dài nhất cung cấp một **cận dưới** về số kỳ cần thiết. Nó chưa phải lời giải đầy đủ vì chưa xử lý lịch mở thưa, tải học, lựa chọn OR, ngưỡng tín chỉ và xung đột lớp.

### Bước 5: Gắn vào lớp học phần thực tế

Đối chiếu từng học phần với lớp, lịch học, lịch thi, chỗ còn lại và điều kiện tổ chức. Nếu chỉ có lịch mở dự kiến, giữ phương án ở mức có điều kiện.

Không cộng số chỗ của các lớp trùng lịch để nói người học có đủ lựa chọn. Một sinh viên phải chọn được **một tổ hợp lớp đồng thời hợp lệ**.

### Bước 6: Thử biến cố và xác định phương án sửa

Thử biến cố tại các nút nhạy cảm: học phần mở mỗi năm một lần, lớp duy nhất, ngưỡng trước thực tập hoặc học phần đứng trước đồ án kết thúc. Với mỗi biến cố, tìm lại phương án trên phần thời gian còn lại và nêu rõ điều kiện mới.

Nếu đề xuất mở thêm lớp, tăng tải, công nhận tương đương hoặc gia hạn, đây mới là **phương án cần quyết định**. Chưa được đưa vào đường hoàn thành như một quyền đã có.

### Bước 7: Lưu bằng chứng và lý do kết luận

Đầu ra nên gồm:

- Chương trình, khóa, chính sách và thời điểm dữ liệu.
- Phần yêu cầu đã thỏa và còn thiếu.
- Bảng lộ trình theo kỳ, lớp và tải học, kèm giả định kết quả.
- Mức kết luận, hạn hoàn thành và các phụ thuộc chưa xác nhận.
- Ràng buộc gây bế tắc hoặc làm trễ, nếu có.
- Biện pháp khắc phục, người có thẩm quyền và mốc cần quyết định.

## 8. Các biến cố phải kiểm chứng bằng cùng chương trình áp dụng

### 8.1. Không đạt C và phải học lại

Xét ca độc lập: ở cuối P2, `D` đạt nhưng `C` chưa đạt. Theo giả định của ca này, không có lần thi bổ sung tạo kết quả đạt trước đăng ký P3, không có công nhận thay thế và không có ngoại lệ học vụ.

- P3 chưa thể học `E` hoặc `F` vì cả hai đều cần `C`.
- Lần mở sớm tiếp theo của `C` là P4.
- Nếu đạt `C` ở P4, sớm nhất `E`, `F` là P5.
- `H` sớm nhất là P6.
- `I` cần `H` đã đạt nên không thể học trước khi kết thúc P6; `J` còn phải đi sau `I`.

Do đó, **không thể hoàn thành trong P6 với các quy tắc và cung ứng đã cho**, dù có thể lấp kỳ trống bằng tự chọn. Vấn đề nằm ở thứ tự tiên quyết, không chỉ ở số tín chỉ còn thiếu.

Không suy ra chắc chắn hoàn thành ở P8: dữ liệu bài tập mới có kế hoạch đến P6. Muốn xét thời gian sau P6 phải có chính sách thời hạn và lịch mở tương ứng. Một đề xuất kỳ phụ hay lớp đặc biệt chỉ có tác dụng sau khi được cơ sở chấp thuận và chứng minh đủ khoảng thời gian xử lý kết quả.

### 8.2. Thi bổ sung và phúc khảo

Tách hai ca khác với ca học lại ở trên:

| Ca | Dữ kiện mới | Ảnh hưởng đến lộ trình |
|---|---|---|
| Có lần thi bổ sung hợp lệ | Vẫn thuộc lần đăng ký C ở P2, kết quả đạt được chốt trước mốc kiểm tra P3 | Có thể khôi phục điều kiện học E, F ở P3 nếu mọi quy tắc khác đều thỏa |
| Đang chờ phúc khảo C | Chưa có quyết định điều chỉnh kết quả có hiệu lực tại mốc kiểm tra | Không được khẳng định đã đạt C; chỉ lập nhánh có điều kiện |
| Phúc khảo được duyệt quá muộn | Kết quả mới không kịp mốc đăng ký theo chính sách đang áp dụng | Chưa tự động có quyền vào E, F; cần kiểm tra cơ chế bổ sung/ngoại lệ nếu cơ sở có quy định |

Phúc khảo là quy trình xem xét lại kết quả một lần đánh giá, không mặc nhiên là một lần thi mới hoặc một lần đăng ký mới. Nếu không có quy định cho đăng ký có điều kiện trong khi chờ kết quả, không được tự tạo quyền này để giữ lộ trình.

### 8.3. Tranh suất cuối và danh sách chờ

Xét hai sinh viên đã thỏa toàn bộ điều kiện và cùng chọn chỗ cuối của `X-05`:

- Trước xử lý đăng ký, cả hai có thể nhìn thấy một phương án danh nghĩa chứa `X-05`.
- Sau khi phân bổ, tổng số đăng ký chiếm chỗ không được vượt sức chứa được phép.
- Chỉ sinh viên có đăng ký được xác nhận mới được coi là đã có suất đó.
- Sinh viên vào danh sách chờ chưa được tính là đã có chỗ học. Thứ tự và cách chuyển từ chờ sang chính thức phải theo chính sách cơ sở, không tự mặc định là đến trước được trước.

Nếu một suất được trả lại, cần đánh giá lại điều kiện người nhận theo quy tắc tại thời điểm chuyển trạng thái. Người đó có thể đã đăng ký lớp khác trùng lịch hoặc đã hết thời hạn chấp nhận suất.

Trong tình huống, thay `X-05` bằng `Z-05` sẽ trùng `I-05`. Điều này chứng minh **nhánh thay thế trực tiếp ở P5 không hợp lệ**, chưa tự nó chứng minh mọi cách sắp xếp lại toàn bộ chương trình đều thất bại. Muốn kết luận không còn đường, phải kiểm tra các nhánh khác trong toàn bộ thời gian còn lại.

### 8.4. Công nhận tín chỉ đã được phê duyệt

Xét ca độc lập: trước đăng ký P2, sinh viên được công nhận tương đương `C`, đủ 3 tín chỉ, theo quyết định áp dụng cho `CT-MA-K26-v1.0`. Quyết định xác nhận kết quả này được dùng cho cả yêu cầu bắt buộc và điều kiện tiên quyết; không đặt thêm thay đổi nào khác.

Một phương án là:

| Kỳ/mốc | Học phần hoặc kết quả | Tín chỉ mới được tính | Tích lũy |
|---|---|---:|---:|
| Cuối P1 | Đạt A, B | 6 | 6 |
| Trước P2 | Công nhận C | 3 | 9 |
| P2 | D, Y | 6 | 15 |
| P3 | E, F | 6 | 21 |
| P4 | G, H | 6 | 27 |
| P5 | I, X | 6 | 33 |
| P6 | J | 3 | 36 |

Tín chỉ `C` được tính một lần; không cần tạo một lần đăng ký giả để làm nguồn cho quyết định công nhận. Tải P2 vẫn là 6 tín chỉ đang đăng ký, còn 3 tín chỉ công nhận là kết quả có trước kỳ này theo giả định của ca.

Công nhận tín chỉ giúp giảm khối lượng phải học và tạo dư địa về tải, nhưng **không tự động rút ngắn đến P5**: `D → F → H → I → J` vẫn buộc các mốc P2 đến P6 theo lịch đã cho.

Nếu hồ sơ mới ở trạng thái đề nghị, hoặc quyết định chỉ miễn học mà không ghi rõ tín chỉ và mục đích sử dụng, không được áp dụng phép tính này. Cần xác định đúng hiệu lực, phạm vi tương đương và cách phân bổ vào yêu cầu.

### 8.5. Thay chương trình giữa chừng

Nếu cơ sở ban hành `CT-MA-K27-v1.0`, không tự chuyển sinh viên K26 sang bản đó để giải nút thắt. Cần có quy tắc chuyển tiếp hoặc quyết định chuyển chương trình hợp lệ, kèm bảng đối chiếu:

- Kết quả cũ thỏa yêu cầu mới nào.
- Tín chỉ nào còn được tính, tín chỉ nào không dùng được trong yêu cầu mới.
- Điều kiện tiên quyết nào thay đổi.
- Người học còn bao nhiêu thời gian và phải hoàn thành thêm điều kiện nào.

Phải kiểm tra lại lộ trình sau chuyển đổi. Một bản chương trình mới có tổng tín chỉ thấp hơn vẫn có thể làm người học phải học thêm do thay cấu trúc nhóm hoặc quan hệ tiên quyết.

## 9. Từ một sinh viên đến cả khóa

“Mỗi sinh viên đều có một lộ trình nếu xét riêng” không chứng minh cả khóa cùng hoàn thành được. Nhiều lộ trình cá nhân có thể đang sử dụng cùng một suất học hoặc cùng một nơi thực tập.

Ví dụ độc lập: có 80 sinh viên cần một học phần bắt buộc trong kỳ cuối, nhưng các lớp đã xác nhận chỉ có tổng cộng 60 chỗ và không có hình thức thay thế được duyệt. Thiếu ít nhất 20 chỗ cho nhu cầu đó. Chỉ cho 20 người vào danh sách chờ không làm biến mất thiếu hụt cung ứng.

Một kiểm tra năng lực cung ứng cần xét:

1. Số người thực sự đủ điều kiện tại từng kỳ, không chỉ quy mô tuyển sinh ban đầu.
2. Nhu cầu bắt buộc, nhu cầu tự chọn và người học lại từ các khóa trước.
3. Chỗ có thể dùng cho đúng đối tượng, sau các phần dành riêng theo quy tắc.
4. Khả năng ghép người học vào tổ hợp lớp không trùng lịch.
5. Sức chứa của thực tập, đồ án, người hướng dẫn và các hoạt động ngoài lớp thông thường.
6. Khả năng lớp bị hủy do không đủ điều kiện tổ chức, nếu chính sách có quy định.

Điều kiện “tổng chỗ không nhỏ hơn tổng nhu cầu” chỉ là kiểm tra sơ bộ. Có đủ 80 chỗ nhưng một nửa nằm ở các lớp trùng với lớp bắt buộc khác thì vẫn có thể không phân bổ được cho 80 người.

Đầu ra cho cấp khóa nên chỉ rõ học phần/kỳ gây thiếu hụt và tác động tới thời hạn, thay vì chỉ đưa tỷ lệ hoàn thành trung bình. Không dùng một tỷ lệ trung bình tốt để che việc một nhóm người học không còn đường hoàn thành.

## 10. Phân loại kết luận và điều kiện thay đổi kết luận

| Mức kết luận | Bằng chứng cần có | Cách diễn đạt phù hợp |
|---|---|---|
| Chưa đủ dữ liệu | Thiếu quy tắc, lịch mở hoặc trạng thái kết quả quan trọng | Chưa xác định được lộ trình vì chưa chốt phiên bản chính sách công nhận |
| Khả thi danh nghĩa | Có phương án học phần/kỳ thỏa cấu trúc và các giả định đã ghi | Có đường hoàn thành P6 nếu đạt các học phần theo kế hoạch |
| Khả thi có điều kiện | Có phương án nhưng còn phụ thuộc chưa được xác nhận | Cần có suất X-05 và duy trì cung ứng J-06, Y-06 |
| Khả thi theo dữ liệu đã xác nhận | Có phương án thỏa các ràng buộc đã xác nhận trong phạm vi kiểm tra | Có phương án theo ảnh chụp hiện tại; các kỳ tương lai vẫn cần được theo dõi |
| Không khả thi trong phạm vi đã xét | Có mâu thuẫn ràng buộc hoặc đã kiểm tra đủ các nhánh trong phạm vi xác định | Không thể hoàn tất trước P6 sau khi C chỉ có thể đạt sớm nhất ở P4 |
| Chưa tìm thấy phương án | Quá trình tìm kiếm chưa đủ để chứng minh vô nghiệm | Chưa tìm được lịch trong số nhánh đã thử; cần tiếp tục kiểm tra |

Không dùng “chưa tìm thấy” như đồng nghĩa với “không thể”. Ngược lại, khi đã có chứng minh rõ bằng chuỗi bắt buộc vượt thời hạn, không cần liệt kê vô hạn các lịch tự chọn không ảnh hưởng chuỗi đó.

Mọi kết luận cần nêu **sự kiện làm mất hiệu lực**: kết quả bị thay đổi, quyết định công nhận bị điều chỉnh, lớp bị hủy, lịch bị đổi, suất học thay đổi, hoặc chính sách chuyển tiếp có hiệu lực. Khi một sự kiện xảy ra, kiểm tra lại từ trạng thái mới, không tiếp tục dùng báo cáo cũ như một cam kết.

## 11. Yêu cầu nghiệp vụ và tình huống nghiệm thu

Các yêu cầu dưới đây là yêu cầu miền đào tạo, cần được cụ thể hóa bằng chính sách của cơ sở triển khai:

| Mã | Yêu cầu nghiệp vụ | Bằng chứng nghiệm thu điển hình |
|---|---|---|
| EDU-PATH-01 | Kết luận sử dụng đúng chương trình của khóa và chính sách áp dụng | K26 không tự nhận quy tắc K27 khi chưa có quyết định chuyển tiếp |
| EDU-PATH-02 | Tách tín chỉ tích lũy, tải học và phân bổ yêu cầu | Học lại C chiếm tải của kỳ học lại nhưng không nhân đôi tín chỉ C |
| EDU-PATH-03 | Kiểm tra điều kiện ở đúng mốc thời gian | I không được thỏa ngưỡng 24 bằng cách cộng tín chỉ đang dự định học tại P5 |
| EDU-PATH-04 | Mỗi phương án chỉ dùng tổ hợp lớp hợp lệ | Không chọn đồng thời I-05 và Z-05 khi lịch thực tế trùng nhau |
| EDU-PATH-05 | Không hứa cùng một suất cho nhiều đăng ký | Hai yêu cầu tranh suất cuối chỉ có số xác nhận phù hợp sức chứa được phép |
| EDU-PATH-06 | Giữ trạng thái chờ là một điều kiện chưa hoàn tất | Có tên trong danh sách chờ X-05 không được hiển thị là đã có suất X-05 |
| EDU-PATH-07 | Chỉ dùng kết quả có hiệu lực theo chính sách | Phúc khảo đang xử lý không tự biến C chưa đạt thành đạt |
| EDU-PATH-08 | Giải thích lý do không khả thi | Ca C phải học lại ở P4 chỉ ra chuỗi bị đẩy qua P6 |
| EDU-PATH-09 | Truy vết công nhận và thay thế tín chỉ | Mỗi yêu cầu được thỏa từ quyết định/kết quả nào, theo phạm vi nào |
| EDU-PATH-10 | Không giữ kết luận cũ sau thay đổi quan trọng | Khi X-05 bị hủy, phương án bị đánh dấu cần kiểm tra lại |

Ngoài các ca riêng lẻ, cần kiểm tra ranh giới:

- Đúng bằng tải tối đa so với vượt một tín chỉ.
- Kết quả chốt trước, đúng tại và sau mốc điều kiện theo cách xác định mốc của cơ sở.
- Hai lớp trùng một phần thời gian so với hai lớp cùng thứ nhưng khác tuần.
- Tự chọn đủ tổng tín chỉ nhưng sai số học phần khác nhau hoặc sai nhóm.
- Một học phần có hai kết quả hợp lệ cho các mục đích khác nhau.
- Quyết định công nhận hợp lệ cho khóa này nhưng không áp dụng cho khóa khác.
- Lớp còn chỗ tại lúc lập kế hoạch nhưng hết chỗ tại lúc đăng ký.
- Bảo lưu hoặc thay đổi thời hạn làm ảnh hưởng số kỳ còn lại theo chính sách cụ thể.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng bản K27 vì mới hơn để kiểm tra sinh viên K26 | Bỏ quan hệ áp dụng và chuyển tiếp; có thể miễn hoặc thêm sai yêu cầu | Sai: chọn bản mới nhất. Đúng: khóa `CT-MA-K26-v1.0`, chỉ đổi khi có quyết định/quy tắc chuyển tiếp hợp lệ rồi đối chiếu lại từng yêu cầu |
| Chỉ cộng danh mục đủ 36 tín chỉ rồi kết luận khả thi | Bỏ thứ tự, nhóm và kỳ mở; chuỗi bắt buộc có thể vượt hạn | Dựng bảng kỳ với tải, mốc kết quả và từng nhóm; đối chiếu chuỗi A–C–E–H–I–J trước khi chốt P6 |
| Cộng tín chỉ dự kiến của I để đạt ngưỡng đăng ký chính I | Lẫn tích lũy đã có với tải dự kiến, tạo điều kiện tự thỏa | Chốt ảnh kết quả trước đăng ký; trong ca cơ sở dùng 24 tín chỉ cuối P4, không dùng 6 tín chỉ P5 |
| Tính học lại hoặc thi bổ sung thành tín chỉ mới lần nữa | Lẫn học phần, lần đăng ký và lần thi; tổng tích lũy tăng giả | Giữ riêng lịch sử; lần học lại chiếm tải theo chính sách, còn C chỉ đóng góp 3 tín chỉ vào yêu cầu được phép tính một lần |
| Xem danh sách chờ là đã có suất hoặc thay X-05 bằng Z-05 chỉ vì cùng 3 tín chỉ | Bỏ trạng thái phân bổ và lịch lớp; có thể vượt sức chứa hoặc trùng I-05 | Chỉ dùng suất đã xác nhận cho mức bằng chứng tương ứng; đánh dấu chờ là phụ thuộc, kiểm tra tổ hợp lịch và điều kiện khi được gọi nhận chỗ |
| Thử một lịch không thành công rồi ghi “không khả thi” | Nhầm thất bại của cách tìm với bằng chứng vô nghiệm; có thể bỏ lỡ nhánh khác | Ghi “chưa tìm thấy phương án” nếu còn nhánh chưa xét; chỉ kết luận không khả thi trong phạm vi đã nêu khi có chứng minh, như chuỗi sau học lại C vượt P6 |

## Bài thực hành

Các bài dưới đây là **các ca độc lập**, cùng dùng `CT-MA-K26-v1.0` và `HV-MA-2026-v1.0` của Minh An giả định ở mục 6, trừ thay đổi được nêu. Không cộng dồn biến cố. Các kết quả tương lai chỉ là giả định để tìm lộ trình, không phải dữ kiện đã đạt.

1. **Cơ bản — lập bằng chứng:** Người học chưa có kết quả, mọi học phần dự kiến đều đạt và dùng đúng lịch mở mục 6.2. Lập bảng sáu kỳ gồm học phần, tải và tích lũy để thỏa 36 tín chỉ; nêu mốc thỏa ngưỡng vào I và mức kết luận khi chưa cấp suất cá nhân cho các lớp tương lai.
2. **Phân bổ công nhận:** Sinh viên được công nhận C trước P2 với đầy đủ phạm vi như mục 8.4, các kết quả khác theo ca cơ sở. Lập bảng P1–P6 tách tải học với tín chỉ công nhận, kiểm tra tổng tích lũy, và chỉ ra chuỗi khiến chưa thể suy ra hoàn thành P5.
3. **Biên học lại:** Người học chưa đạt C ở P2, không có kết quả thay thế trước P3 và chỉ có thể học lại C ở P4. Lập bảng kỳ sớm nhất của C, E/F, H, I và J trong phạm vi dữ liệu đã có. Kết luận việc tăng tự chọn P3 có cứu hạn P6 không; không tự đặt lịch mở sau P6.
4. **Ngoại lệ cung ứng:** Ở đầu P5, người học có H và 24 tín chỉ; chỉ còn I-05, X-05, Z-05 như bảng lịch. X-05 hết chỗ, sinh viên vào danh sách chờ. Viết kết luận tư vấn tối đa ba câu và ít nhất ba kiểm tra cần thực hiện nếu được gọi nhận chỗ; phân biệt nhánh P5 không hợp lệ với toàn bộ bài toán không có lời giải.
5. **Thiết kế quyết định:** C chưa đạt ở P2, hồ sơ phúc khảo đang xử lý và dự kiến có kết quả sau mốc kiểm tra đăng ký P3; chưa có chính sách bổ sung về xử lý kết quả muộn trong dữ liệu. Thiết kế bảng gồm thông tin chính sách còn thiếu, hai nhánh quyết định khi cơ sở cho phép hoặc không cho phép cơ chế bổ sung hợp lệ, và sự kiện buộc đánh giá lại. Đầu ra phải nêu rõ khi nào mới được dùng C để vào E/F, không tự duyệt ngoại lệ.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **Bài 1:** Một đáp án là bảng sau. Mỗi kỳ đúng tải tối đa 6; cuối P4 có H và 24 tín chỉ trước đăng ký I nên không dùng tín chỉ tương lai để vượt ngưỡng. Đủ 30 tín chỉ bắt buộc và 6 tự chọn X/Y; kết luận vẫn có điều kiện về kết quả, suất và cung ứng tương lai.

   | Kỳ | Học phần | Tải | Tích lũy cuối kỳ |
   |---|---|---:|---:|
   | P1 | A, B | 6 | 6 |
   | P2 | C, D | 6 | 12 |
   | P3 | E, F | 6 | 18 |
   | P4 | G, H | 6 | 24 |
   | P5 | I, X | 6 | 30 |
   | P6 | J, Y | 6 | 36 |

2. **Bài 2:** C đóng góp 3 tín chỉ công nhận trước P2, không phải tải đăng ký P2; các học phần tại cơ sở đóng góp 33, tổng 36. Không cộng C lần nữa. Chuỗi D–F–H–I–J vẫn đi qua P2–P6, nên giảm khối lượng phải học chưa đủ để rút ngắn thời gian.

   | Kỳ/mốc | Kết quả hoặc học phần | Tải đăng ký kỳ | Tín chỉ công nhận mới | Tích lũy |
   |---|---|---:|---:|---:|
   | P1 | A, B | 6 | 0 | 6 |
   | Trước P2 | Công nhận C | Không phát sinh đăng ký | 3 | 9 |
   | P2 | D, Y | 6 | 0 | 15 |
   | P3 | E, F | 6 | 0 | 21 |
   | P4 | G, H | 6 | 0 | 27 |
   | P5 | I, X | 6 | 0 | 33 |
   | P6 | J | 3 | 0 | 36 |

3. **Bài 3:** Không thể bù bằng tự chọn, vì tín chỉ tự chọn không thay điều kiện C của E/F. Bảng cho thấy chuỗi bắt buộc đã vượt hạn, không cần giả định lịch sau P6 để chứng minh điều đó.

   | Học phần | Kỳ sớm nhất trong phạm vi dữ liệu | Lý do |
   |---|---|---|
   | C | P4 | Chỉ mở kỳ chẵn và đã lỡ kết quả P2 |
   | E, F | P5 | C phải đạt trước đăng ký; F còn cần D |
   | H | P6 | Cần cả E và F đã đạt |
   | I | Không trong P1–P6 | H chưa đạt trước lần mở I ở P5 |
   | J | Không trong P1–P6 | Cần I đã đạt; chưa có I hợp lệ trước P6 |

   Không khẳng định P7/P8 hoàn thành vì chưa có cung ứng hay chính sách thời hạn sau P6. Tự chọn chỉ thay đổi tín chỉ, không gỡ được chuỗi này.

4. **Bài 4:** Kết luận mẫu: “Chưa có suất X-05 nên chưa xác nhận được nhánh P5 đang xét. Z-05 không thay trực tiếp vì trùng I-05; cần kiểm tra các nhánh còn lại trước khi kết luận toàn lộ trình vô nghiệm. Danh sách chờ không bảo đảm hoàn thành đúng hạn.” Khi gọi nhận suất phải kiểm tra ít nhất: điều kiện học vụ còn hiệu lực, lịch học/thi và tải sau các đăng ký mới, thứ tự phân bổ/quyền nhận và hạn chấp nhận theo chính sách. Chỉ cập nhật có suất sau khi xác nhận thành công vì trạng thái chờ chưa chiếm chỗ được bảo đảm.

5. **Bài 5:** Hiện tại chưa được dùng C như đã đạt; cần xác định mốc dùng kết quả có hiệu lực, cơ chế đăng ký có điều kiện/bổ sung nếu có, hạn xử lý, thẩm quyền, thời điểm lớp bắt đầu và số chỗ. Không được suy từ ngày dự kiến phúc khảo ra quyền vào E/F.

   | Nhánh chính sách | Cách xử lý | Sự kiện đánh giá lại |
   |---|---|---|
   | Chưa có thông tin chính sách | Ghi chưa đủ dữ liệu về xử lý muộn; không xác nhận E/F trên cơ sở kết quả dự kiến | Có văn bản chính sách đúng phiên bản hoặc quyết định có thẩm quyền |
   | Có cơ chế bổ sung hợp lệ áp dụng cho người học | Chỉ xem xét E/F khi kết quả điều chỉnh đã có hiệu lực, còn trong cửa sổ được phép và thỏa lịch, tải, suất cùng các điều kiện khác | Kết quả phúc khảo được chốt hoặc cửa sổ/chỗ học thay đổi |
   | Không có cơ chế cho phép dùng kết quả sau mốc đã qua | Không tự cho vào E/F ở P3; tính lại từ kết quả có hiệu lực và lịch mở còn lại | Có quyết định ngoại lệ hợp lệ hoặc dữ liệu kết quả thay đổi |

   Nếu phúc khảo không làm C đạt, tiếp tục xét học lại theo dữ liệu thực tế, không giữ nhánh thuận lợi như kết quả đã chắc chắn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần đăng ký có hai lần thi không đồng nghĩa với hai lần tích lũy tín chỉ học phần?
2. Một chương trình khả thi về cấu trúc có thể chưa khả thi về tổ chức đào tạo vì những loại dữ liệu nào?
3. Tại sao nhìn thấy một chu trình trên sơ đồ quan hệ chưa đủ để bác bỏ toàn bộ chương trình?
4. Vì sao độ dài chuỗi tiên quyết chỉ là cận dưới số kỳ, không phải một lộ trình hoàn chỉnh?
5. Tổng số chỗ bằng tổng nhu cầu của khóa đã đủ để khẳng định mọi sinh viên có lịch học hợp lệ chưa?
6. Khi kiểm tra chỉ mô hình hóa học phần, có được kết luận sinh viên chắc chắn đủ điều kiện nhận quyết định tốt nghiệp không?
7. Vì sao báo cáo đã kiểm tra theo dữ liệu xác nhận vẫn phải ghi thời điểm chụp và sự kiện làm mất hiệu lực?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Lần thi là lần đánh giá thuộc lần đăng ký theo quy tắc cơ sở, không tạo thêm học phần đã hoàn thành. Chọn kết quả có hiệu lực theo mục đích; tín chỉ phân bổ vào cùng yêu cầu chỉ được tính một lần trong tình huống này.
2. **Câu 2:** Có thể thiếu lớp thực tế, lịch học/thi không ghép được, thiếu chỗ, nơi thực tập hoặc người hướng dẫn. Cấu trúc chỉ chứng minh các yêu cầu logic có thể cùng thỏa, chưa chứng minh cơ sở cung ứng được.
3. **Câu 3:** Cần phân biệt tiên quyết nghiêm ngặt với song hành, nhánh OR và tương đương đã được công nhận. Chỉ vòng tiên quyết bắt buộc không có đường thỏa hợp lệ mới tạo bế tắc tương ứng; sơ đồ chưa thể hiện đủ logic không phải bằng chứng đầy đủ.
4. **Câu 4:** Chuỗi chưa xét kỳ mở thưa, tải học, ngưỡng tích lũy, lựa chọn nhóm và lịch lớp. Các ràng buộc đó có thể kéo dài hoặc chặn lộ trình dù số kỳ theo chuỗi có vẻ đủ.
5. **Câu 5:** Chưa. Chỗ có thể thuộc lớp trùng lịch, dành cho đối tượng khác hoặc phân bổ không ghép được với lớp bắt buộc; phải kiểm tra tổ hợp và phân bổ chung, không hứa cùng một chỗ cho nhiều người.
6. **Câu 6:** Không. Chỉ kết luận hoàn thành phần yêu cầu học phần trong phạm vi kiểm tra; chuẩn đầu ra, hồ sơ, tài chính và điều kiện khác phải được đối chiếu nếu quy định của cơ sở yêu cầu.
7. **Câu 7:** Kết quả, quyết định công nhận, lịch, sức chứa hoặc chính sách có thể thay đổi. Ảnh chụp giúp truy vết kết luận đúng tại dữ liệu nào và nhận biết lúc cần tính lại, thay vì dùng báo cáo cũ như cam kết lâu dài.

</details>

## Checklist nghiệm thu báo cáo lộ trình

- [ ] Đúng cơ sở đào tạo, khóa và chương trình áp dụng.
- [ ] Các chính sách và quyết định ngoại lệ có phiên bản, hiệu lực và phạm vi rõ ràng.
- [ ] Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Tín chỉ được tính đúng nhóm, không cộng trùng do học lại hoặc tương đương.
- [ ] Tiên quyết, song hành và ngưỡng tích lũy được kiểm tra ở đúng mốc.
- [ ] Kỳ mở, tải học, lịch học, lịch thi và suất học đều được xét hoặc ghi rõ còn thiếu.
- [ ] Có ít nhất một bảng phương án làm bằng chứng cho kết luận khả thi.
- [ ] Nếu kết luận không khả thi, có ràng buộc chứng minh hoặc phạm vi tìm kiếm đủ rõ.
- [ ] Đã phân biệt danh nghĩa, có điều kiện và dữ liệu đã xác nhận.
- [ ] Đã thử biến cố phù hợp như học lại, phúc khảo chậm, hết suất hoặc thay đổi công nhận.
- [ ] Với cả khóa, đã xét phân bổ cung ứng chung, không chỉ kiểm tra từng người riêng lẻ.
- [ ] Nêu đúng phạm vi: hoàn thành học phần hay đủ mọi điều kiện tốt nghiệp.

## Tổng kết

Một kiểm tra hữu ích phải cho cơ sở đào tạo biết **ai có thể hoàn thành, theo phiên bản quy tắc nào, bằng những kỳ và lớp nào, trước hạn nào, và đang phụ thuộc vào quyết định gì**. Đó là cơ sở để điều chỉnh cung ứng và tư vấn học tập trước khi nút thắt trở thành chậm tiến độ thực tế.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khung và cách mô tả chương trình; không phải nguồn của các ngưỡng 36/24/6 tín chỉ hay lịch P1–P6 do bài tập giả định. Khi triển khai, phải xác minh văn bản còn áp dụng, quy chế của cơ sở và quyết định áp dụng cho từng khóa; không thay hồ sơ chính sách đó bằng một nguồn tham khảo chung.

1. **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cứu yêu cầu cấu trúc, nội dung và quy trình xây dựng/thẩm định chương trình để xác định yêu cầu cần kiểm chứng. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/), tra theo số văn bản.
2. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu khung về kế hoạch giảng dạy, đăng ký học tập, đánh giá/công nhận kết quả và điều kiện tốt nghiệp; sau đó đối chiếu quy định cụ thể, phiên bản và phạm vi áp dụng của cơ sở. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/), tra theo số văn bản.
3. **European Commission — ECTS Users’ Guide (2015).** Tra cứu cách mô tả chương trình bằng kết quả học tập, khối lượng học tập, tích lũy và công nhận tín chỉ để kiểm tra tính nhất quán giữa yêu cầu và đường hoàn thành; không chuyển đổi máy móc ECTS sang tín chỉ của Minh An. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/), tra theo tên tài liệu.
