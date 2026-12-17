# Đổi lịch CSDL-261-01 và chuyển sinh viên sang lớp còn chỗ

> **Trọng tâm bài học:** Kiểm chứng một phương án nhận lớp CSDL thay thế khi lịch nguồn gây xung đột, từ phát hiện trùng đến đối soát đăng ký và quyền học. **Nguyên tắc cốt lõi:** Lời mời, số chỗ hiển thị và việc đã xem thông báo không thay cho kết quả kiểm tra hiện hành cùng sự đồng ý đúng phương án của sinh viên.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân tích ảnh hưởng của lịch mới đến một lời mời nhận chỗ.
- Tách việc không xác nhận lớp bị trùng khỏi việc đề nghị sang lớp khác.
- Xác định các điều kiện cần kiểm tra lại khi sinh viên chọn lớp đích.
- Mô tả chuyển lớp không tạo hai đăng ký có hiệu lực hoặc vượt sức chứa.
- Ghi nhận bằng chứng về lịch, chính sách và sự đồng ý cho việc đối soát.

## 1. Mục tiêu và phạm vi tình huống

Một thay đổi lịch thực hành có thể làm lời mời nhận chỗ trở nên không còn hợp lệ với sinh viên. Có lớp khác còn chỗ chưa đủ để hệ thống tự chuyển: phải xác định đúng học phần, kỳ học, chương trình áp dụng cho khóa, lịch thực tế và sự đồng ý của sinh viên.

Bài thực hành thuộc nghiệp vụ giáo dục và đào tạo của `BUSINESS_DOMAIN_EDUCATION`, tập trung vào điểm giao giữa mở lớp, đăng ký học phần và xếp lịch. Kết quả cần có là quyết định học vụ có thể giải thích được, không phải một thao tác đổi mã lớp trên màn hình.

Đây là tình huống giả lập tại **Trường Minh Sơn**, theo **HV-2026.1**, kỳ **2026-1**, múi giờ **UTC+7**. Các quy tắc của bài không phải quy định chung cho mọi trường. Khi áp dụng thực tế phải xác định cơ sở đào tạo, văn bản và phiên bản chính sách đang có hiệu lực.

## 2. Đề bài: lịch thay đổi trong lúc mời nhận chỗ

### 2.1. Dữ kiện sử dụng

Đây là **ca C độc lập** trong bộ tình huống `hoc-phan-csdl`. Không cộng dồn số chỗ hoặc diễn biến của ca A, B vào ca này.

| Thành phần | Dữ kiện của ca C |
|---|---|
| Cơ sở, chính sách, kỳ | Trường Minh Sơn; HV-2026.1; kỳ 2026-1 |
| Sinh viên được xét | SV0242, thuộc chương trình CT2025 |
| Điều kiện HP101 | CT2025 chấp nhận kết quả tương đương HP101 đã được duyệt |
| Tình trạng công nợ trong ca | Không nợ |
| Lớp nguồn | CSDL-261-01, sức chứa 40; ca bắt đầu lại từ 39 chỗ xác nhận |
| Điểm phát hiện xung đột | Lúc mời SV0242 nhận chỗ |
| Lịch thực hành cần xét của lớp nguồn | Thứ Ba, 08:00–10:00 |
| Lịch môn khác của SV0242 | Thứ Ba, 09:00–11:00 |
| Lớp thay thế | Lớp 02 của học phần CSDL, học thứ Tư, còn 2 chỗ tại thời điểm quan sát |
| Ràng buộc xử lý | Không xác nhận vào lớp đang trùng; kiểm tra lại lớp 02 và cần sinh viên đồng ý khi chuyển |

Kết quả công nhận tương đương phải được hiểu trong phạm vi CT2025 của SV0242. Không lấy điều kiện của một khóa khác để đánh trượt SV0242, cũng không coi một quyết định tương đương là quyền dùng cho mọi chương trình.

Ca này không cung cấp toàn bộ các khung giờ thứ Tư, lịch thi hay một quy định miễn trùng lịch. Vì vậy, “học thứ Tư” chỉ là cơ sở tìm phương án, **không phải bằng chứng cuối cùng rằng lớp 02 phù hợp**. Các lịch thành phần của lớp đích vẫn phải được tra cứu khi kiểm tra.

### 2.2. Nhiệm vụ trước khi xem phần đối chiếu

Hãy lập phương án xử lý cho các câu hỏi:

1. SV0242 có thể xác nhận CSDL-261-01 ngay khi lời mời xuất hiện không? Chỉ rõ khoảng thời gian xung đột.
2. Trạng thái “được mời” có tương đương “đã đăng ký học” không?
3. Trước khi đề nghị lớp 02 cần biết thêm những dữ liệu nào?
4. Sinh viên chỉ trả lời “để em xem lịch” thì hệ thống được đổi lớp chưa?
5. Nếu lớp 02 còn 2 chỗ khi hiển thị nhưng hết chỗ trước khi sinh viên đồng ý, xử lý thế nào?
6. Sau khi nhận lớp 02 thành công, những bản ghi nào cần liên kết để không còn hai quyền học CSDL trong cùng kỳ?
7. Những điểm nào thuộc chính sách phải hỏi lại trường thay vì tự quyết?

Đầu ra đề nghị: một bảng quyết định, một luồng trạng thái và danh sách tình huống kiểm thử. Phần dưới là cách tự đối chiếu; nên hoàn thành phương án riêng trước khi đọc.

## 3. Xác định đúng đối tượng bị thay đổi

Các khái niệm sau không được dùng thay thế cho nhau:

| Đối tượng | Ý nghĩa trong ca | Sai sót nếu nhập làm một |
|---|---|---|
| Học phần | CSDL là đơn vị học thuật được chương trình quy định | Coi mọi lớp còn chỗ là học phần tương đương |
| Lớp học phần | CSDL-261-01 và lớp 02 là hai tổ chức giảng dạy cụ thể của CSDL | Đổi lịch một lớp thành đổi lịch cho toàn bộ học phần |
| Kỳ học | 2026-1 là phạm vi mở lớp và xét đăng ký | Đưa sinh viên sang lớp còn chỗ ở kỳ khác |
| Lần đăng ký | Một yêu cầu/quan hệ đăng ký có thời điểm, kết quả và lịch sử riêng | Ghi đè yêu cầu cũ khiến mất căn cứ từ chối hoặc chuyển |
| Lời mời nhận chỗ | Cơ hội xác nhận theo điều kiện và thời hạn của trường | Cấp quyền học ngay khi gửi lời mời |
| Lần thi | Sự kiện dự thi được quản lý theo quy định học vụ | Tạo thêm hoặc tiêu một lần thi chỉ vì đổi lớp học |

