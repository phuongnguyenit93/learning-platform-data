# Phân bổ một khoản nộp cho nhiều nghĩa vụ

> **Trọng tâm bài học:** Biến một khoản tiền đã xác nhận thành các dòng thanh toán giải thích được cho từng nghĩa vụ đào tạo, kể cả khi trả thiếu hoặc điều chỉnh về sau. **Nguyên tắc cốt lõi:** Lọc đúng phạm vi sử dụng trước khi xét ưu tiên, không dùng cùng tiền hai lần và luôn giữ được dấu vết cơ sở cùng phiên bản chính sách đã quyết định.

## Mục tiêu học tập

- Tách việc xác nhận khoản nộp khỏi việc phân bổ và khỏi việc xét điều kiện học vụ.
- Xác định đúng phạm vi tiền được sử dụng trước khi áp dụng thứ tự ưu tiên.
- Lập và giải thích một phương án phân bổ bằng số tiền, nghĩa vụ đích, cơ sở và phiên bản chính sách.
- Xử lý trả thiếu, nộp dư, đổi nghĩa vụ và điều chỉnh phân bổ mà không làm mất lịch sử.
- Đối chiếu tiền gốc, tiền đã phân bổ, tiền hoàn, tiền giữ và tiền còn có thể sử dụng.

## 1. Bài toán trong quản lý đào tạo

Một sinh viên có thể chuyển một lần 6.000.000 đồng trong khi tài khoản học tập còn nhiều nghĩa vụ: học phí kỳ trước, học phí của hai lần đăng ký học phần kỳ này và lệ phí của một lần thi lại. Nhận đúng tiền chưa đủ để biết khoản nào đã được thanh toán, khoản nào còn thiếu và điều kiện tài chính nào đã được đáp ứng.

**Phân bổ khoản nộp** là ghi nhận một phần tiền từ một nguồn đã được xác nhận vào một nghĩa vụ cụ thể. Một khoản nộp có nhiều dòng phân bổ; một nghĩa vụ cũng có thể được thanh toán bởi nhiều khoản nộp khác nhau.

Bài học thuộc miền BUSINESS_DOMAIN_EDUCATION, trong mạch phân tích quản lý đào tạo từ tuyển sinh đến tốt nghiệp. Trọng tâm là cách cơ sở đào tạo quyết định một khoản tiền được trả cho những nghĩa vụ nào và duy trì kết quả đó khi đăng ký, học phí hoặc lần thi thay đổi. Bài không đi lại quy trình phân tích nghiệp vụ cơ bản, không hướng dẫn hạch toán thuế hay thay thế quy định tài chính của cơ sở.

**Toàn bộ mã, số tiền và quy định dưới đây là dữ liệu giả định phục vụ học tập.** Chính sách thực tế phải được xác nhận theo cơ sở, đơn vị quản lý khoản phải thu và phiên bản có hiệu lực.

## 2. Các đối tượng cần phân biệt

| Đối tượng | Ý nghĩa đối với phân bổ |
| --- | --- |
| Khoản nộp | Nguồn tiền đã được xác nhận: số tiền, loại tiền, người nộp, tài khoản sinh viên hưởng, mã giao dịch và phạm vi được sử dụng |
| Nghĩa vụ phải thu | Khoản cụ thể sinh viên phải thanh toán, có căn cứ phát sinh, số tiền sau điều chỉnh, thời hạn và đơn vị quản lý |
| Dòng phân bổ | Quan hệ giữa đúng một khoản nộp và đúng một nghĩa vụ, kèm số tiền, trạng thái và căn cứ quyết định |
| Phương án phân bổ | Tập dòng dự kiến được tính hoặc được chọn để người có quyền kiểm tra trước khi ghi nhận |
| Tiền chưa phân bổ | Phần nguồn tiền còn lại chưa dùng cho nghĩa vụ nào; có thể tiếp tục bị giới hạn mục đích sử dụng |
| Điều chỉnh nghĩa vụ | Thay đổi số phải thu do hủy đăng ký, miễn giảm hoặc quyết định khác; không phải một khoản tiền mới |
| Đảo phân bổ | Bút ghi đối ứng để thu hồi toàn bộ hoặc một phần một dòng phân bổ đã ghi nhận; phải chỉ ra dòng gốc |
| Hoàn tiền | Tiền thực trả ra khỏi nguồn khoản nộp; khác với việc chỉ giải phóng một phân bổ về số dư chưa phân bổ |

Một số cơ sở gọi chung các khoản phải thu là “công nợ”. Trong bài, **nghĩa vụ** là từng khoản phải thu có thể nhận phân bổ, còn **số dư công nợ** là kết quả tổng hợp. Không dùng tổng số dư để thay thế các dòng nghĩa vụ, vì tổng hợp có thể che khuất hạn nộp, nguồn gốc và điều kiện sử dụng tiền.

### 2.1. Đích phân bổ phải giữ đúng ngữ cảnh đào tạo

- **Học phần** là đơn vị học thuật, chẳng hạn Cơ sở dữ liệu. Nó không xác định duy nhất một khoản học phí của một sinh viên.
- **Lớp học phần** là một lần tổ chức giảng dạy của học phần, thuộc một kỳ và có lịch học, giảng viên, nhóm người học.
- **Kỳ** là khoảng tổ chức đào tạo, không phải lần đăng ký.
- **Lần đăng ký** ghi nhận việc một sinh viên đăng ký một lớp học phần ở một thời điểm. Hủy rồi đăng ký lại có thể tạo lần đăng ký mới theo mô hình của cơ sở.
- **Lần thi** là một lần tham dự hoặc được bố trí đánh giá. Thi lại có thể phát sinh nghĩa vụ riêng, không đồng nghĩa với đăng ký học lại học phần.

Vì vậy, dòng học phí cần liên kết nghĩa vụ của lần đăng ký phù hợp; dòng lệ phí thi cần liên kết nghĩa vụ của đúng lần thi. Chỉ ghi “đã trả học phí môn Cơ sở dữ liệu” không đủ để phân biệt lần học trước, lần học lại hoặc lần thi lại.

Không bắt buộc mọi cơ sở đều thu theo từng học phần. Cơ sở có thể thu theo kỳ, đợt nhập học hoặc gói chương trình. Khi đó đích phân bổ phải là nghĩa vụ đúng theo cách thu đã được phê duyệt; không tự chia thành nhiều nghĩa vụ học phần chỉ để khớp cấu trúc dữ liệu.

Khi truy về căn cứ học vụ, phải giữ cả **khóa tuyển sinh và chương trình áp dụng cho khóa**. Ví dụ cùng học phần CSDL, sinh viên khóa K2026 theo CT-CNTT-K2026-v1 có thể có điều kiện khác khóa K2025 theo CT-CNTT-K2025-v2. Việc đạt tiên quyết, không trùng lịch, giành suất cuối hay ra khỏi danh sách chờ phải được kiểm chứng ở lần đăng ký theo chương trình và quy định cơ sở tương ứng; phân bổ học phí không thay thế các kiểm tra đó. Học lại tạo lần đăng ký riêng; phúc khảo gắn đúng lần thi; công nhận tín chỉ cần quyết định học thuật riêng, không suy ra từ việc đã trả phí.

### 2.2. Nhận tiền không đồng nghĩa với hoàn tất mọi nghĩa vụ

Ba kết quả có thể khác nhau:

1. Ngân hàng xác nhận đã nhận 6.000.000 đồng.
2. Hệ thống mới phân bổ 4.000.000 đồng vì phần còn lại chưa rõ mục đích.
3. Một điều kiện học vụ vẫn chưa đạt vì nghĩa vụ được quy định là bắt buộc còn thiếu.

Biên nhận tiền chứng minh việc tiếp nhận nguồn tiền. Chi tiết phân bổ giải thích tiền đã được dùng vào đâu. Kết luận “đủ điều kiện đăng ký”, “được dự thi” hoặc “được xét tốt nghiệp” phải dựa trên chính sách học vụ và các nghĩa vụ liên quan, không chỉ dựa vào tổng tiền sinh viên từng nộp.

## 3. Điều kiện được phân bổ luôn đi trước thứ tự ưu tiên

Một lỗi phổ biến là lấy toàn bộ công nợ rồi trả lần lượt khoản cũ nhất. Cách đó có thể dùng tiền sai mục đích hoặc sai đơn vị quản lý.

Cần trả lời hai câu hỏi theo thứ tự:

1. **Nguồn tiền này được phép trả những nghĩa vụ nào?**
2. **Trong các nghĩa vụ được phép, tiền được chia theo thứ tự nào?**

### 3.1. Bộ lọc đủ điều kiện

| Chiều kiểm tra | Câu hỏi nghiệp vụ cần có đáp án |
| --- | --- |
| Tài khoản hưởng | Khoản nộp đã gắn đúng sinh viên hoặc đúng tài khoản được phép sử dụng tiền chưa? |
| Trạng thái nguồn | Tiền đã được xác nhận và được phép sử dụng, hay còn chờ đối soát, bị phong tỏa hoặc đang tra soát? |
| Đơn vị quản lý | Nguồn tiền và nghĩa vụ có thuộc cùng đơn vị quản lý phải thu hoặc phạm vi chuyển dùng đã được cho phép không? |
| Cơ sở | Cơ sở thu tiền có được phân bổ cho nghĩa vụ của cơ sở khác không? Căn cứ chuyển dùng là gì? |
| Loại tiền | Có cùng loại tiền không? Nếu khác, đã có nghiệp vụ đổi tiền được phê duyệt riêng chưa? |
| Mục đích | Tiền tự do sử dụng, tiền chỉ định học phí, tiền ký quỹ hay tiền của bên tài trợ có điều kiện? |
| Phạm vi đào tạo | Có bị giới hạn chương trình, kỳ, đợt tuyển sinh, lần đăng ký hoặc lần thi không? |
| Trạng thái nghĩa vụ | Nghĩa vụ đã được xác lập và còn phải thu, hay mới dự kiến, đã hủy hoặc đang tranh chấp? |
| Số dư khả dụng | Sau các phân bổ và khoản giữ chỗ khác, nguồn tiền còn bao nhiêu và nghĩa vụ còn nhận được bao nhiêu? |

Tiền chưa xác định được sinh viên hưởng phải đi vào quy trình nhận diện nguồn tiền, không được tự chia cho người trùng tên. Tương tự, tiền của phụ huynh hoặc doanh nghiệp nộp cho một sinh viên không tự tạo quyền sử dụng cho sinh viên khác.

**Giới hạn mục đích được giữ cùng nguồn tiền.** Một khoản dư 900.000 đồng “chỉ dùng cho học phí” không trở thành tiền tự do sau khi phân bổ hết học phí kỳ hiện tại.

Các cơ sở có thể cho phép chuyển dùng giữa cơ sở hoặc giữa tài khoản theo thủ tục riêng. Bài học không giả định việc đó luôn bị cấm, cũng không coi cùng một tên trường là đủ căn cứ tự chuyển.

### 3.2. Khi chỉ dẫn của người nộp không phù hợp chính sách

Ví dụ người nộp ghi “học phí kỳ này”, nhưng chính sách của cơ sở yêu cầu xử lý học phí quá hạn trước khi chấp nhận phân bổ kỳ mới.

Không âm thầm bỏ qua một trong hai điều kiện. Chính sách phải quy định rõ có chấp nhận khoản nộp chỉ định đó không, có cần người nộp xác nhận lại không và ai được giải quyết ngoại lệ. Trong lúc chưa giải quyết, có thể giữ tiền ở trạng thái chưa phân bổ hoặc bị giữ theo quy trình, nhưng không được trình bày như nghĩa vụ đã thanh toán.

Thông tin chuyển khoản là dữ kiện về ý định, không mặc nhiên là một quyết định hợp lệ để vượt qua giới hạn sử dụng tiền.

## 4. Gắn quyết định với cơ sở và phiên bản chính sách

Một quyết định phân bổ cần truy lại được ít nhất ba lớp căn cứ:

| Lớp căn cứ | Nội dung cần giữ |
| --- | --- |
| Căn cứ phát sinh nghĩa vụ | Chính sách xác định học phí hoặc lệ phí, cơ sở áp dụng, đối tượng đào tạo và phiên bản đã dùng khi tính khoản phải thu |
| Căn cứ phân bổ | Chính sách chọn nguồn, lọc đích, thứ tự trả, cho phép trả một phần và xử lý phần dư |
| Căn cứ điều chỉnh về sau | Chính sách hủy đăng ký, miễn giảm, hoàn tiền hoặc chuyển dùng được áp dụng cho quyết định điều chỉnh |

Không thay cả ba bằng một trường “chính sách hiện tại”. Một nghĩa vụ phát sinh theo biểu phí cũ có thể được thanh toán bằng quyết định phân bổ áp dụng ở thời điểm sau; hai phiên bản có thể khác nhau nhưng phải giải thích được.

Mỗi phiên bản chính sách cần có mã, cơ sở hoặc phạm vi tổ chức, khoảng hiệu lực, nhóm người học áp dụng và căn cứ phê duyệt. Cần xác định rõ **mốc chọn phiên bản**: ngày nhận tiền, ngày tiền được xác nhận hay thời điểm ghi nhận phân bổ. Không có một mốc mặc định đúng cho mọi cơ sở.

Trong ví dụ chính của bài:

- Cơ sở: CS-HN; đơn vị quản lý phải thu: TC-HN; loại tiền: VND.
- Chính sách phân bổ: PB-CSHN-v3, có hiệu lực từ 01/08/2026.
- Mốc chọn phiên bản: thời điểm ghi nhận phân bổ.
- Khoản nộp được xác nhận và phân bổ ngày 05/09/2026.
- Không có chỉ định mục đích riêng; nguồn tiền được phép trả học phí và lệ phí thi của chính tài khoản này trong phạm vi TC-HN.
- Thứ tự: học phí quá hạn trước, học phí kỳ hiện tại sau, lệ phí thi sau cùng.
- Trong cùng nhóm: hạn nộp sớm hơn trước; nếu bằng nhau thì theo thứ tự nghĩa vụ đã được cơ sở quy định ổn định.
- Được trả một phần; tiền không có đích hợp lệ được giữ chưa phân bổ.
- Thay đổi phương án đã ghi nhận phải có căn cứ và lưu lịch sử; không tự chạy lại theo chính sách mới.

Đây là chính sách giả định, không phải thứ tự bắt buộc trong giáo dục. Một cơ sở khác có thể ưu tiên tiền nhập học, phân bổ theo lựa chọn của sinh viên hoặc không chấp nhận trả thiếu một số loại nghĩa vụ.

## 5. Từ nguồn tiền đến một phương án giải thích được

Quy trình nghiệp vụ có thể tổ chức thành sáu bước:

1. **Xác nhận nguồn tiền:** đúng khoản nộp, sinh viên hưởng, loại tiền, số đã xác nhận và giới hạn sử dụng.
2. **Chụp trạng thái tính toán:** số tiền còn dùng được, danh sách nghĩa vụ còn thiếu, các quyết định đang giữ chỗ và phiên bản chính sách.
3. **Lọc đích hợp lệ:** tách rõ nghĩa vụ được chọn và nghĩa vụ bị loại, kèm lý do.
4. **Tính phương án:** áp dụng ưu tiên và giới hạn từng nghĩa vụ; xác định phần chưa phân bổ.
5. **Ghi nhận:** kiểm tra lại trạng thái, thẩm quyền và ghi tập dòng phân bổ như một quyết định nhất quán.
6. **Công bố kết quả:** hiển thị từng khoản đã trả, còn thiếu, tiền còn lại và điều kiện học vụ nào cần được đánh giá lại.

Một phương án phải cho người kiểm tra thấy được **kết quả nếu chấp nhận**, thay vì chỉ hiện nút “thanh toán công nợ”.

```mermaid
flowchart TD
    A["Khoản nộp đã xác nhận"] --> B["Chọn chính sách của cơ sở và phiên bản"]
    B --> C["Chụp số dư nguồn, nghĩa vụ và tiền giữ"]
    C --> D["Lọc đích theo sinh viên, mục đích và phạm vi"]
    D --> E["Sắp ưu tiên và tính phương án"]
    E --> F{"Dữ kiện còn hợp lệ khi ghi nhận?"}
    F -->|Không| C
    F -->|Có| G["Ghi một quyết định và các dòng phân bổ"]
    G --> H["Đối chiếu P, F, A, R, U"]
    H --> I["Thông báo nghĩa vụ đã trả và còn thiếu"]
    G --> J["Điều chỉnh nghĩa vụ được duyệt về sau"]
    J --> K["Đảo có liên kết, rồi xét phân bổ lại hoặc hoàn"]
    K --> C
```

Nhánh quay lại C không được tự ghi lại quyết định đã thành công: trước tiên phải nhận diện yêu cầu gửi lại và trả kết quả cũ. Nhánh điều chỉnh là quyết định mới có căn cứ, không phải sửa số tiền trong lịch sử.

### 5.1. Phân bổ tuần tự

Nếu chính sách cho phép trả một phần và ưu tiên tuần tự:

- Lấy số tiền còn được phép dùng cho quyết định này.
- Với từng nghĩa vụ theo thứ tự đã xác định, lấy số nhỏ hơn giữa tiền còn lại và số dư nghĩa vụ còn có thể nhận.
- Ghi dòng dự kiến nếu số phân bổ lớn hơn 0.
- Giảm tiền còn lại rồi xét nghĩa vụ kế tiếp.
- Dừng khi tiền hết hoặc không còn đích hợp lệ.

Viết gọn cho từng nghĩa vụ i:

**Số phân bổ i = min(tiền còn lại trước i, số dư đủ điều kiện của nghĩa vụ i).**

Công thức này chỉ đúng trong chính sách cho phép trả một phần. Nếu có khoản bắt buộc thanh toán trọn, chính sách phải nói rõ khi thiếu tiền thì dừng, giữ lại hay chuyển xét khoản khác; không tự dùng công thức để tạo kết quả trái quy định.

### 5.2. Các cách chia khác cần được nói rõ

- **Theo chỉ định:** người có quyền chọn chính xác nghĩa vụ và số tiền; vẫn không được vượt bộ lọc đủ điều kiện.
- **Theo tỷ lệ:** chia theo một cơ sở tỷ lệ được quy định, chẳng hạn số dư của các nghĩa vụ trong cùng nhóm.
- **Theo gói bắt buộc:** chỉ ghi nhận khi một nhóm nghĩa vụ đáp ứng điều kiện chung, ví dụ gói phí xác nhận nhập học.

Không trộn các cách này trong một quyết định mà thiếu thứ tự áp dụng. Với phân bổ tỷ lệ, phải quy định đơn vị làm tròn và cách xử lý phần chênh. Ví dụ chia 100.000 đồng cho ba nghĩa vụ theo tỷ lệ bằng nhau có thể là 33.334, 33.333 và 33.333 đồng theo quy tắc nhận phần dư đã xác định; không làm mất 1 đồng hoặc phân bổ vượt tổng.

## Sản phẩm mẫu: một khoản nộp trả bốn nghĩa vụ

Sinh viên SV-260184 có khoản nộp P-0905 là **6.000.000 đồng**, đã xác nhận ngày 05/09/2026. Trước quyết định này, khoản nộp chưa được phân bổ, chưa hoàn và không có khoản giữ chỗ.

Các nghĩa vụ đều đã xác lập, thuộc tài khoản SV-260184, CS-HN, TC-HN và VND. Số dư trong bảng đã tính mọi điều chỉnh và thanh toán trước đó; không cộng lại số tiền gốc lần nữa.

| Mã nghĩa vụ | Căn cứ đào tạo | Số còn phải thu trước phân bổ | Nhóm ưu tiên |
| --- | --- | ---: | --- |
| NV-01 | Học phí kỳ HK2-2025 đã quá hạn | 1.500.000 | 1 |
| NV-02 | Học phí lần đăng ký DK-081, lớp học phần LHP-CSDL-01, kỳ HK1-2026 | 3.200.000 | 2 |
| NV-03 | Học phí lần đăng ký DK-082, lớp học phần LHP-MMT-02, kỳ HK1-2026 | 1.600.000 | 2 |
| NV-04 | Lệ phí lần thi THI-02 thuộc lần đăng ký DK-070 của kỳ trước | 400.000 | 3 |
| **Tổng** | | **6.700.000** | |

Trong nhóm 2, NV-02 có hạn nộp sớm hơn NV-03. NV-04 là nghĩa vụ của một lần thi, không phải học phí lần đăng ký mới và không được nhập vào NV-02 chỉ vì cùng sinh viên.

### 6.1. Kết quả theo PB-CSHN-v3

| Thứ tự | Đích nhận | Tiền trước khi xét | Phân bổ từ P-0905 | Nghĩa vụ còn thiếu |
| --- | --- | ---: | ---: | ---: |
| 1 | NV-01 | 6.000.000 | 1.500.000 | 0 |
| 2 | NV-02 | 4.500.000 | 3.200.000 | 0 |
| 3 | NV-03 | 1.300.000 | 1.300.000 | 300.000 |
| 4 | NV-04 | 0 | 0 | 400.000 |
| **Tổng** | | | **6.000.000** | **700.000** |

Quyết định tạo ba dòng phân bổ có số tiền dương, không cần tạo dòng thanh toán 0 đồng cho NV-04.

Sau quyết định:

- P-0905 đã phân bổ hết, còn khả dụng 0 đồng.
- NV-01 và NV-02 hết số dư phải thu.
- NV-03 được thanh toán một phần, không được đánh dấu đã thanh toán đủ.
- NV-04 chưa nhận tiền từ khoản nộp này.
- Tài khoản còn phải thu 700.000 đồng, nhưng phải giữ được chi tiết 300.000 đồng học phí và 400.000 đồng lệ phí thi.

Nếu quy định xét dự thi chỉ kiểm tra một tập nghĩa vụ cụ thể, hệ thống phải đánh giá đúng tập đó và đúng phiên bản quy định. Không suy ra sinh viên chắc chắn được hoặc không được dự thi chỉ từ số tổng 700.000 đồng.