Trong **ca C**, SV0242 đang ở bước mời nhận chỗ, chưa có căn cứ coi em đã được xác nhận ở CSDL-261-01. Bởi vậy, về nghiệp vụ đây là **không hoàn tất nhận chỗ lớp nguồn và xét một phương án lớp đích**, không phải rút một đăng ký đã xác nhận rồi đăng ký lại.

Một hệ thống có thể gọi cả hai thao tác là “chuyển lớp”, nhưng đặc tả phải tách chúng. Nếu màn hình ghi SV0242 đã xác nhận ở lớp nguồn, dữ liệu đó mâu thuẫn với nhánh đang phân tích; cần đối soát trước khi tiếp tục, không tự biến ca C thành ca sinh viên đã nhập lớp.

Việc đổi lớp cũng không tự phát sinh lần thi mới, không làm mất kết quả công nhận HP101 và không tự thay đổi điểm tích lũy. Nếu một quyền học hoặc kết quả học vụ thực sự bị ảnh hưởng, phải có nghiệp vụ và căn cứ chính sách tương ứng.

## 4. Tự đối chiếu: phát hiện trùng lịch trước khi nhận chỗ

### 4.1. Tính xung đột

Hai buổi cùng thứ Ba, cùng kỳ và có tuần học giao nhau:

- Thực hành CSDL-261-01: 08:00–10:00.
- Môn đang học của SV0242: 09:00–11:00.
- Phần giao: **09:00–10:00**, dài **1 giờ**.

Có thể biểu diễn kiểm tra thời gian như sau:

```text
Có xung đột nếu:
  cùng ngày diễn ra thực tế
  và khoảng tuần/ngày học có giao nhau
  và max(bắt_đầu_1, bắt_đầu_2) < min(kết_thúc_1, kết_thúc_2).

Trong ca C:
  max(08:00, 09:00) = 09:00
  min(10:00, 11:00) = 10:00
  09:00 < 10:00 → trùng lịch.
```

Trong dữ kiện ca C, hai khoảng được xác định là trùng. Khi đặc tả hệ thống thực tế, chỉ cùng thứ chưa đủ: cần xét ngày hiệu lực lịch mới, tuần học, nhóm thực hành và các buổi học cụ thể. Không kết luận từ lịch cũ hoặc chỉ từ một dòng lý thuyết khi xung đột nằm ở thực hành.

### 4.2. Quyết định với lớp nguồn

**Không xác nhận SV0242 vào CSDL-261-01 khi xung đột còn tồn tại.** Không dùng lý do “em đã được mời”, “còn chỗ cuối” hay “hệ thống đã cho đăng ký trước đó” để bỏ qua kiểm tra lịch mới.

Cần lưu được:

- Lịch nào đã được dùng khi tạo lời mời và lịch nào đang có hiệu lực khi xác nhận.
- Buổi thực hành gây trùng và môn đối ứng của SV0242.
- Kết quả kiểm tra tại thời điểm ra quyết định.
- Trạng thái lời mời sau xử lý, kèm căn cứ HV-2026.1 và người/hệ thống xử lý.

Không tự suy ra rằng từ chối xác nhận sẽ xóa SV0242 khỏi danh sách chờ hoặc giữ nguyên thứ tự chờ vô thời hạn. Cách đóng lời mời, giải phóng phần giữ chỗ và xử lý thứ tự chờ phải theo chính sách cụ thể của trường.

## 5. Phân tích ảnh hưởng khi công bố lịch mới

Thay đổi lịch không chỉ có “giờ cũ” và “giờ mới”. Trước khi xử lý từng sinh viên cần xác định đúng phạm vi thay đổi:

| Nội dung cần xác định | Câu hỏi nghiệp vụ |
|---|---|
| Lớp và thành phần lịch | Thay thực hành của CSDL-261-01 hay cả lý thuyết? Có áp dụng cho mọi nhóm không? |
| Phiên bản và hiệu lực | Lịch nào được duyệt? Bắt đầu từ buổi nào? Có thay đổi đang chờ duyệt không? |
| Danh sách bị ảnh hưởng | Ai đã xác nhận, ai được mời, ai đang chờ? Trạng thái nào cần xử lý khác nhau? |
| Khả năng tiếp tục học | Xung đột thực sự với từng sinh viên là gì, có lớp đích nào phù hợp? |
| Quyền quyết định | Ai được duyệt lịch và ai được thực hiện chuyển lớp theo HV-2026.1? |
| Thông báo và phản hồi | Sinh viên đã thấy lịch mới, được đề nghị phương án nào và đã đồng ý điều gì? |

Trong bài này chỉ giải quyết **SV0242 đang được mời**. Không suy từ kết quả của em để chuyển hàng loạt những sinh viên đã xác nhận. Một sinh viên khác có thể không trùng lịch, không phù hợp nhóm thực hành lớp 02 hoặc không đồng ý đổi lớp.

Khi lịch thay đổi sau lúc gửi lời mời, quyết định xác nhận phải dựa trên lịch hiệu lực mới nhất. Nếu đã có một đề nghị chuyển lớp nhưng lịch đích lại đổi trước khi sinh viên chấp thuận, đề nghị cũ không còn đủ căn cứ; phải kiểm tra và cho sinh viên xem lại phương án có thay đổi đáng kể.

## 6. Kiểm tra lớp 02 trước khi đề nghị và trước khi xác nhận

“Lớp 02 còn 2 chỗ” là dữ liệu biến động. Cần ít nhất hai điểm kiểm tra: khi hình thành đề nghị và khi thực sự xác nhận.