**Bộ tiêu chí nghiệm thu của sản phẩm mẫu:** Đây là đầu ra nghiệp vụ đi cùng bảng phân bổ, không chỉ là bảng chia tiền.

| Mã | Given — dữ kiện | When — hành vi | Then — kết quả phải quan sát được |
| --- | --- | --- | --- |
| PB-01 | P-0905 đã xác nhận, khả dụng 6.000.000; bốn nghĩa vụ và PB-CSHN-v3 như trên | Người có quyền xác nhận phương án lần đầu | Có đúng ba dòng dương 1.500.000, 3.200.000, 1.300.000; A = 6.000.000; F = R = U = 0; còn thiếu đúng NV-03 và NV-04 |
| PB-02 | Quyết định PB-01 đã ghi nhận nhưng người thao tác chưa nhận phản hồi | Gửi lại cùng mã yêu cầu | Trả kết quả quyết định cũ, không thêm dòng; NV-03 vẫn chỉ nhận 1.300.000 |
| PB-03 | Phương án còn ở dạng nháp và một nguồn khác đã trả hết NV-02 | Người thao tác xác nhận phương án cũ | Không ghi phương án cũ; yêu cầu tính lại, hiển thị phần thay đổi và xác nhận mới; không dùng ảnh chụp cũ để trả vượt NV-02 |
| PB-04 | Phân bổ ban đầu thành công; quyết định hủy DK-082 giảm NV-03 xuống 500.000 theo HUY-CSHN-v2 | Người có quyền thực hiện chuỗi điều chỉnh ở mục 8.1 | Giữ dòng gốc 1.300.000, đảo 800.000 có liên kết; phân bổ mới 400.000 vào NV-04 khi được duyệt; chỉ sau chi hoàn thành công mới có F = 400.000 |

**Ba lựa chọn thiết kế và lý do:**

1. **Đích là mã nghĩa vụ có căn cứ học vụ**, không phải tên học phần: NV-04 thuộc THI-02/DK-070 nên không bị trộn với học phí của lần học mới.
2. **Một quyết định giữ phiên bản và tập dòng**, không chỉ tổng 6.000.000: có thể giải thích vì sao trả nợ cũ trước và phân biệt đúng cùng tổng nhưng sai đích.
3. **Đảo rồi phân bổ mới**, không viết lại dòng cũ: chuỗi ở mục 8.1 chứng minh được 800.000 được giải phóng từ đâu và 400.000 thực hoàn khi nào. Trường hợp biên PB-03 buộc kiểm tra lại trước khi ghi, tránh ghi nhận từ dữ kiện đã lỗi thời.

### 6.2. Vì sao cùng số tiền có thể cho kết quả khác?

Xét **một kịch bản độc lập**, không cộng với ví dụ trên: nguồn 6.000.000 đồng chỉ được phép trả học phí HK1-2026, và cơ sở đã chấp nhận chỉ định này.

Chỉ NV-02 và NV-03 đủ điều kiện. Phân bổ lần lượt 3.200.000 và 1.600.000 đồng, còn **1.200.000 đồng chưa phân bổ**. NV-01 và NV-04 vẫn còn phải thu dù tổng số dư tiền chưa phân bổ lớn hơn số thiếu của một trong hai khoản đó.

Kết quả này không phải lỗi tính toán. Tiền có giới hạn sử dụng không được tự đem bù mọi khoản nợ. Màn hình cần giải thích rõ “1.200.000 đồng chưa phân bổ, chỉ dùng cho học phí HK1-2026”, thay vì chỉ ghi “số dư có 1.200.000 đồng” khiến sinh viên tưởng có thể rút hoặc trả bất kỳ nghĩa vụ nào.

## 7. Các số phải luôn đối chiếu được

Với một khoản nộp đã được xác nhận đầy đủ, không có sự kiện thu hồi từ ngân hàng, có thể dùng mô hình số tiền:

- **P:** tiền gốc đã xác nhận của khoản nộp.
- **F:** tiền hoàn đã thực hiện thành công từ nguồn này.
- **A:** tổng phân bổ đã ghi nhận, trừ tổng đảo phân bổ đã ghi nhận.
- **R:** tiền đang được giữ độc quyền cho một xử lý chưa hoàn tất, như phân bổ chờ phê duyệt hoặc hoàn tiền chờ chi.
- **U:** tiền tự do cho xử lý tiếp theo trong giới hạn mục đích còn áp dụng.

Bất biến đối chiếu:

**P = F + A + R + U.**

Trong mô hình này, các số phải không âm ở trạng thái hợp lệ. Một lượng tiền chỉ nằm ở một trong A, R hoặc U tại một thời điểm. Không trừ hai lần cùng một khoản hoàn: khi hoàn thành, phần tiền tương ứng chuyển từ R sang F.

Nếu hệ thống không có cơ chế giữ tiền, R bằng 0. Một phương án chỉ để xem trước không mặc nhiên tạo R; nếu có giữ tiền, phải có thời hạn và cơ chế giải phóng khi hết hạn hoặc bị từ chối.

Với từng nghĩa vụ:

**Số còn phải thu = số phải thu sau điều chỉnh − tổng thanh toán ròng hợp lệ của nghĩa vụ.**

Tổng thanh toán ròng có thể đến từ nhiều khoản nộp. Nếu có cơ chế tài trợ hoặc cấn trừ khác, phải theo dõi đúng loại nguồn và quy tắc riêng, không ghi thành tiền mặt sinh viên đã nộp.

Các ràng buộc cơ bản:

- Không phân bổ vượt U của khoản nộp; khi ghi nhận từ khoản đã giữ, phải chuyển R sang A đúng số.
- Không phân bổ vượt số dư nghĩa vụ còn có thể nhận sau khi xét các giữ chỗ liên quan.
- Không cho cùng tiền được phân bổ lần thứ hai chỉ vì khác phiên làm việc hoặc khác người thao tác.
- Không tạo số âm để biểu diễn tiền nộp dư vào một nghĩa vụ đã hết nợ.
- Không cộng các loại tiền khác nhau vào một phương trình nếu chưa có nghiệp vụ chuyển đổi và nguồn đối ứng rõ ràng.
- Khoản miễn giảm làm thay đổi số phải thu, không tự làm tăng P.
- Đảo phân bổ làm giảm A và giải phóng tiền; tự nó chưa làm tăng F.

Nếu sau điều chỉnh nghĩa vụ nhỏ hơn phần đã được thanh toán, phần thừa phải được đưa vào luồng giải quyết rõ ràng. Không âm thầm giữ “nợ âm” như một nghĩa vụ bình thường và coi sổ đã khớp.

## 8. Điều chỉnh sau khi nghĩa vụ học tập thay đổi

Đăng ký học phần, mức phí và lần thi có vòng đời riêng. Một phân bổ hợp lệ hôm qua có thể cần điều chỉnh hôm nay, nhưng không vì thế mà xóa lịch sử hôm qua.

### 8.1. Hủy lần đăng ký sau khi đã phân bổ

Tiếp tục **ví dụ P-0905 ở mục 6.1**, không áp dụng kịch bản chỉ định ở mục 6.2.

Ngày 08/09/2026, sinh viên hủy DK-082. Theo quyết định hủy được duyệt, áp dụng chính sách giả định HUY-CSHN-v2, nghĩa vụ NV-03 được giảm từ 1.600.000 xuống **500.000 đồng**. Khoản 500.000 này là số cơ sở xác định vẫn phải thu sau hủy, không phải một quy tắc chung.

NV-03 đang nhận 1.300.000 đồng. Cần xử lý phần vượt 800.000 đồng:

1. Ghi căn cứ điều chỉnh nghĩa vụ, liên kết DK-082, quyết định hủy, cơ sở và HUY-CSHN-v2.
2. Ghi đảo 800.000 đồng đối với dòng phân bổ gốc P-0905 → NV-03.
3. Sau đảo, NV-03 được thanh toán ròng 500.000 đồng và không còn phải thu; P-0905 có 800.000 đồng được giải phóng.
4. Nếu còn quyết định chuyển dùng đang chờ duyệt, giữ tiền theo quy trình; không đồng thời cho hoàn và phân bổ tiếp.
5. Khi có quyết định hợp lệ theo PB-CSHN-v3 cho phép dùng nguồn này trả NV-04, ghi một dòng phân bổ mới 400.000 đồng.
6. Còn 400.000 đồng chưa phân bổ. Nếu được phê duyệt hoàn và đã chi thành công, mới ghi nhận F tăng 400.000 đồng.

| Mốc | P | F | A | R | U |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sau phân bổ ban đầu | 6.000.000 | 0 | 6.000.000 | 0 | 0 |
| Sau đảo 800.000 khỏi NV-03 | 6.000.000 | 0 | 5.200.000 | 0 | 800.000 |
| Sau phân bổ mới 400.000 vào NV-04 | 6.000.000 | 0 | 5.600.000 | 0 | 400.000 |
| Đã duyệt và giữ tiền chờ hoàn | 6.000.000 | 0 | 5.600.000 | 400.000 | 0 |
| Sau khi hoàn thành công | 6.000.000 | 400.000 | 5.600.000 | 0 | 0 |

Ở cuối luồng, tổng nghĩa vụ sau điều chỉnh là 1.500.000 + 3.200.000 + 500.000 + 400.000 = **5.600.000 đồng**, bằng phân bổ ròng. Khoản nộp gốc vẫn là 6.000.000 đồng và có chứng từ hoàn 400.000 đồng. Không sửa khoản nộp gốc thành 5.600.000 đồng để làm số dư trông cân.

### 8.2. Đổi lớp học phần hoặc đăng ký lại

Cần xác định trước việc đổi lớp giữ nguyên hay tạo lại nghĩa vụ:

- Nếu chính sách và mô hình nghĩa vụ giữ nguyên cùng lần đăng ký, chỉ thay đổi lớp tổ chức học mà không đổi căn cứ thu, có thể không cần chuyển phân bổ.
- Nếu DK-082 đã hủy và có lần đăng ký mới DK-099, không tự đổi mã đích của dòng phân bổ cũ thành DK-099. Phải có quyết định giải phóng và phân bổ lại, hoặc nghiệp vụ chuyển dùng có lịch sử tương đương.
- Nếu học lại tạo nghĩa vụ mới, nghĩa vụ đã thanh toán của lần đăng ký trước không tự chứng minh lần học lại đã trả tiền.
- Nếu lệ phí thi gắn với THI-02, chuyển tiền sang THI-03 cần căn cứ riêng; không chỉ sửa số thứ tự lần thi trên chứng từ cũ.

Nguyên tắc là bảo toàn quan hệ giữa dòng tiền và căn cứ học vụ đã làm phát sinh nghĩa vụ tại thời điểm quyết định.

### 8.3. Thu hồi khoản thanh toán từ bên ngoài

Giao dịch bị ngân hàng thu hồi hoặc bị tra soát không được xử lý như sinh viên tự nguyện xin hoàn tiền. Nguồn đã phân bổ có thể không còn được bảo đảm.

Cần phong tỏa phần liên quan, mở sự việc đối soát và xử lý phân bổ theo quyết định được phê duyệt. Không ép U xuống âm hoặc xóa khoản nộp để che chênh lệch. Phương trình ở mục 7 giả định không có thu hồi; nếu cơ sở hỗ trợ loại biến động này thì phải bổ sung thành phần và luồng đối ứng rõ ràng trước khi tiếp tục sử dụng tiền.

## 9. Trạng thái và thẩm quyền của quyết định phân bổ

Không nên dùng một trạng thái duy nhất cho cả nguồn tiền, phương án và nghĩa vụ.

| Thành phần | Trạng thái minh họa | Ý nghĩa cần phân biệt |
| --- | --- | --- |
| Khoản nộp | Chờ xác nhận, đã xác nhận, bị giữ, đang tra soát | Xác định nguồn có được sử dụng hay không |
| Phương án | Nháp, chờ phê duyệt, hết hiệu lực, bị từ chối, đã ghi nhận | Nháp chưa trả nợ; chờ phê duyệt có giữ tiền hay không phải được định nghĩa |
| Dòng đã ghi nhận | Còn hiệu lực, bị đảo một phần, bị đảo toàn bộ | Giữ nguyên dòng gốc và số đã đảo để tính ròng |
| Nghĩa vụ | Chưa trả, trả một phần, hết phải thu, đang tranh chấp | Trạng thái tài chính được suy ra từ nghĩa vụ và các thanh toán hợp lệ |
| Yêu cầu hoàn từ nguồn | Chờ duyệt, chờ chi, thành công, thất bại | Chỉ thành công mới làm tăng tiền đã hoàn F |

Cơ sở cần phân quyền cho các hành vi khác nhau: lập phương án, duyệt ngoại lệ, ghi nhận, đảo phân bổ và phê duyệt hoàn. Người xem được tổng công nợ không mặc nhiên có quyền chuyển tiền giữa cơ sở hoặc giữa sinh viên.

Đối với ngoại lệ, cần lưu người quyết định, quyền hạn, lý do và căn cứ phê duyệt. Không dùng một nút “sửa số dư” thay cho các hành vi có ý nghĩa nghiệp vụ riêng.

## 10. Ghi nhận nhất quán khi có nhiều xử lý đồng thời

Hai nhân viên cùng mở P-0905 lúc nó còn 6.000.000 đồng có thể cùng lập hai phương án đúng trên màn hình của mình. Nếu cả hai đều ghi nhận mà không kiểm tra lại, cùng một tiền sẽ trả hai lần.

Các cam kết nghiệp vụ cần đặt ra:

1. **Kiểm tra lại tại thời điểm ghi nhận.** Đúng số dư nguồn, số dư đích, trạng thái đăng ký, phạm vi sử dụng và hiệu lực phương án.
2. **Một quyết định không thành công nửa vời ngoài chủ ý.** Trong ví dụ ba dòng, không báo “đã phân bổ 6.000.000” khi chỉ hai dòng đầu được ghi. Nếu sản phẩm cho phép kết quả một phần, phải định nghĩa nó thành các quyết định độc lập, hiển thị rõ phần thành công và phần chưa xử lý.
3. **Gửi lại cùng yêu cầu không tạo thêm phân bổ.** Khi người thao tác bấm lại hoặc kết nối bị ngắt, cần tìm lại kết quả của cùng quyết định thay vì coi là quyết định mới.
4. **Nhận lại cùng giao dịch ngân hàng không tạo thêm nguồn tiền.** Đây là kiểm soát khác với gửi lại yêu cầu phân bổ; cả hai đều cần có.
5. **Phương án cũ phải hết hiệu lực khi dữ kiện liên quan thay đổi.** Nếu nghĩa vụ đã được trả bằng một khoản khác hoặc tiền đang bị giữ để hoàn, phải tính lại và xin xác nhận theo quy trình.
6. **Giải phóng tiền giữ phải có căn cứ.** Phương án hết hạn, bị từ chối hoặc thất bại không được giữ R vô thời hạn.

Phiên bản hoặc dấu kiểm tra trạng thái của nguồn và nghĩa vụ giúp nhận ra phương án đã cũ. Đây là yêu cầu về kết quả nghiệp vụ; cách triển khai khóa hay lưu trữ không làm thay đổi cam kết không dùng tiền hai lần.

## 11. Dữ liệu và bằng chứng tối thiểu

### 11.1. Ở mức quyết định

- Mã quyết định, thời điểm lập, thời điểm ghi nhận và người hoặc quy trình thực hiện.
- Khoản nộp nguồn, sinh viên hưởng, cơ sở, đơn vị quản lý phải thu và loại tiền.
- Phiên bản chính sách phân bổ, mốc dùng để chọn phiên bản và phạm vi áp dụng.
- Giới hạn mục đích của nguồn; căn cứ chỉ định hoặc ngoại lệ nếu có.
- Số tiền khả dụng trước quyết định, tổng được phân bổ và tiền còn lại.
- Thông tin nhận diện cùng một yêu cầu để không ghi trùng khi gửi lại.
- Phiên bản trạng thái hoặc ảnh chụp dữ kiện dùng để chứng minh phương án còn hợp lệ khi ghi nhận.

### 11.2. Ở mức dòng

- Mã dòng, khoản nộp nguồn, nghĩa vụ đích và số tiền.
- Căn cứ học vụ của nghĩa vụ: kỳ, lần đăng ký, lớp học phần hoặc lần thi tùy trường hợp.
- Số dư nghĩa vụ trước và sau; lý do thứ tự ưu tiên hoặc chỉ định.
- Liên kết dòng gốc nếu là đảo phân bổ; số tiền đảo không vượt phần còn hiệu lực của dòng gốc.
- Người duyệt và lý do nếu đi theo ngoại lệ.

Cần truy ngược được từ “NV-03 đã thanh toán 500.000 đồng” về khoản nộp, dòng gốc 1.300.000 đồng và dòng đảo 800.000 đồng. Cũng cần truy xuôi được từ P-0905 tới toàn bộ đích nhận và khoản hoàn liên quan.

Một thông báo hữu ích cho sinh viên nên nêu: tiền đã nhận; những nghĩa vụ đã được trả; những nghĩa vụ còn thiếu; tiền chưa phân bổ cùng giới hạn sử dụng. Chỉ gửi “giao dịch thành công” không cho biết nghĩa vụ đào tạo đã được xử lý đến đâu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hậu quả | Cách sửa cụ thể |
| --- | --- | --- |
| Cứ nộp tiền là giảm tổng công nợ | Không biết nghĩa vụ nào đã hoàn tất; dễ xét sai điều kiện học vụ | Ghi từng đích rồi tổng hợp: P-0905 trả NV-03 1.300.000 thì NV-03 vẫn thiếu 300.000 |
| Chỉ ưu tiên khoản cũ nhất, không lọc đích | Dùng sai tiền tài trợ, tiền có chỉ định hoặc tiền khác cơ sở | Lọc phạm vi trước: nguồn chỉ cho HK1-2026 không trả NV-01 dù NV-01 quá hạn |
| Đưa tất cả tiền dư vào nghĩa vụ cuối | Tạo thanh toán vượt số phải thu | Giới hạn mỗi dòng bằng số dư đích; giữ 1.200.000 ở U trong kịch bản 6.2, không đẩy vào NV-03 |
| Lấy học phần làm khóa nghĩa vụ | Nhầm lần học, kỳ, lớp hoặc lần thi | Chọn NV-04 gắn THI-02/DK-070; không chọn một ô chung “CSDL” để ghi lệ phí |
| Áp dụng chính sách mới cho mọi dòng cũ | Kết quả lịch sử thay đổi, không giải thích được quyền lợi | Giữ PB-CSHN-v3 trên quyết định cũ; phiên bản mới chỉ dùng theo mốc hiệu lực của quyết định mới |
| Miễn giảm được ghi như tiền nộp | Phóng đại nguồn tiền, có thể tạo khoản hoàn không có thật | Giảm phải thu NV-03, đảo phần vượt 800.000; P vẫn 6.000.000, không tăng P thêm tiền miễn giảm |
| Sửa hoặc xóa dòng đã ghi nhận | Mất dấu tiền từng được dùng ở đâu | Giữ dòng 1.300.000 của NV-03 và thêm đảo 800.000 liên kết dòng gốc; sau đó mới lập dòng mới |
| Có tiền dư là tự động được hoàn | Bỏ qua mục đích nguồn và điều kiện hoàn | U = 400.000 chưa có nghĩa F = 400.000; lưu phê duyệt, giữ R khi chờ chi và chỉ tăng F khi chi thành công |
| Hết nợ một lần đăng ký là hết nợ học phần mãi mãi | Lần học lại hoặc thi lại được coi đã trả sai | Tạo nghĩa vụ cho DK-099 hoặc THI-03 khi đủ căn cứ; không dùng trạng thái đã trả của DK-082/THI-02 |
| Chỉ kiểm tra tổng bằng tiền nộp | Tổng có thể đúng nhưng trả sai sinh viên hoặc sai nghĩa vụ | Đối chiếu từng dòng với sinh viên, cơ sở, mục đích và phiên bản trước khi kiểm P = F + A + R + U |

## Bài thực hành

Các bài độc lập, không cộng nguồn hoặc kết quả của bài trước vào bài sau. Mọi chính sách và dữ liệu thực hành đều giả định, không phải quy định áp dụng cho mọi trường.

### Bài 1. Phân bổ tuần tự cơ bản

SV-A có khoản P-A 900.000 VND đã xác nhận tại CS-A/TC-A, chưa phân bổ, chưa hoàn, chưa giữ. Nguồn được dùng cho hai nghĩa vụ học phí của chính SV-A: A1 thuộc DK-A1 còn thiếu 500.000, hạn 10/09/2026; A2 thuộc DK-A2 còn thiếu 700.000, hạn 15/09/2026. Cả hai thuộc HK1-2026, CS-A/TC-A và đã xác lập. PB-CSA-v1 chọn theo thời điểm ghi nhận, đang có hiệu lực ngày 05/09/2026, cho trả một phần và ưu tiên hạn sớm; không có xử lý khác.

Yêu cầu: lập bảng dòng phân bổ, số còn thiếu từng nghĩa vụ và bộ P, F, A, R, U sau ghi nhận. Giải thích vì sao không được đánh dấu A2 đã trả đủ.

### Bài 2. Điều chỉnh một nguồn bị giới hạn mục đích

Đây là **tình huống độc lập**, không cộng số liệu với P-0905.

Sinh viên SV-B nhận khoản nộp P-B đã xác nhận **4.800.000 đồng**, chưa phân bổ, chưa hoàn và chưa bị giữ. Nguồn chỉ dùng cho học phí HK1-2026 của tài khoản SV-B tại CS-A, đơn vị TC-A. Chính sách PB-CSA-v2 chấp nhận chỉ định này, cho phép trả một phần và ưu tiên hạn nộp sớm hơn. Tất cả số tiền đều là VND.