| Nhóm kiểm tra | Căn cứ cần dùng | Yêu cầu xử lý |
|---|---|---|
| Đúng học phần, kỳ | CSDL, kỳ 2026-1, hồ sơ mở lớp | Không chuyển sang học phần khác chỉ vì tên gần giống |
| Đúng chương trình/khóa | SV0242 thuộc CT2025; chương trình áp dụng cho khóa | Kiểm tra lớp đích có được phép phục vụ chương trình này |
| Tiên quyết | Quy tắc HP101 của CT2025 và quyết định tương đương đã duyệt | Kiểm tra hiệu lực/phạm vi của quyết định tại thời điểm xét |
| Công nợ và hạn đăng ký | Dữ liệu công nợ hiện hành, điều kiện trong HV-2026.1 | Không lấy kết quả cũ làm bảo đảm cho lần xác nhận sau |
| Toàn bộ lịch | Lý thuyết, thực hành, nhóm học, tuần học và lịch hiện có của SV0242 | Học thứ Tư chưa đủ; phải không trùng các buổi thực tế |
| Suất khả dụng | Sức chứa, số xác nhận và các chỗ giữ còn hiệu lực nếu có | Không dựa duy nhất vào số chỗ đã hiển thị |
| Đăng ký đang tồn tại | Mọi lần đăng ký CSDL của SV0242 trong kỳ | Không tạo hai đăng ký có hiệu lực cho cùng phạm vi cấm trùng |
| Đồng ý chuyển | Lớp đích, lịch và điều kiện đã được sinh viên chấp thuận | Không coi việc mở thông báo là đồng ý |

Dữ kiện ca C cho biết SV0242 không nợ và có công nhận tương đương được CT2025 chấp nhận. Các dữ kiện này giúp giải bài, nhưng trong một luồng thực tế vẫn phải lấy bằng chứng đang hiệu lực khi xác nhận.

Lịch thi, giới hạn tín chỉ, hạn chuyển lớp hoặc điều kiện riêng của lớp đích, nếu được HV-2026.1 quy định, cũng phải được kiểm tra. Đề bài chưa cung cấp kết quả của những kiểm tra đó, nên không được ghi như các điều kiện đã chắc chắn đạt.

## 7. Đề nghị chuyển lớp phải có nội dung đủ để đồng ý

Một đề nghị có thể trình bày như sau:

> Lịch thực hành CSDL-261-01 vào thứ Ba 08:00–10:00 trùng môn bạn đang học từ 09:00–11:00, nên chưa thể xác nhận lớp này. Có phương án lớp 02 của CSDL trong kỳ 2026-1, học thứ Tư. Bạn cần xem lịch đầy đủ và chọn có chuyển hay không. Số chỗ sẽ được kiểm tra lại khi xác nhận.

Đây là **mẫu nội dung nghiệp vụ**, chưa phải thông báo đã gửi. Khi dùng thật phải điền lịch đầy đủ, điều kiện và thời hạn theo trường; không để sinh viên chấp thuận một phương án chỉ ghi “thứ Tư”.

Bằng chứng đồng ý cần gắn với:

- SV0242 và đề nghị cụ thể.
- Lớp nguồn CSDL-261-01, lớp đích 02, học phần CSDL, kỳ 2026-1.
- Lịch đích và phiên bản lịch đã được hiển thị.
- Thời điểm phản hồi theo UTC+7.
- Nội dung thay đổi và các điều kiện học vụ/tài chính được thông báo, nếu có.

“Để em xem lịch”, im lặng, đã đọc tin hoặc đồng ý nhận thông báo **không phải** đồng ý chuyển lớp. Nếu trường thực hiện qua cán bộ, vẫn cần hình thức chấp thuận hợp lệ được HV-2026.1 công nhận và lưu được bằng chứng.

Không tự bổ sung một cam kết “giữ 2 chỗ đến khi phản hồi”. Muốn có giữ chỗ phải có quy tắc riêng về số chỗ, thời hạn và giải phóng chỗ. Thông báo còn chỗ không đồng nghĩa đã giữ chỗ cho SV0242.

## 8. Luồng xử lý đề nghị

Các tên trạng thái dưới đây là tên phân tích để làm rõ nghiệp vụ, không phải bộ mã bắt buộc của hệ thống hiện hữu.

```mermaid
flowchart TD
    A[SV0242 được mời nhận chỗ lớp 01] --> B[Kiểm tra lịch có hiệu lực]
    B --> C[Phát hiện trùng thứ Ba 09–10]
    C --> D[Không xác nhận lớp 01]
    D --> E[Kiểm tra lớp 02 kỳ 2026-1]
    E --> F{Đủ dữ kiện và điều kiện sơ bộ?}
    F -- Không --> G[Ghi lý do và xử lý tiếp theo chính sách]
    F -- Có --> H[Đề nghị lịch đầy đủ cho SV0242]
    H --> I{Sinh viên đồng ý?}
    I -- Chưa hoặc không --> J[Không chuyển lớp]
    I -- Có --> K[Kiểm tra lại lịch, điều kiện và chỗ]
    K --> L{Vẫn hợp lệ?}
    L -- Không --> M[Không xác nhận, thông báo kết quả]
    L -- Có --> N[Xác nhận lớp 02 và đóng liên hệ lớp 01 theo chính sách]
    N --> O[Đối soát đăng ký, chỗ và quyền học]
```

### 8.1. Tại bước xác nhận

Một kết quả nghiệp vụ hoàn chỉnh cần bảo đảm:

1. Lớp đích còn chỗ hợp lệ tại thời điểm quyết định.
2. Sự đồng ý vẫn áp dụng cho lịch và điều kiện hiện hành.
3. Có một đăng ký CSDL hợp lệ cho SV0242 ở lớp đích, không có hai đăng ký đang hiệu lực ngoài quy định.
4. Lời mời/quan hệ chờ ở lớp nguồn được xử lý theo đúng chính sách, không tiếp tục cấp quyền nhận một chỗ khác cho cùng nhu cầu đã hoàn tất.
5. Mọi phần giữ chỗ liên quan được giải phóng hoặc chuyển trạng thái đúng, không giải phóng trùng.
6. Quyền học, danh sách lớp và kết quả hiển thị cho sinh viên thống nhất.

Có thể thực hiện bằng một giao dịch hoặc một quy trình nhiều bước có cơ chế phục hồi, nhưng tiêu chí nghiệp vụ không thay đổi: không báo thành công khi chỉ hoàn tất một nửa. Nếu đã xác nhận lớp 02 mà đóng lời mời nguồn thất bại, phải ghi nhận trạng thái cần đối soát và ngăn việc nhận thêm lớp nguồn; không tạo đăng ký đích lần nữa khi thử lại.

Trong ca C, chưa có xác nhận ở lớp nguồn nên **không giảm số xác nhận CSDL-261-01 từ 39 xuống 38** khi SV0242 không nhận chỗ. Việc hết hạn hoặc đóng một chỗ giữ, nếu có, chỉ tác động sổ giữ chỗ tương ứng.