| Nghĩa vụ | Nội dung và phạm vi | Số còn thiếu | Hạn nộp |
| --- | --- | ---: | --- |
| B1 | Học phí HK1-2026, lần đăng ký DK-B1, CS-A, TC-A | 1.200.000 | 10/09/2026 |
| B2 | Học phí HK1-2026, lần đăng ký DK-B2, CS-A, TC-A | 2.000.000 | 15/09/2026 |
| B3 | Học phí HK1-2026, lần đăng ký DK-B3, CS-A, TC-A | 1.700.000 | 20/09/2026 |
| B4 | Lệ phí lần thi THI-B2, CS-A, TC-A | 300.000 | 08/09/2026 |
| B5 | Học phí HK1-2026, lần đăng ký DK-B5, CS-B, TC-B | 500.000 | 05/09/2026 |

Không có cơ chế chuyển dùng từ CS-A/TC-A sang CS-B/TC-B cho nguồn này. Không có nguồn thanh toán khác và không có xử lý đồng thời.

Yêu cầu:

1. Chọn nghĩa vụ đủ điều kiện, giải thích vì sao khoản đến hạn sớm nhất chưa chắc được nhận tiền.
2. Lập các dòng phân bổ; tính số còn thiếu của từng nghĩa vụ và U của P-B.
3. Sau khi đã ghi nhận, có quyết định hợp lệ giảm nghĩa vụ B2 từ 2.000.000 xuống 1.500.000 đồng. Xác định số phải đảo và số tiền được giải phóng.
4. Sau đảo, cơ sở phê duyệt phân bổ tiếp phần cần thiết để trả hết B3 theo PB-CSA-v2. Có được dùng phần còn lại trả B4 hoặc B5 không?
5. Giả định phần còn lại được phê duyệt hoàn và đã chi thành công. Đối chiếu P, F, A, R, U ở trạng thái cuối.

Không giả định việc giảm nghĩa vụ tự động tạo quyền hoàn. Quyết định cho phép hoàn ở yêu cầu 5 là dữ kiện được bổ sung riêng.

### Bài 3. Học lại và phúc khảo không dùng chung đích cũ

SV-C khóa K2025 theo CT-CNTT-K2025-v2 tại CS-C/TC-C có P-C 700.000 VND đã xác nhận, toàn bộ đang phân bổ cho NV-C1 của DK-C1. Theo quyết định điều chỉnh hợp lệ, NV-C1 giảm từ 700.000 còn 200.000. PB-CSC-v1 có hiệu lực tại thời điểm xử lý, chỉ cho nguồn P-C dùng trả học phí của chính SV-C tại CS-C/TC-C, cho trả một phần và yêu cầu duyệt phân bổ lại. Không có tiền hoàn, tiền giữ hoặc nguồn khác.

Lần học lại DK-C2 của cùng học phần đã được xác nhận hợp lệ theo chương trình và quy định học vụ của CS-C, có nghĩa vụ mới NV-C2 900.000. Đồng thời, một yêu cầu phúc khảo của lần thi THI-C1 phát sinh NV-C3 50.000 lệ phí, không phải học phí. Cơ sở đã duyệt dùng toàn bộ tiền giải phóng từ NV-C1 cho NV-C2.

Yêu cầu: ghi chuỗi điều chỉnh và các số dư; xác định NV-C2, NV-C3 còn thiếu; chỉ ra vì sao không được đổi mã DK-C1 thành DK-C2 trên dòng cũ, hoặc dùng P-C trả NV-C3. Nêu căn cứ học thuật còn phải kiểm chứng nếu sau này sinh viên xin công nhận tín chỉ.

### Bài 4. Hai phương án cùng dùng một số dư

P-D của SV-D tại CS-D/TC-D là 1.000.000 VND đã xác nhận, A = F = 0, R = 300.000 đang giữ độc quyền chờ hoàn, U = 700.000. D1 của DK-D1 còn thiếu 600.000, D2 của DK-D2 còn thiếu 100.000, D3 của DK-D3 còn thiếu 700.000; đều là học phí HK1-2026 của chính SV-D tại CS-D/TC-D. PB-CSD-v1 đang có hiệu lực cho phép phân bổ một phần theo chỉ định được duyệt. Không có nguồn hay biến động khác.

Hai nhân viên cùng chụp trạng thái trên: phương án X trả D1 600.000 và D2 100.000; phương án Y trả D3 700.000. X được ghi nhận trước, sau đó Y được gửi đến. Người lập X cũng gửi lại đúng mã yêu cầu X. Cuối cùng, yêu cầu hoàn thất bại, cơ sở ra quyết định giải phóng toàn bộ R và duyệt phương án mới trả D3 tối đa số tiền vừa giải phóng.

Yêu cầu: nêu kết quả xử lý Y và yêu cầu X gửi lại; lập bảng P, F, A, R, U sau X, sau giải phóng và sau phân bổ mới. Tính số còn thiếu của D3 và giải thích tại sao hoàn thất bại không làm tăng F.

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

**Bài 1:** A1 nhận 500.000 và hết nợ; A2 nhận 400.000, còn thiếu 300.000. P = 900.000; F = R = U = 0; A = 900.000. Tổng phân bổ bằng tiền nguồn, nhưng A2 chưa nhận đủ 700.000 nên chỉ được ghi trạng thái trả một phần.

**Bài 2 — Yêu cầu 1:** B1, B2, B3 đủ điều kiện. B4 bị loại vì là lệ phí thi, không đúng mục đích học phí. B5 bị loại vì khác phạm vi cơ sở và đơn vị quản lý nguồn. Hạn nộp sớm không vượt được điều kiện sử dụng tiền.

**Bài 2 — Yêu cầu 2:** Phân bổ B1: 1.200.000; B2: 2.000.000; B3: 1.600.000 đồng. Tổng A = 4.800.000 và U = 0. B1, B2 hết nợ; B3 còn 100.000; B4 còn 300.000; B5 còn 500.000 đồng. Tổng còn phải thu là 900.000 đồng, gồm cả các khoản không đủ điều kiện nhận nguồn P-B.

**Bài 2 — Yêu cầu 3:** B2 đang được thanh toán 2.000.000 nhưng chỉ còn phải thu 1.500.000 đồng. Đảo 500.000 đồng khỏi dòng P-B → B2. Khi đó A = 4.300.000; U = 500.000; F = R = 0.

**Bài 2 — Yêu cầu 4:** Ghi phân bổ mới 100.000 đồng vào B3. A tăng lên 4.400.000 và U còn 400.000 đồng. B4 và B5 vẫn không đủ điều kiện, dù có tiền chưa phân bổ.

**Bài 2 — Yêu cầu 5:** Khi hoàn thành công 400.000 đồng: P = 4.800.000; F = 400.000; A = 4.400.000; R = 0; U = 0. Kiểm tra 4.800.000 = 400.000 + 4.400.000. Ba nghĩa vụ B1, B2, B3 sau điều chỉnh có tổng 4.400.000 đồng và đều được thanh toán đủ. B4 và B5 vẫn còn tổng 800.000 đồng phải thu.

Lưu ý tổng nghĩa vụ giảm 500.000 đồng, từ 5.700.000 xuống 5.200.000 đồng. Phân bổ ròng 4.400.000 cộng công nợ còn lại 800.000 đồng bằng 5.200.000 đồng. Phần hoàn 400.000 đồng được đối chiếu với nguồn tiền, không cộng thêm vào công nợ.

**Bài 3:** Giữ dòng gốc NV-C1 700.000, ghi đảo 500.000 có liên kết và căn cứ giảm nghĩa vụ; A còn 200.000, U = 500.000. Sau quyết định phân bổ mới 500.000 cho NV-C2, P = A = 700.000; F = R = U = 0. NV-C1 hết nợ; NV-C2 còn 400.000; NV-C3 còn 50.000. Đổi mã đích trên dòng cũ làm mất lịch sử lần học trước; trả NV-C3 vi phạm mục đích học phí. Xin công nhận tín chỉ phải đối chiếu CT-CNTT-K2025-v2, kết quả học tập và quyết định công nhận theo phiên bản quy định CS-C có hiệu lực; trạng thái trả tiền không phải bằng chứng đạt hay được công nhận tín chỉ.