### 8.2. Khi chỗ thay đổi trong lúc chờ phản hồi

Nếu lớp 02 từ 2 chỗ về 0 trước lúc SV0242 xác nhận:

- Không vượt sức chứa để thực hiện đề nghị cũ.
- Không ghi “đã chuyển” rồi mới tìm chỗ sau.
- Trả kết quả lớp đích không còn chỗ, lưu lần kiểm tra mới.
- Tìm phương án khác hoặc xử lý danh sách chờ nếu chính sách cho phép.
- Không tự đưa SV0242 vào danh sách chờ lớp 02 nếu chưa có căn cứ chính sách và lựa chọn cần thiết của sinh viên.

Đây là nhánh phát sinh để kiểm thử tính biến động, không phải dữ kiện rằng ca C chắc chắn hết chỗ.

## 9. Bảng quyết định tự đối chiếu

| Tình huống | Xác nhận lớp 01? | Xác nhận lớp 02? | Việc cần làm |
|---|---|---|---|
| Lời mời lớp 01 gặp xung đột thứ Ba | Không | Chưa | Ghi xung đột; xét phương án đích |
| Lớp 02 còn 2 chỗ nhưng chưa biết lịch đầy đủ | Không | Không | Bổ sung dữ liệu lịch và kiểm tra |
| Lớp 02 qua kiểm tra sơ bộ, chưa có đồng ý | Không | Không | Chờ phản hồi hợp lệ; không tự chuyển |
| Sinh viên đồng ý nhưng lịch lớp 02 thay đổi gây trùng | Không | Không | Từ chối xác nhận với dữ kiện mới; đề nghị lại nếu có phương án |
| Sinh viên đồng ý, lớp 02 hết chỗ khi xác nhận | Không | Không | Báo hết chỗ, không vượt sức chứa |
| Đồng ý đúng phương án, mọi điều kiện còn đạt và còn chỗ | Không | Có | Ghi nhận một kết quả chuyển/nhận lớp đích hoàn chỉnh |
| Sinh viên từ chối lớp 02 | Không | Không | Lưu từ chối; xử lý lời mời/chờ nguồn theo HV-2026.1 |
| Nhận lặp cùng một yêu cầu đã thành công | Không tạo mới | Không tạo thêm | Trả lại kết quả đã có, không chiếm thêm chỗ |

Trong nhánh thành công, nếu không có biến động khác và số “còn 2 chỗ” đã là khả dụng sau mọi chỗ giữ hợp lệ, việc xác nhận một sinh viên làm lớp 02 **còn 1 chỗ**. Đề bài không cho tổng sức chứa và số xác nhận ban đầu của lớp 02, nên không tự bịa hai con số đó.

Với lớp 01, chỉ biết số xác nhận là 39 trong nhánh không nhận SV0242. Không được đồng nhất “40 − 39 = 1 chỗ chưa xác nhận” với “mọi người đều có thể nhận ngay 1 chỗ”: các lời mời hoặc phần giữ chỗ còn hiệu lực, nếu có, phải được đối soát riêng.

## Sản phẩm mẫu: phiếu xử lý ca C từ xung đột đến kết quả có căn cứ

Phiếu **MS-C-0242-01** dưới đây là sản phẩm phân tích cho đúng ca C tại Trường Minh Sơn, không phải bằng chứng rằng một chuyển lớp đã được hệ thống thật thực hiện. Mã phiếu chỉ phục vụ minh họa; dữ kiện nền vẫn là SV0242, CT2025, HV-2026.1 và kỳ 2026-1. Không dùng mốc giữ chỗ 10:00–10:30 của ca A để gán thời hạn cho ca C.

**Đầu vào → xử lý → đầu ra.** Tiếp nhận lời mời, lấy lịch nguồn đang hiệu lực và lịch đối ứng, tính giao 09:00–10:00 rồi chặn nhận lớp 01. Chuyên viên chỉ tìm lớp 02 như phương án để kiểm tra; vì chưa có lịch đích đầy đủ và bằng chứng đồng ý, phiếu kết thúc vòng xử lý hiện tại ở trạng thái chưa chuyển, kèm yêu cầu bổ sung cụ thể.

| Thành phần MS-C-0242-01 | Giá trị có thể đối chiếu |
|---|---|
| Phạm vi | SV0242 / CT2025 / CSDL / 2026-1 / HV-2026.1; giờ trường UTC+7 |
| Quan hệ nguồn | Được mời nhận CSDL-261-01, chưa xác nhận; lớp nguồn có 39 xác nhận trên sức chứa 40 |
| Chứng cứ xung đột | Thực hành thứ Ba 08:00–10:00 và môn đang học 09:00–11:00; giao 09:00–10:00 |
| Kết quả nguồn | Không xác nhận lớp 01; không cấp quyền lớp nguồn; số xác nhận vẫn 39 |
| Căn cứ sơ bộ về người học | Không nợ; kết quả tương đương HP101 được CT2025 chấp nhận theo dữ kiện ca C |
| Phương án đích | Lớp 02 của CSDL, kỳ 2026-1, học thứ Tư, đang quan sát còn 2 chỗ; không tự đặt mã đầy đủ của lớp hoặc suy sức chứa |
| Phần chưa đủ chứng cứ | Lịch thành phần và tuần học đầy đủ của lớp 02; kết quả kiểm tra tại lúc xác nhận; sự đồng ý áp dụng cho đúng phương án |
| Đầu ra hiện tại | **Chưa chuyển**; không tạo đăng ký đích hoặc khoản thu thứ hai; số chỗ đích chưa bị chiếm bởi phiếu này |
| Đầu việc tiếp theo | Đơn vị phụ trách cung cấp lịch và xác minh điều kiện; sinh viên xem đủ phương án rồi lựa chọn; thời hạn và cách xử lý lời mời phải có căn cứ của trường |
| Dấu vết | Phiên bản lịch đã dùng, dữ liệu khả dụng, quyết định tương đương, phản hồi thực tế và kết quả từng lần kiểm tra; phần chưa biết không được điền giả là đã đạt |