**Bài 4:** Y dựa trên số dư đã cũ, không được ghi thêm 700.000; cần báo phương án hết hiệu lực và tính lại. X gửi lại phải trả đúng kết quả cũ, không thêm dòng. Sau quyết định giải phóng có thể lập phương án mới trả D3 300.000, không khôi phục nguyên Y 700.000.

| Mốc | P | F | A | R | U |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sau X và các yêu cầu cũ bị xử lý | 1.000.000 | 0 | 700.000 | 300.000 | 0 |
| Sau hoàn thất bại và quyết định giải phóng R | 1.000.000 | 0 | 700.000 | 0 | 300.000 |
| Sau phân bổ mới D3 300.000 | 1.000.000 | 0 | 1.000.000 | 0 | 0 |

D3 còn thiếu 400.000. Chưa có chi hoàn thành công nên F luôn bằng 0; giải phóng R chỉ chuyển tiền về U, không tạo nguồn P mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai phương án có cùng tổng phân bổ vẫn có thể chỉ một phương án đúng?
2. Số tiền U chưa dùng có luôn được hoàn hoặc trả bất kỳ khoản nợ nào không?
3. Khi giữ tiền chờ duyệt phân bổ, phải chuyển giữa những thành phần nào? Vì sao không được đồng thời tính vào R và U?
4. Vì sao chính sách phát sinh nghĩa vụ và chính sách phân bổ có thể mang hai phiên bản khác nhau?
5. Một khoản học phí đã trả đủ có chứng minh sinh viên đủ điều kiện tiên quyết hoặc chắc chắn được suất cuối của lớp học phần không?
6. Chống nhận trùng giao dịch ngân hàng có thay thế việc chống ghi trùng quyết định phân bổ không?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Tổng đúng chưa chứng minh đích đúng: một phương án có thể trả sai sinh viên, cơ sở, lần đăng ký hoặc dùng nguồn có chỉ định sai mục đích. Phải kiểm từng dòng và chính sách ngoài phép cộng tổng.
2. Không. U chỉ khả dụng trong giới hạn còn theo nguồn; quyền hoàn và việc chi hoàn phải có căn cứ riêng, không tự sinh từ số tiền còn dư.
3. Chuyển phần được giữ từ U sang R; khi ghi nhận phân bổ thì chuyển R sang A. Tính đồng thời trong R và U cho phép dùng cùng tiền hai lần và làm sai bất biến đối chiếu.
4. Hai quyết định có mốc và phạm vi áp dụng riêng: nghĩa vụ có thể được tính theo biểu phí lúc đăng ký, còn phân bổ dùng chính sách có hiệu lực lúc ghi nhận. Giữ cả hai mới giải thích được lịch sử, không áp bản hiện tại ngược về quá khứ.
5. Không. Phải dùng chương trình của đúng khóa và quy định cơ sở để kiểm tiên quyết, lịch, trạng thái lần đăng ký và quyền nhận chỗ. Danh sách chờ hoặc tranh suất cuối không được giải quyết bằng cách chỉ nhìn số tiền đã nộp.
6. Không. Một kiểm soát bảo đảm một giao dịch ngân hàng chỉ tạo một khoản nộp; kiểm soát kia bảo đảm gửi lại cùng quyết định không dùng nguồn đã có lần nữa. Nguồn không trùng vẫn có thể bị phân bổ trùng nếu thiếu kiểm soát thứ hai.

</details>

## 14. Điểm chốt

Một phương án phân bổ tốt phải trả lời được: **tiền nào, của tài khoản nào, được dùng cho nghĩa vụ nào, bao nhiêu, theo chính sách cơ sở nào và phiên bản nào**.

## Checklist nghiệm thu

- [ ] Truy từng đích nhận về đúng nghĩa vụ, kỳ, lần đăng ký hoặc lần thi; không dùng mã học phần chung thay đích.
- [ ] Kiểm sinh viên, cơ sở, đơn vị, loại tiền, trạng thái và mục đích của cả nguồn lẫn đích trước khi xét ưu tiên.
- [ ] Đối chiếu từng dòng không vượt tiền khả dụng hoặc số nghĩa vụ còn có thể nhận sau tiền giữ liên quan.
- [ ] Tính lại P = F + A + R + U; kiểm mọi thành phần không âm và không đếm tiền giữ hai lần.
- [ ] Hiển thị giới hạn mục đích của phần chưa phân bổ, không gắn nhãn “được hoàn” khi chưa có căn cứ.
- [ ] Thử gửi lại cùng yêu cầu và hai phương án cạnh tranh; xác nhận không sinh dòng trùng hoặc dùng số dư cũ.
- [ ] Với điều chỉnh, truy được dòng gốc, dòng đảo, quyết định và phân bổ mới; xác nhận lịch sử không bị viết lại.
- [ ] Đánh giá kết luận học vụ theo chương trình của khóa và phiên bản quy định cơ sở, không suy từ thông báo nhận tiền.
- [ ] Lưu riêng phiên bản phát sinh phải thu, phiên bản phân bổ và phiên bản điều chỉnh cùng mốc chọn hiệu lực.
- [ ] Thử hoàn thất bại, hết hạn giữ tiền và phương án bị từ chối; kiểm có quyết định giải phóng R và chỉ tăng F khi chi thành công.

Giá trị của phân bổ không chỉ nằm ở phép chia tiền. Nó làm rõ quan hệ giữa nguồn tiền và từng nghĩa vụ trong hành trình đào tạo, để cơ sở và người học cùng giải thích được vì sao một khoản đã được trả, còn thiếu hoặc được giải phóng.

## Tài liệu tham khảo

Các nguồn sau là ví dụ chính thống để khảo sát chính sách theo từng tổ chức và nguồn tiền, không phải quy định mặc định cho cơ sở Việt Nam. Khi áp dụng, lưu phiên bản hoặc thời điểm tra cứu cùng chính sách nội bộ được phê duyệt; PB-CSHN-v3 và các mã trong bài vẫn là giả định học tập.

1. **Cornell University, Office of the Bursar — Payment FAQ.** Tra cứu chỉ dẫn chia khoản thanh toán giữa tài khoản Bursar và CornellCard, làm rõ đích sử dụng tiền theo cơ sở. [Nguồn chính thức](https://bursar.cornell.edu/students-parents/paying-your-bill/payment-faq).
2. **University of Minnesota, One Stop — Student Financial Obligations and Responsibilities eAgreement.** Tra cứu phạm vi dùng hỗ trợ tài chính và các khoản có thể phải trả riêng dù tài khoản có tiền hoàn. [Nguồn chính thức](https://onestop.umn.edu/terms-and-conditions/student-financial-obligations-and-responsibilities-eagreement).
3. **U.S. Department of Education — Federal Student Aid Handbook 2026–2027, Volume 4, Chapter 2: Disbursing Title IV Funds.** Tra cứu chi phí được phép dùng nguồn Title IV, ủy quyền và số dư có; chỉ áp dụng trong bối cảnh chương trình Hoa Kỳ này. [Nguồn chính thức](https://fsapartners.ed.gov/knowledge-center/fsa-handbook/2026-2027/vol4/ch2-disbursing-title-iv-funds).