**Nhánh hoàn tất có điều kiện.** Giả sử một vòng xử lý tiếp theo đã có đủ lịch và bằng chứng: các kiểm tra đều đạt theo CT2025/HV-2026.1, SV0242 đồng ý đúng phương án hiện hành, khả dụng đích vẫn là 2 sau mọi giữ chỗ hợp lệ, và quy tắc đóng quan hệ nguồn đã được xác minh. Khi đó mới thực hiện một lần nhận lớp đích, ghi kết quả có hiệu lực, đối soát quyền học và đóng quyền nhận nguồn theo quy tắc đã xác minh. Nếu không có biến động khác, đích còn 1 chỗ; nguồn vẫn 39 xác nhận vì SV0242 chưa từng chiếm một xác nhận ở đó. Thử lại cùng yêu cầu phải dẫn tới kết quả đã có, không tạo đăng ký thứ hai. Đây là nhánh giả định để kiểm chứng luồng thành công, không bổ sung việc “đã đồng ý” vào dữ kiện gốc.

**Ba quyết định thiết kế và lý do:**

1. **Tách chặn nguồn khỏi thành công ở đích.** Kết luận không nhận lớp trùng là chắc chắn, nhưng không trao quyền tự chọn lớp khác cho sinh viên; mô hình này tránh dùng một từ chối làm bằng chứng đồng ý.
2. **Gắn phản hồi với lịch cụ thể, rồi kiểm tra lại khi xác nhận.** Sự đồng ý có ý nghĩa với phương án đã được thấy; số chỗ và lịch có thể đổi sau đó. Dùng lại một cờ “đã đồng ý” mà không biết phiên bản sẽ nhận lớp ngoài lựa chọn của người học.
3. **Giữ quan hệ một yêu cầu – một kết quả và dấu vết đối soát.** Một thông báo lặp hoặc lỗi đóng nguồn không được chiếm thêm chỗ. Giữ lịch sử nguồn giúp giải thích không nhận mà không duy trì hai quyền học đang hoạt động.

**Ngoại lệ cần kiểm chứng.** Nếu lịch đích mới gây trùng sau khi sinh viên đã đồng ý, không xác nhận theo phản hồi cũ; kiểm tra lại và đề nghị lại phương án thay đổi. Nếu chỗ đích về 0, không vượt sức chứa hoặc tự thêm danh sách chờ. Nếu đã có đăng ký đích nhưng bước đóng quyền nhận nguồn lỗi, giữ đầu việc đối soát và chặn nhận nguồn trong khi phục hồi; không nhận đích thêm lần nữa hay báo hoàn tất trước khi trạng thái và quyền học khớp nhau.

## 10. Hồ sơ và dấu vết cần có sau xử lý

Một hồ sơ có thể tự giải thích được quyết định cần liên kết, không chỉ lưu một câu “đã chuyển”:

| Nhóm bằng chứng | Nội dung tối thiểu |
|---|---|
| Căn cứ học vụ | Trường Minh Sơn; HV-2026.1; CT2025 áp dụng cho SV0242; kỳ 2026-1 |
| Thay đổi lịch nguồn | Phiên bản lịch cũ/mới nếu có, hiệu lực, thành phần thực hành bị thay |
| Xung đột | CSDL thứ Ba 08–10; môn đối ứng 09–11; giao 09–10 |
| Kiểm tra lớp đích | Lớp 02 của CSDL; lịch đầy đủ; chỗ và điều kiện tại từng lần kiểm tra |
| Phản hồi | Đề nghị đã hiển thị, chấp thuận/từ chối, thời điểm, bằng chứng |
| Kết quả đăng ký | Liên kết yêu cầu nguồn và kết quả đích; trạng thái cuối; lý do không xác nhận nguồn |
| Đối soát | Số xác nhận, chỗ giữ, quyền học và các lỗi cần phục hồi nếu có |

Đăng ký nguồn không nên bị xóa để “làm sạch”: cần giữ được vì sao một sinh viên đã được mời mà không nhận lớp đó. Tuy nhiên, giữ lịch sử không có nghĩa duy trì hai quyền học đang hoạt động.

Quyền học sau thành công phải trỏ về lớp đích. Với ca C, hệ thống không được cấp quyền lớp nguồn chỉ vì từng phát lời mời. Nếu có tài nguyên dùng chung cấp học phần và tài nguyên riêng cấp lớp, phải phân biệt để thu hồi/cấp đúng phạm vi.

## 11. Không tự lẫn chuyển lớp với rút học phần và hoàn phí

Ca C không nói SV0242 rút khỏi học phần CSDL; mục tiêu là tiếp tục học ở lớp phù hợp. Vì vậy:

- Không tự áp dụng nghiệp vụ hoàn học phí chỉ vì đổi lớp.
- Không tự tạo một khoản thu CSDL thứ hai sau khi nhận lớp đích.
- Nếu chính sách có chênh lệch phí giữa lớp/nhóm, cần xác định và thông báo trước khi đồng ý; bài này chưa cho quy tắc đó.
- Không kéo ca rút học phần hoàn 100% hoặc ca phúc khảo vào phép tính của ca C.

Nếu trường muốn dùng quy trình rút và đăng ký lại để triển khai chuyển lớp, BA phải chỉ ra hệ quả học vụ, phí và mất chỗ, rồi xác nhận căn cứ chính sách. Không dùng một thao tác kỹ thuật thuận tiện để mặc nhiên thay đổi ý nghĩa của yêu cầu sinh viên.

## 12. Các tình huống kiểm thử nghiệp vụ

| Mã | Thiết lập/thao tác | Kết quả cần quan sát |
|---|---|---|
| C-01 | Mời SV0242 vào lớp 01 với lịch thứ Ba 08–10 và môn 09–11 | Xung đột 09–10; không xác nhận; không cấp quyền lớp 01 |
| C-02 | Lịch cũ không trùng, lịch mới có hiệu lực trước khi xác nhận và gây trùng | Quyết định dùng lịch mới, không dựa kết quả kiểm tra cũ |
| C-03 | Lớp 02 hiển thị còn 2 chỗ nhưng thiếu giờ thực hành | Chưa cho kết luận đủ điều kiện chuyển |
| C-04 | Có phương án hợp lệ nhưng SV0242 chỉ xem thông báo | Không chuyển, không ghi bằng chứng đồng ý giả |
| C-05 | SV0242 đồng ý, kiểm tra cuối vẫn đạt, lớp đích còn 2 chỗ | Một đăng ký đích có hiệu lực; còn 1 chỗ nếu không có biến động khác |
| C-06 | Lớp đích hết chỗ trước xác nhận | Không vượt sức chứa; không báo thành công; giữ lịch sử đề nghị |
| C-07 | Sau đồng ý, lịch đích đổi và trùng một buổi khác | Kiểm tra lại không đạt; không xác nhận theo đề nghị lỗi thời |
| C-08 | Kết quả tương đương hợp lệ cho CT2025 được dùng đúng phạm vi | Không từ chối vì áp điều kiện của CT2024 hoặc một khóa khác |
| C-09 | Gửi lặp yêu cầu đã thành công | Không tăng thêm số xác nhận, không phát sinh đăng ký/thu phí thứ hai |
| C-10 | Xác nhận đích thành công nhưng bước đóng lời mời nguồn lỗi | Có trạng thái đối soát; ngăn nhận thêm nguồn; phục hồi không chiếm thêm chỗ |
| C-11 | Sinh viên từ chối lớp 02 | Không tự chuyển; trạng thái chờ/lời mời nguồn theo chính sách đã xác minh |
| C-12 | Đóng lời mời nguồn khi SV0242 chưa từng xác nhận ở đó | Số xác nhận lớp 01 không bị giảm từ 39 xuống 38 |

Các ca thay đổi lịch đích, hết chỗ hoặc lỗi phục hồi là biến thể kiểm thử, không được cộng dồn thành một diễn biến bắt buộc của đề bài.

## 13. Những điều phải chốt với Trường Minh Sơn

Kết luận “không xác nhận lớp 01 đang trùng; chỉ nhận lớp 02 sau kiểm tra và đồng ý” đã rõ từ đề. Các chi tiết sau chưa được phép tự điền bằng thông lệ của trường khác:

- Quy tắc đóng lời mời nguồn: hết hiệu lực, từ chối hay hủy do đổi lịch? Chỗ giữ được giải phóng khi nào?
- Sinh viên còn được giữ vị trí chờ ở lớp nguồn sau khi từ chối phương án khác không?
- Nhận lớp đích thành công thì quan hệ chờ nguồn được kết thúc theo quy tắc nào?
- Thời hạn phản hồi và giữ chỗ cho đề nghị chuyển là bao lâu, nếu trường có cơ chế này?
- Ai có thẩm quyền duyệt lịch mới, chuyển lớp và xử lý ngoại lệ?
- Hạn chuyển lớp, giới hạn tín chỉ, tài chính và lịch thi có tạo thêm điều kiện không?
- Hình thức nào được coi là đồng ý hợp lệ và giữ bằng chứng trong bao lâu?

Đây là các điểm cần hoàn thiện chính sách hoặc cấu hình trước triển khai, không phải lý do để tự bỏ qua xung đột hoặc tự chuyển lớp trong bài thực hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Coi lời mời là đã có đăng ký nguồn | Lẫn quyền được xem xét với kết quả xác nhận; dễ giảm nhầm 39 xuống 38 | Kiểm tra quan hệ nguồn thực tế; ca C giữ 39, chỉ đóng lời mời/giữ chỗ theo chính sách được xác minh |
| Tự chuyển khi lớp 02 hiển thị còn 2 chỗ | Bỏ qua quyền lựa chọn và lịch đích chưa đầy đủ | Chỉ tạo phương án; thu thập lịch, điều kiện và đồng ý đúng phương án trước kiểm tra cuối |
| Dùng “thứ Tư” để kết luận chắc chắn không trùng | Không có giờ, tuần và mọi thành phần lịch; xung đột có thể bị che | Đối chiếu toàn bộ buổi thực tế với lịch người học, không chỉ tên thứ hoặc giờ lý thuyết |
| Dùng chấp thuận cũ sau khi lịch đích đổi đáng kể | Sinh viên chưa đồng ý với dữ liệu đang dùng | Lưu phiên bản đã hiển thị, phát hiện thay đổi; yêu cầu lựa chọn lại theo quy trình, không sửa bằng chứng phản hồi cũ |
| Dùng số chỗ lúc gửi đề nghị cho lần xác nhận sau | Dữ liệu đã lỗi thời; có thể vượt sức chứa | Kiểm tra khả dụng gồm giữ chỗ còn hiệu lực ngay tại quyết định; đích về 0 thì không nhận |
| Nhận lại lớp đích để sửa lỗi đóng nguồn | Nhầm phục hồi bước sau với một lần đăng ký mới; chiếm thêm chỗ và cấp quyền trùng | Tìm đúng kết quả đã có, chỉ phục hồi phần chưa hoàn tất và đối soát một lần tác động |
| Tự hoàn 1.350.000 đồng hoặc giữ quyền 30 phút theo ca khác | Cộng dồn ca học vụ/ca A vào ca C; đổi sai nghĩa vụ tài chính và thời hạn | Giữ từng ca độc lập; ca C chưa có quy tắc hoàn phí/giữ chỗ, phải xác minh trước khi áp dụng |

## Bài thực hành

Bốn bài sau là các bộ kiểm thử **độc lập**, không nối diễn biến giữa chúng. Dữ kiện bổ sung chỉ dùng cho bài được ghi, không thay nội dung chuẩn của ca C hoặc tự xác lập chính sách thật của Trường Minh Sơn.

### Bài 1. Kết luận được gì khi mới nhận lời mời?

Dùng đúng ca C: SV0242/CT2025, kỳ 2026-1, không nợ, có tương đương HP101 được chấp nhận; lớp nguồn 40 chỗ với 39 xác nhận, thực hành thứ Ba 08:00–10:00; môn đang học 09:00–11:00. Lớp 02 thứ Tư đang hiện còn 2 chỗ nhưng không có giờ đầy đủ hoặc phản hồi đồng ý.

Hãy xuất một bảng gồm giao thời gian, quyết định nguồn, quyết định đích, số xác nhận nguồn sau xử lý và hai đầu việc tiếp theo. Trả lời thêm tại sao không được trừ một xác nhận nguồn hoặc coi việc chuyển đã thành công.

### Bài 2. Chấp thuận có còn dùng được sau đổi lịch?

Đây là biến thể kiểm thử riêng, vẫn SV0242/CT2025 trong ca C. Phương án lớp 02 đã được kiểm tra đầy đủ và SV0242 đồng ý với bản lịch L2: thực hành thứ Tư 13:00–15:00, môn đang học thứ Tư 15:00–17:00; hai buổi cùng tuần, quy tắc xét khoảng kết thúc không bao gồm giờ cuối. Các kiểm tra khác đều đạt theo giả định bài này và khả dụng còn 2.

Trước xác nhận, trường công bố L3 có hiệu lực: thực hành lớp 02 thành 14:00–16:00, các dữ kiện khác giữ nguyên. Hãy so sánh giao thời gian ở L2/L3, quyết định có thể xác nhận theo phản hồi cũ hay không và loại bằng chứng cần bổ sung. Không tự giả định có miễn trùng lịch.

### Bài 3. Đã đồng ý nhưng lớp đích hết chỗ

Biến thể độc lập: lịch lớp 02 đã đầy đủ và không trùng, mọi điều kiện học vụ/tài chính đạt, SV0242 đã đồng ý đúng bản lịch hiện hành. Không có cơ chế giữ chỗ cho đề nghị. Đích còn 2 lúc hiển thị nhưng kiểm tra tại lúc xác nhận cho kết quả 0; nguồn vẫn 39 xác nhận và SV0242 chưa xác nhận nguồn.

Hãy lập đầu ra từ chối/tạm chưa hoàn tất gồm lý do, số chỗ bị tác động bởi yêu cầu này, điều cần thông báo và cách giữ hồ sơ. Trong nhánh so sánh độc lập, nếu khả dụng vẫn là 2 và toàn bộ điều kiện khác không đổi, nêu số khả dụng sau đúng một lần nhận thành công. Không tự suy sức chứa của lớp 02.

### Bài 4. Thiết kế phục hồi mà không nhận lớp hai lần

Biến thể độc lập: trước quyết định, khả dụng đích là 2; lịch và điều kiện hợp lệ, đồng ý đúng phương án đã được lưu. Yêu cầu YC-C04 đã tạo thành công một đăng ký đích và còn 1 chỗ, nhưng cập nhật đóng quyền nhận từ lời mời nguồn thất bại. Nguồn vẫn 39 xác nhận vì SV0242 chưa từng được nhận vào nguồn. Quy tắc đã xác minh cho bài này yêu cầu sau khi nhận đích thì kết thúc quyền nhận nguồn cho cùng nhu cầu. Không có biến động ngoài yêu cầu.

Thiết kế ít nhất bốn tiêu chí Given–When–Then cho: gửi lại YC-C04, xử lý lỗi đóng nguồn, ngăn nhận thêm nguồn và hoàn tất đối soát. Nêu quan hệ dữ liệu tối thiểu để chứng minh một yêu cầu chỉ sinh một kết quả, trạng thái nào chưa được báo hoàn tất, số chỗ đích/nguồn và quyền học cuối.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** giao là 09:00–10:00, dài một giờ. Không nhận lớp 01; chưa được nhận lớp 02. Số xác nhận nguồn vẫn 39 vì lời mời không phải một xác nhận đã có; chưa có hành động nhận đích nên không chiếm chỗ ở đó. Đầu việc là bổ sung lịch thành phần/tuần học và kiểm tra phương án, rồi thu nhận lựa chọn hợp lệ sau khi hiển thị đủ. Việc “có thể xem xét lớp 02” chưa chứng minh đã đủ điều kiện hoặc đã đồng ý.
2. **Bài 2:** L2 có max(13:00, 15:00) = min(15:00, 17:00) = 15:00 nên hai khoảng không giao theo quy tắc bài. L3 giao 15:00–16:00, dài một giờ. Không xác nhận bằng phản hồi cho L2: lịch hiện hành đã đổi và đang trùng, nên chỉ xin “đồng ý lại” cũng chưa đủ để bỏ qua xung đột. Giữ L2 và phản hồi cũ như lịch sử, lưu L3 cùng kết quả chặn; cần một phương án không trùng được kiểm tra đủ và lựa chọn mới trước khi có thể nhận.
3. **Bài 3:** kết quả chưa nhận đích vì không còn chỗ tại quyết định, không phải do sinh viên thiếu đồng ý. Yêu cầu không làm tăng xác nhận đích hoặc giảm nguồn; nguồn giữ 39. Thông báo rõ lần kiểm tra mới và khả năng tìm phương án khác theo chính sách, không báo đã chuyển hay tự thêm hàng chờ. Giữ đề nghị, phản hồi, bản lịch và bằng chứng số chỗ thay đổi. Ở nhánh độc lập mọi điều kiện đạt với khả dụng 2, một xác nhận hợp lệ làm còn 1, không suy ra sức chứa hoặc số đăng ký toàn lớp.
4. **Bài 4:** cần ít nhất bốn tiêu chí sau:
   - **Given** YC-C04 đã có đăng ký đích, **When** nhận lại cùng yêu cầu, **Then** trả hoặc đối soát đúng kết quả cũ, không tạo đăng ký hay thu phí thứ hai; khả dụng đích vẫn 1.
   - **Given** đăng ký đích đã thành công nhưng đóng nguồn lỗi, **When** phục hồi, **Then** xử lý đúng quan hệ nguồn còn mở theo quy tắc đã xác minh; không chạy lại bước chiếm chỗ, không giảm 39 nguồn thành 38.
   - **Given** kết quả đích có hiệu lực và quyền nhận nguồn đang cần đối soát, **When** phát sinh thao tác nhận nguồn cho cùng nhu cầu, **Then** chặn nhận thêm theo quy tắc bài, giữ bằng chứng và giao đầu việc xử lý thay vì cấp hai quyền.
   - **Given** đóng quyền nhận nguồn và đồng bộ quyền học đã xong, **When** đối soát cuối, **Then** đúng một đăng ký đích, quyền lớp đích hợp lệ, không có quyền lớp nguồn do lời mời, đích còn 1 và nguồn giữ 39; lúc đó mới kết thúc quy trình.
   Liên kết tối thiểu gồm YC-C04, SV0242, CSDL/kỳ 2026-1, quan hệ lời mời nguồn, đăng ký đích, phiên bản lịch/đồng ý và từng kết quả phục hồi. Trước bước đối soát cuối phải thể hiện cần đối soát, không báo thành công toàn bộ chỉ vì một bước đã ghi được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lời mời nhận chỗ chưa đủ để cấp quyền học?
2. Vì sao CT2025 và quyết định tương đương HP101 phải đi cùng SV0242 khi kiểm tra?
3. “Lớp đích còn chỗ” và “chỗ được giữ cho người học” khác nhau thế nào?
4. Vì sao ngày thứ Tư không đủ để kết luận không trùng lịch?
5. Sau thay đổi lịch đích, phải phân biệt những gì trước khi dùng lại phản hồi đồng ý?
6. Vì sao chuyển lớp trong ca C không tự làm phát sinh hoàn phí hoặc một lần thi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lời mời chỉ là cơ hội xét nhận theo chính sách; xác nhận còn cần điều kiện, khả dụng và lựa chọn hợp lệ. Cấp quyền ngay từ lời mời sẽ trao quyền lớp nguồn cho người chưa được nhận.
2. Công nhận tương đương có phạm vi theo chương trình và chủ thể. Áp quy tắc CT2024 hoặc một quyết định của người khác sẽ đổi sai điều kiện tiên quyết, dù tên học phần vẫn là HP101.
3. Chỗ còn là khả dụng tại một lần quan sát; giữ chỗ là quyền có điều kiện, phạm vi và thời hạn cụ thể nếu chính sách cho phép. Số 2 trên màn hình không chứng minh đã dành một chỗ cho SV0242.
4. Cần đủ giờ, tuần học và mọi thành phần, kể cả thực hành. Hai lớp khác thứ có thể không trùng phần đang xét, nhưng một buổi khác của lớp đích vẫn có thể gây xung đột.
5. Phải tách bản đã hiển thị và được chấp thuận, bản đang hiệu lực và mức tác động của thay đổi. Lịch thay đổi đáng kể không được kế thừa tự động phản hồi cũ; đồng thời phải kiểm tra lại điều kiện và chỗ tại quyết định.
6. Ca C là xét nhận phương án CSDL khác, không có dữ kiện rút học phần hoặc tạo kết quả dự thi. Nghĩa vụ tài chính và lần thi là nghiệp vụ riêng cần căn cứ tương ứng, không suy từ việc đổi mã lớp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Tình huống xác định đúng Trường Minh Sơn, HV-2026.1, CT2025, kỳ 2026-1 và ca C độc lập.
- [ ] Lời mời nguồn tách khỏi xác nhận đăng ký; số xác nhận nguồn không bị giảm sai từ 39.
- [ ] Giao thứ Ba 09:00–10:00 được tính và dùng để chặn xác nhận lớp nguồn.
- [ ] Lịch đích có đủ giờ, tuần và thành phần trước khi kết luận không trùng.
- [ ] Công nhận tương đương HP101 được kiểm đúng người, chương trình, phạm vi và hiệu lực.
- [ ] Các điều kiện chưa có dữ kiện được giữ rõ là cần xác minh, không điền giả là đạt.
- [ ] Bằng chứng đồng ý gắn đúng lớp, lịch và điều kiện đã hiển thị; không dùng im lặng hoặc chỉ xem tin.
- [ ] Khả dụng được kiểm tra lại tại lúc quyết định, không dùng số chỗ cũ hoặc tự đặt quy tắc giữ chỗ.
- [ ] Lịch đích đổi đáng kể được kiểm tra và xử lý lựa chọn lại phù hợp, không dùng chấp thuận lỗi thời.
- [ ] Một yêu cầu lặp không sinh thêm đăng ký, chiếm thêm chỗ hoặc thu phí lần hai.
- [ ] Lỗi đóng nguồn có đầu việc đối soát và ngăn nhận thêm, không báo thành công toàn bộ quá sớm.
- [ ] Kết quả cuối khớp đăng ký, quyền học và lịch sử; không lẫn hoàn phí hay lần thi của các ca độc lập.

## 14. Kết luận của ca C

SV0242 **không được xác nhận vào CSDL-261-01** vì thực hành thứ Ba 08:00–10:00 trùng môn 09:00–11:00 trong một giờ. Lớp 02 học thứ Tư, còn 2 chỗ chỉ là phương án có thể xem xét.

Kết quả chuyển chỉ hoàn tất khi đã kiểm tra lớp đích theo CT2025, HV-2026.1 và dữ liệu hiện hành, có sự đồng ý đúng phương án của SV0242, còn chỗ tại thời điểm xác nhận, đồng thời xử lý nhất quán đăng ký, lời mời/chờ và quyền học. Không có các bằng chứng đó thì kết quả đúng là **chưa chuyển**, không phải “đã tự chuyển sang lớp còn chỗ”.

## Tài liệu tham khảo

HV-2026.1, CT2025 và mã MS-C-0242-01 là giả lập dùng cho bài học. Các nguồn dưới đây giúp tra cứu ranh giới nghiệp vụ và cách tổ chức bằng chứng, không xác lập thời hạn giữ chỗ, quyền miễn trùng hoặc quy trình chuyển của Trường Minh Sơn. Khi triển khai thật, cần đối chiếu văn bản và quy chế áp dụng cho đúng cơ sở, khóa, chương trình và thời điểm.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và phạm vi trách nhiệm cụ thể hóa quy định ở cơ sở trước khi chốt điều kiện đăng ký/chuyển; kiểm tra cả hiệu lực và chuyển tiếp, không coi dữ kiện bài học là điều khoản pháp luật. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Oracle PeopleSoft Campus Solutions, Swapping Classes.** Tra sự tách biệt giữa lựa chọn lớp, xác nhận lựa chọn và xem kết quả yêu cầu trong một sản phẩm quản lý đào tạo. Nguồn này mô tả đổi một đăng ký đã tồn tại; ca C đang có lời mời nên không được sao chép nguyên nghĩa “rút lớp đã xác nhận” sang ca C. [Tài liệu chính thức Oracle](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/campus-self-service/swapping-classes.html).
3. **Oracle PeopleSoft Campus Solutions, Modifying Scheduled Class Meetings.** Tra các nhóm thông tin lịch, kiểm soát đăng ký và lịch thi của một lớp để lập danh sách đầu vào cần đối chiếu khi lịch thay đổi; không lấy cấu hình sản phẩm thay chính sách của trường. [Tài liệu chính thức Oracle](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/modifying-scheduled-class-meetings.html).
4. **W3C, PROV-DM: The PROV Data Model.** Tra quan hệ nguồn dữ liệu, hoạt động, chủ thể và phiên bản để thiết kế dấu vết của lịch, đồng ý, yêu cầu và kết quả phục hồi; đây là mô hình nguồn gốc dữ liệu, không phải quy chế học vụ. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).

