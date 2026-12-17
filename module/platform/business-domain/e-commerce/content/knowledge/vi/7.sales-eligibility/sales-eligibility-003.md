# Thiết kế thời gian bắt đầu, kết thúc và múi giờ mở bán

> **Trọng tâm:** Thiết kế cửa sổ mở bán để mỗi dòng hàng được quyết định quyền mua, giá và số lượng giữ tại một thời điểm chuẩn hóa, thay vì dựa vào đồng hồ trên trang. **Nguyên tắc cốt lõi:** Tách thời hạn nhận đơn mới khỏi hạn giữ của đơn đã nhận; việc đóng bán không tự xóa giá đã chốt hay quyền hoàn tiền của giao dịch hợp lệ.

## Mục tiêu học tập

- Đặc tả cửa sổ `[S, E)`, múi giờ cấu hình và kết quả tại đúng mốc bắt đầu/kết thúc.
- Phân biệt cửa sổ bán, cửa sổ ưu đãi, hạn giữ chỗ/thanh toán và thời gian hậu mãi.
- Tính giá phải trả và lượng giữ theo từng dòng khi giỏ có nhiều lịch nhưng dùng chung một thời điểm xét.
- Kiểm chứng việc đổi múi giờ hoặc sửa phiên bản lịch không làm dịch mốc ngoài ý định.
- Xử lý yêu cầu gửi lại, cạnh tranh sản phẩm cuối, thanh toán sát hạn và hoàn một phần theo giao dịch gốc.
- Viết tiêu chí nghiệm thu kiểm tra đồng thời đơn, dòng hàng, tiền và tồn tại các ranh giới thời gian.

## 1. Bối cảnh và phạm vi quyết định

Một sản phẩm có nút **Mua ngay** không đồng nghĩa sản phẩm đó vẫn được phép đưa vào đơn ở thời điểm máy chủ xử lý yêu cầu. Cửa sổ mở bán có thể vừa kết thúc; giỏ hàng có nhiều dòng thuộc những lịch khác nhau; hoặc khách đang nhìn giờ theo một múi giờ khác với nơi tổ chức chương trình.

Bài học này tập trung vào cách xác định **khi nào một dòng hàng được phép bán**, không trình bày lại phương pháp thu thập yêu cầu BA nói chung.
> Tất cả sản phẩm, số tiền, lịch và chính sách trong bài là **giả định phục vụ học tập**. Chúng không phải chính sách mặc định của mọi nền tảng hay quy định pháp luật.

## 2. Bốn loại thời gian không được gộp làm một

| Loại thời gian | Câu hỏi nghiệp vụ | Ví dụ | Không được suy diễn |
|---|---|---|---|
| Cửa sổ mở bán | Có được nhận yêu cầu mua mới cho dòng hàng này không? | Sản phẩm A bán từ 09:00 đến trước 09:10 | Đến 09:10 phải hủy mọi đơn đã được nhận |
| Cửa sổ ưu đãi | Khi xác lập giá, dòng hàng có quyền dùng ưu đãi không? | Giảm giá từ 09:02 đến trước 09:08 | Hết ưu đãi tức là sản phẩm ngừng bán |
| Hạn giữ chỗ/thanh toán | Đơn đã được nhận còn quyền giữ tồn và chốt thanh toán đến khi nào? | Năm phút kể từ khi tạo đơn giữ chỗ | Khách mở trang sớm thì được giữ tồn |
| Thời gian hậu mãi | Đơn/dòng hàng đã mua có đủ điều kiện hủy, trả, hoàn không? | Xét theo chính sách hậu mãi của giao dịch | Đóng cửa sổ bán thì mất quyền trả hàng |

Cần xác định các mốc này độc lập rồi nêu quan hệ giữa chúng. Một lựa chọn hợp lệ là cho phép đơn nhận trước giờ đóng bán thanh toán tiếp trong hạn giữ chỗ. Lựa chọn khác là buộc hạn giữ chỗ không vượt giờ đóng bán. Không thể vừa dùng lựa chọn thứ nhất trong giao diện, vừa dùng lựa chọn thứ hai để hủy đơn ở tác vụ nền.

**Quyết định dùng xuyên suốt ví dụ:** đơn được chấp nhận khi còn trong cửa sổ bán sẽ giữ tồn và giá trong năm phút kể từ thời điểm chấp nhận, dù cửa sổ bán hoặc ưu đãi kết thúc trước đó. Hạn này không tự gia hạn khi khách tải lại trang hoặc gửi lại yêu cầu.

## 3. Đặc tả cửa sổ bằng khoảng nửa kín

### 3.1. Bao gồm đầu, không bao gồm cuối

Ký hiệu cửa sổ bán là `[S, E)`:

```text
được_bán_theo_lịch(t) = (S <= t) AND (t < E)
```

- Đúng tại `S`: bắt đầu được bán.
- Đúng tại `E`: đã đóng bán.
- `E` phải lớn hơn `S`; không dùng `S = E` để biểu diễn bán cả ngày.
- Nếu cho phép không có ngày kết thúc, cần một giá trị và ý nghĩa rõ ràng, chẳng hạn `end_at = null` nghĩa là không có giới hạn cuối theo lịch này. Không coi trường bỏ trống và lỗi nhập liệu là cùng một nghĩa.

Không đặc tả “đến 09:10” rồi để đội phát triển tự quyết định bao gồm hay không bao gồm phút đó. Cũng không đặt cuối ngày thành `23:59:59` nếu hệ thống xử lý được phần nhỏ hơn giây. Với ngày bán 20/12, nên dùng từ đầu ngày 20/12 đến **trước đầu ngày 21/12** trong múi giờ đã chọn.

### 3.2. Một thời điểm xét, nhiều dòng hàng

Khi chấp nhận giỏ hàng, hệ thống cần dùng một `decision_at` đáng tin cậy cho quyết định nghiệp vụ và một phiên bản lịch nhất quán của từng dòng. Không xét dòng thứ nhất lúc 09:09:59 rồi dòng thứ hai lúc 09:10:01 mà vẫn thông báo cả giỏ được đánh giá tại cùng một thời điểm.

`decision_at` là thời điểm do hệ thống ghi nhận tại điểm kiểm tra cuối để chấp nhận đơn và giữ tồn, **không phải**:

- Giờ trên điện thoại của khách.
- Giờ khách bấm nút hoặc thời điểm trang được mở.
- Thời điểm yêu cầu vào hàng đợi nhưng chưa được xử lý.
- Thời điểm tác vụ bật/tắt nút mua chạy xong.

Hệ thống có thể kiểm tra sơ bộ ở nhiều nơi để phản hồi nhanh, nhưng phải chỉ rõ điểm nào quyết định quyền mua cuối cùng. Nếu việc kiểm tra và ghi nhận giữ tồn không bảo vệ cùng một quyết định, hai khách có thể cùng vượt qua kiểm tra trước giờ đóng rồi cùng nhận sản phẩm cuối.

### 3.3. Điều kiện thời gian chưa đủ để cam kết bán

Đối với một dòng hàng:

```text
được_chấp_nhận = đúng_kênh_và_đối_tượng
                AND còn_trong_cửa_sổ_bán(decision_at)
                AND không_bị_khóa_bán
                AND còn_số_lượng_có_thể_giữ
                AND các_điều_kiện_đặt_hàng_khác_được_đáp_ứng
```

Không cần đưa mọi điều kiện khác vào bài này, nhưng đặc tả thời gian phải bảo đảm nó được xét tại cùng quyết định với giữ tồn và xác lập giá. “Đang trong giờ mở bán” không phải lời bảo đảm còn hàng.

## 4. Múi giờ: giờ người nhập và thời điểm thực sự

### 4.1. Lưu ý định cấu hình và thời điểm đã chuẩn hóa

Người vận hành thường nhập “20/12/2026 lúc 09:00 theo giờ Việt Nam”. Đặc tả cần tách:

| Thành phần | Ý nghĩa | Ví dụ giả định |
|---|---|---|
| Ngày giờ địa phương | Giá trị người vận hành muốn thiết lập | `2026-12-20 09:00:00` |
| Múi giờ của lịch | Quy tắc chuyển đổi và cách hiển thị lịch | `Asia/Ho_Chi_Minh` |
| Độ lệch tại mốc đó | Chênh lệch với UTC tại thời điểm đã xác định | `+07:00` trong ví dụ |
| Thời điểm chuẩn hóa | Một mốc duy nhất để hệ thống so sánh | `2026-12-20T02:00:00Z` |
| Phiên bản lịch | Cấu hình nào đã được duyệt và áp dụng | `SALE-A-v3` |

Các tên trên là mô hình dữ liệu minh họa, không bắt buộc một định dạng cơ sở dữ liệu cụ thể. Nên giữ được ý định ban đầu và các mốc đã quy đổi để giải thích vì sao một đơn được nhận hoặc từ chối. Chỉ lưu chuỗi “09:00” là không đủ.

Không lấy múi giờ của trình duyệt, máy chủ triển khai hay người đang sửa cấu hình làm múi giờ ngầm định của chương trình. Nếu giao diện có giá trị mặc định, phải hiện rõ và yêu cầu xác nhận trong bản xem trước.

### 4.2. Đổi múi giờ có thể mang hai ý nghĩa trái ngược

Giả sử lịch ban đầu bắt đầu lúc `09:00 +07:00`, tương ứng `02:00Z`. Người vận hành đổi sang múi giờ có độ lệch `+08:00` ở mốc đó:

- **Giữ nguyên thời điểm thực:** vẫn là `02:00Z`; giờ hiển thị ở múi giờ mới là `10:00`.
- **Giữ nguyên giờ địa phương:** vẫn nhập `09:00` ở múi giờ mới; thời điểm thực chuyển thành `01:00Z`.

Hai lựa chọn làm chương trình mở cách nhau một giờ. Màn hình sửa lịch phải chỉ rõ lựa chọn nào được dùng, hiển thị mốc trước/sau và yêu cầu xác nhận thay đổi. Không âm thầm giữ cả “09:00” và cùng một thời điểm UTC khi chúng không còn tương đương.

### 4.3. Giờ địa phương không tồn tại hoặc xuất hiện hai lần

Một số múi giờ có thay đổi độ lệch theo lịch. Khi đó một giờ địa phương có thể không tồn tại hoặc ứng với hai thời điểm thực khác nhau. Không được mặc định mọi ngày đều có đúng 24 giờ.

Đối với lịch một lần:

1. Với giờ không tồn tại, từ chối lưu và yêu cầu chọn mốc hợp lệ; không tự dời sang giờ khác mà không thông báo.
2. Với giờ trùng, yêu cầu chọn lần xuất hiện hoặc độ lệch cụ thể, rồi xem trước thời điểm chuẩn hóa.
3. Xác nhận cả đầu và cuối sau chuyển đổi vẫn thỏa `S < E`.
4. Sau khi lịch đã được phát hành, dùng các thời điểm đã chốt của phiên bản đó. Nếu cần đổi vì quy tắc múi giờ thay đổi, thực hiện như một thay đổi lịch có kiểm soát, không âm thầm dịch mốc.

Đối với lịch lặp “mỗi ngày 09:00”, phải xác định lặp theo **giờ địa phương của địa điểm** hay lặp theo một khoảng thời gian cố định. Hai cách có thể tạo kết quả khác nhau khi độ lệch thay đổi. Mỗi lần mở bán cần có cửa sổ thực tế xác định được; không cộng cơ học 24 giờ nếu yêu cầu là giữ đúng giờ địa phương.

### 4.4. Hiển thị cho khách ở nơi khác

Trang mua hàng có thể hiển thị giờ theo khách, nhưng phải giữ nguyên thời điểm mở bán. Ví dụ cùng một mốc `02:00Z`, người xem ở độ lệch `+07:00` thấy 09:00 và ở độ lệch `+08:00` thấy 10:00. Không vì hai người cùng thấy nhãn “09:00” mà mở bán riêng cho từng người, trừ khi nghiệp vụ thực sự tổ chức các đợt theo thị trường.

Nếu tổ chức đợt riêng theo thị trường, mỗi đợt cần mã lịch, đối tượng/kênh áp dụng và múi giờ riêng. Đó là nhiều cửa sổ nghiệp vụ, không chỉ là một lựa chọn hiển thị.

## 5. Lịch nào được áp dụng cho một dòng hàng?

Một dòng hàng có thể chịu ràng buộc ở cấp thị trường, kênh bán, sản phẩm hoặc biến thể. Với các lịch được xác định là **đồng thời bắt buộc**, khoảng hợp lệ là giao của chúng:

```text
S_hiệu_lực = max(các_mốc_bắt_đầu_bắt_buộc)
E_hiệu_lực = min(các_mốc_kết_thúc_bắt_buộc)
```

Nếu `S_hiệu_lực >= E_hiệu_lực`, không có thời gian nào được bán. Cấu hình nên cảnh báo xung đột thay vì chờ khách phát hiện khi đặt hàng.

Ví dụ: kênh web mở từ 08:00–10:00, sản phẩm mở từ 09:00–09:10 thì sản phẩm chỉ bán trên kênh này trong `[09:00, 09:10)`. Nếu một lịch khác là **ngoại lệ thay thế**, phải nêu thứ tự ưu tiên và phạm vi thay thế. Không mặc định lấy giao cho mọi loại lịch, cũng không mặc định lịch mới nhất thắng.

**Ưu đãi không tự thu hẹp cửa sổ bán.** Sản phẩm vẫn có thể bán giá thường sau khi ưu đãi kết thúc. Chỉ dùng giao giữa hai cửa sổ nếu yêu cầu thực sự là “chỉ bán sản phẩm trong khung ưu đãi”.

| Tình huống | Quyết định cần có |
|---|---|
| Biến thể A mở trước biến thể B | Kiểm tra đúng biến thể trong từng dòng, không chỉ sản phẩm cha |
| Giỏ chứa hai lịch khác nhau | Nêu nhận cả giỏ hay cho khách chủ động tách đơn |
| Tắt bán khẩn cấp | Nêu có chặn yêu cầu mới ngay không và xử lý đơn giữ chỗ cũ ra sao |
| Lịch lặp chồng nhau | Nêu gộp cửa sổ hay chọn lịch ưu tiên; tránh tạo hai quyền mua độc lập |
| Một lịch bị sửa đúng lúc đặt hàng | Quyết định dùng một phiên bản nhất quán; ghi lại phiên bản đã áp dụng |

Trong ví dụ của bài, checkout theo nguyên tắc **nhận toàn bộ hoặc không nhận giỏ**. Nếu một dòng hết giờ bán, hệ thống trả lỗi ở dòng đó và chưa giữ tồn, chưa thu tiền cho dòng nào. Khách có thể sửa giỏ rồi xác nhận lại; không âm thầm bỏ dòng lỗi để thu tiền phần còn lại.

## 6. Luồng từ xem sản phẩm đến đơn được nhận

```mermaid
flowchart TD
    A["Khách xem lịch và giỏ hàng"] --> B["Gửi yêu cầu checkout có mã yêu cầu"]
    B --> C{"Đã có kết quả cho cùng mã và nội dung?"}
    C -->|Có| D["Trả lại đơn và quyết định đã lưu"]
    C -->|Chưa| E["Xác định thời điểm xét và phiên bản lịch"]
    E --> F{"Tất cả dòng còn được bán?"}
    F -->|Không| G["Trả lý do theo dòng, không nhận giỏ"]
    F -->|Có| H["Xác lập giá và quyền dùng ưu đãi"]
    H --> I{"Giữ được đủ tồn cho mọi dòng?"}
    I -->|Không| G
    I -->|Có| J["Ghi nhận đơn, giá đã chốt và hạn giữ"]
    J --> K{"Thanh toán được chấp nhận trước hạn?"}
    K -->|Có| L["Chuyển đơn sang đã thanh toán"]
    K -->|Không| M["Hết hạn và giải phóng tồn theo chính sách"]
```

Sơ đồ biểu diễn thứ tự **nghiệp vụ**, không quy định phải có bao nhiêu dịch vụ. Từ kiểm tra cuối đến ghi nhận đơn/giữ tồn cần bảo đảm không có kết quả bán vượt tồn hoặc nhận theo lịch đã bị thay thế mà không phát hiện. Nếu không thể hoàn tất toàn bộ quyết định, phải hoàn tác các giữ chỗ tạm, không để giỏ thất bại vẫn chiếm tồn.

Nút mua, đồng hồ đếm ngược, bộ nhớ đệm và tác vụ đóng bán giúp trải nghiệm tốt hơn nhưng không phải nguồn quyết định cuối. Nếu tác vụ đóng bán chậm mười giây, yêu cầu có `decision_at >= E` vẫn phải bị từ chối.

### Dữ liệu tối thiểu để giải thích kết quả

- Mã yêu cầu, mã đơn nếu được nhận, kênh và thị trường áp dụng.
- `decision_at` cùng độ chính xác thời gian được hệ thống cam kết.
- Mã dòng/biến thể, số lượng yêu cầu và số lượng giữ thành công.
- Mã/phiên bản lịch, thời điểm đầu/cuối đã áp dụng và múi giờ cấu hình.
- Giá gốc, ưu đãi đủ điều kiện, giá đã chốt và hạn hiệu lực của quyền giữ giá.
- Hạn giữ tồn; trạng thái đơn; lý do từ chối hoặc hết hạn.

Đừng chỉ ghi “ngoài giờ”. Cần phân biệt `NOT_STARTED`, `SALE_ENDED`, `SALE_DISABLED`, `SCHEDULE_CHANGED`, `OUT_OF_STOCK` và `RESERVATION_EXPIRED` hoặc các mã tương đương đã thống nhất. Khách cần thông báo dễ hiểu; vận hành cần dữ liệu đủ đối chiếu mà không dựa vào ảnh chụp đồng hồ của khách.

## 7. Ví dụ hoàn chỉnh: đợt bán mười phút

### 7.1. Bộ dữ kiện

Cửa hàng giả định tổ chức một đợt trên kênh web, múi giờ `Asia/Ho_Chi_Minh`. Các mốc dưới đây dùng độ lệch `+07:00` và ngày `20/12/2026`:

| Tham số | Sản phẩm A: bình giữ nhiệt | Sản phẩm B: túi đựng |
|---|---|---|
| Cửa sổ bán | `[09:00:00, 09:10:00)` | `[09:00:00, 09:05:00)` |
| Cửa sổ giảm giá | `[09:02:00, 09:08:00)` | Không có |
| Đơn giá thường | 300.000 đồng | 100.000 đồng |
| Đơn giá khi đủ ưu đãi | 270.000 đồng | 100.000 đồng |
| Chính sách giữ tồn/giá | Năm phút từ lúc nhận đơn | Năm phút từ lúc nhận đơn |

Giả định không có phí vận chuyển, thuế cộng thêm, mã giảm giỏ hoặc điều kiện khách hàng khác trong phép tính. Tồn được nêu riêng cho từng ca. **Các ca kiểm tra là độc lập, không cộng dồn thay đổi tồn và tiền giữa các ca.**

Đầu bán A quy đổi thành `2026-12-20T02:00:00Z`; cuối bán A là `2026-12-20T02:10:00Z`. Cửa sổ ưu đãi A là `[02:02:00Z, 02:08:00Z)` cùng ngày.

### 7.2. Bảng ranh giới giá và quyền mua

Giả sử còn tồn và các điều kiện khác đều đạt:

| Thời điểm xét, giờ +07:00 | A được bán? | Giá A nếu tạo đơn mới | B được bán? |
|---|---|---|---|
| 08:59:59.999 | Không | Không chốt giá | Không |
| 09:00:00.000 | Có | 300.000 đồng | Có |
| 09:02:00.000 | Có | 270.000 đồng | Có |
| 09:05:00.000 | Có | 270.000 đồng | Không |
| 09:07:59.900 | Có | 270.000 đồng | Không |
| 09:08:00.000 | Có | 300.000 đồng | Không |
| 09:10:00.000 | Không | Không chốt giá mới | Không |

Các giá trị phần nghìn giây dùng để kiểm thử hợp đồng thời gian có độ chính xác tương ứng. Nếu nền tảng chỉ cam kết độ chính xác khác, phải xác định ranh giới theo độ chính xác đó; không cho thành phần này làm tròn lên, thành phần khác cắt xuống.

### 7.3. Giỏ hai dòng và thời điểm xét chung

Giỏ `C-01` gồm hai A và một B:

- Xét lúc 09:04:59.900, tồn đủ: tiền A là `2 × 270.000 = 540.000` đồng, tiền B là `100.000` đồng; tổng phải trả `640.000` đồng. Giữ hai A và một B; hạn giữ là 09:09:59.900.
- Xét đúng 09:05:00.000: B đã đóng bán. Với chính sách nhận toàn bộ giỏ, không tạo đơn và không giữ hai A. Khách nhận lỗi ở dòng B và có thể bỏ B để gửi một yêu cầu mới.
- Không dùng thời điểm thêm B vào giỏ lúc 09:03 để giữ quyền mua đến 09:06. Giỏ hàng chưa phải đơn giữ chỗ.

### 7.4. Đơn được nhận trước giờ hết ưu đãi và đóng bán

Giỏ `C-02` chỉ có hai A, tồn ban đầu trong ca này là bốn A. Hệ thống nhận đơn `O-02` lúc 09:07:59.900:

```text
Giá thường của dòng:       2 × 300.000 = 600.000 đồng
Giảm giá của dòng:         2 ×  30.000 =  60.000 đồng
Giá đã chốt của dòng:      2 × 270.000 = 540.000 đồng
Số lượng giữ:             2
Tồn khả dụng còn lại:      4 - 2 = 2
Hạn giữ tồn và giá:        09:12:59.900 +07:00
```

Khách thanh toán được hệ thống chấp nhận lúc 09:11:00: đơn vẫn có giá 540.000 đồng và dùng hai A đã giữ. Không mở bán lại cho người khác chỉ vì lịch A đã kết thúc lúc 09:10. Ngược lại, một **đơn mới** đến lúc 09:11 phải bị từ chối vì đã hết cửa sổ bán.

Nếu khách chỉ thêm hai A vào giỏ lúc 09:07:59 nhưng hệ thống nhận checkout lúc 09:08:00.050, giá hiện tại là 600.000 đồng. Giao diện phải hiển thị thay đổi và nhận xác nhận giá theo hợp đồng checkout trước khi thu tiền; không tự thu 600.000 đồng dựa trên thao tác từng xác nhận 540.000 đồng. Không gọi đó là “lỗi thanh toán” khi thực chất quyền dùng ưu đãi đã thay đổi trước lúc chốt đơn.

### 7.5. Sản phẩm mẫu đầu-cuối: hồ sơ quyết định O-02

Bộ đầu ra dưới đây hoàn thiện ca C-02 thành một hồ sơ có thể dùng để nghiệm thu. Dùng đúng dữ kiện mục 7.1: hai A, tồn ban đầu bốn A, không có phí hoặc giảm giá toàn giỏ; mã yêu cầu là `R-O02`, lịch bán `SALE-A-v3`, lịch ưu đãi `PROMO-A-v1`. Các bước là diễn tiến của cùng đơn, không phải ba lần giữ tồn độc lập.

| Bước | Đầu ra cần ghi nhận và kiểm chứng |
|---|---|
| Nhận checkout | `R-O02` tạo đúng một `O-02`; `decision_at = 2026-12-20T02:07:59.900Z`, tức 09:07:59.900 +07:00 |
| Xét dòng A | `SALE-A-v3` có cửa sổ `[02:00Z, 02:10Z)` và `PROMO-A-v1` có cửa sổ `[02:02Z, 02:08Z)` trong ngày 20/12/2026; cả hai đều đạt |
| Chốt giá | Số lượng 2; giá gốc 600.000 đồng; giảm 60.000 đồng; thực trả 540.000 đồng; phân bổ 270.000 đồng mỗi A |
| Giữ tồn | Giữ 2 A, tồn khả dụng còn 2; đơn ở trạng thái đang giữ; `reservation_expires_at = 2026-12-20T02:12:59.900Z` |
| Lấy lại kết quả | Gửi lại `R-O02` cùng nội dung lúc 02:10:01Z trả O-02 và hạn cũ; số lượng giữ vẫn 2, không phải 4 |
| Thanh toán | Hệ thống chấp nhận lúc 02:11:00Z, chuyển đơn sang đã thanh toán với 540.000 đồng; chuyển quyền giữ thành lượng phục vụ đơn, không trừ thêm 2 A khỏi tồn khả dụng |
| Giao và trả | Giao đủ 2 A; sau đó chấp nhận trả 1 A theo chính sách hậu mãi của ca; hoàn 270.000 đồng, khách còn giữ 1 A trị giá 270.000 đồng |
| Kết thúc hậu mãi | Lưu lần hoàn gắn với dòng A và giao dịch gốc; nếu hàng trả được nhập tồn thì vẫn không nhận đơn mua mới ngoài lịch bán |

**Vì sao thiết kế như vậy?**

1. **Lưu thời điểm chuẩn hóa cùng múi giờ và phiên bản:** quyết định O-02 vẫn giải thích được khi người vận hành đổi cách hiển thị hoặc sửa lịch về sau; chỉ lưu nhãn 09:07 là thiếu ngày, độ lệch và căn cứ lịch.
2. **Tách quyền nhận đơn và quyền giữ giá/tồn:** checkout đã hợp lệ trước khi hết ưu đãi nên thanh toán 09:11 vẫn dùng 540.000 đồng. Chính sách năm phút là lựa chọn đã công bố của ca này, không phải hệ quả tự động của chuẩn thời gian.
3. **Khóa kết quả theo yêu cầu và theo dòng:** gửi lại không sinh lần giữ mới; giá thực trả phân bổ theo dòng là căn cứ trả một phần, không lấy giá trên trang sau khi chương trình kết thúc.
4. **Một chuyển trạng thái nhất quán:** thanh toán hợp lệ tiêu thụ quyền giữ đã có, còn hết hạn giải phóng quyền giữ. Hai đường không được cùng áp dụng cho một số lượng.

**Nhánh ngoại lệ:** nếu quyết định thanh toán chỉ được xét đúng 02:12:59.900Z thì đơn không còn đủ điều kiện thanh toán theo chính sách này. Không tự giữ lại hàng sau khi đã giải phóng; nếu bên thanh toán đã thu tiền, ghi chênh lệch để đối soát theo mục 9.1. Đây là ngoại lệ của đơn cũ, không phải lý do mở một đơn mới sau 02:10Z.

## 8. Gửi lại yêu cầu và tranh mua sản phẩm cuối

### 8.1. Gửi lại không phải một lần mua mới

Giả sử `O-02` đã được ghi nhận nhưng phản hồi mạng bị mất. Khách gửi lại cùng mã yêu cầu và cùng nội dung lúc 09:10:01:

- Trả lại `O-02`, giá 540.000 đồng và hạn giữ ban đầu 09:12:59.900.
- Không kiểm tra lịch như một đơn mới rồi báo “hết giờ bán” cho chính đơn đã được nhận.
- Không giữ thêm hai A, tạo mã đơn khác hoặc kéo dài hạn giữ thêm năm phút.
- Nếu cùng mã nhưng nội dung khác, trả xung đột; không âm thầm thay giỏ gắn với quyết định cũ.

Việc lấy lại kết quả không khôi phục đơn đã hết hạn. Nếu gửi lại sau hạn, hệ thống vẫn trả đúng đơn cũ cùng trạng thái hiện tại của nó. Hợp đồng xử lý các lần thử chưa từng tạo đơn thành công cần được nêu riêng; không suy ra rằng mọi yêu cầu thất bại đều đã giữ được quyền mua.

### 8.2. Hai người cùng mua A cuối cùng

Trong một ca độc lập, còn một A. Hai khách cùng có yêu cầu hợp lệ về thời gian lúc 09:09:59.900, mỗi người mua một A:

- Chỉ một quyết định được ghi nhận giữ một A; người đó trả giá thường 300.000 đồng vì ưu đãi đã kết thúc.
- Người còn lại nhận kết quả hết tồn, không bị thu tiền và không có giữ chỗ dư.
- Nếu cả hai chỉ bấm nút trước 09:10 nhưng một yêu cầu đến điểm quyết định sau 09:10, yêu cầu đó không có quyền mua chỉ dựa trên thời điểm bấm nút.
- Sau khi người giữ thành công hết hạn, tồn có thể được giải phóng. Vì lịch đã kết thúc, giải phóng tồn **không tự mở bán lại** cho một yêu cầu mới.

Đây là hai ràng buộc độc lập: không nhận ngoài cửa sổ và không giữ vượt tồn. Đạt một ràng buộc không thay thế được ràng buộc còn lại.

## 9. Thanh toán, vận chuyển và trả hàng sau giờ đóng bán

### 9.1. Hạn giữ cũng cần ranh giới rõ ràng

Trong chính sách giả định, chấp nhận chuyển từ đang giữ chỗ sang đã thanh toán khi `payment_decision_at < reservation_expires_at`. Đúng tại hạn là hết hạn. Thanh toán thành công và tác vụ hết hạn cạnh tranh nhau phải dẫn đến một trạng thái cuối nhất quán, không vừa giao hàng vừa hoàn tồn cho cùng số lượng.

Nếu nhà cung cấp báo đã thu tiền nhưng thông tin đến sau khi hệ thống đã giải phóng giữ chỗ, không tự tái kích hoạt đơn hoặc lấy tồn của đơn khác. Chuyển sang xử lý chênh lệch thanh toán theo quy trình đối soát đã định; ghi nhận mốc phát sinh, mốc nhận thông báo và trạng thái tồn. Cần một chính sách riêng nếu doanh nghiệp muốn công nhận thời điểm thanh toán do nhà cung cấp xác nhận thay cho thời điểm hệ thống chấp nhận. Không lẫn hai nguồn thời gian trong cùng quy tắc.

### 9.2. Giao hàng không tạo lại quyền mở bán

Đơn đã thanh toán hợp lệ có thể được đóng gói và giao sau 09:10. Giờ đóng bán không phải hạn xuất kho hoặc hạn giao hàng, trừ khi yêu cầu đã quy định rõ. Nếu quá trình giao làm phát sinh hủy, thất lạc hoặc trả hàng, xử lý trên trạng thái và quyền lợi của đơn cũ, không kiểm tra lại cửa sổ bán như một lần mua mới.

### 9.3. Trả một phần giữ nguyên căn cứ giá của giao dịch

Tiếp tục `O-02`: khách đã thanh toán 540.000 đồng, nhận hai A và được chấp nhận trả một A theo chính sách hậu mãi giả định. Không có phí hay khoản giảm giá khác phải phân bổ lại:

```text
Giá thực trả phân bổ cho mỗi A: 540.000 / 2 = 270.000 đồng
Số lượng trả được chấp nhận:    1
Tiền hoàn cho lần trả này:      270.000 đồng
Giá trị còn giữ lại:            270.000 đồng
```

Không hoàn 300.000 đồng theo giá thường sau chương trình, cũng không từ chối hoàn vì cửa sổ bán đã đóng. Tổng số lượng hoàn không vượt số đã mua đủ điều kiện; tổng tiền hoàn không vượt phần thực trả tương ứng. Việc A có được nhập lại tồn bán hay phải kiểm tra chất lượng là quyết định hậu mãi riêng. Kể cả được nhập lại tồn, A không tự được mở bán ngoài lịch.

Nếu có giảm giá toàn giỏ hoặc phí cần phân bổ, phải lưu phân bổ theo dòng từ giao dịch gốc để xác định khoản hoàn. Bài này không giả định việc trả hàng làm mất ưu đãi còn lại; nếu cửa hàng có quy tắc như vậy, phải đặc tả và công bố riêng, không tự suy diễn từ giờ kết thúc ưu đãi.

## 10. Sửa lịch sau khi đã công bố

Trước khi áp dụng thay đổi, cần tách ba nhóm đối tượng: giỏ chưa chốt, yêu cầu đang xử lý và đơn đã được nhận. Một lựa chọn nhất quán cho ví dụ là:

| Nhóm | Cách xử lý khi phiên bản lịch mới có hiệu lực |
|---|---|
| Giỏ chưa checkout | Chưa giữ quyền mua; dùng lịch mới tại quyết định tiếp theo và báo thay đổi |
| Yêu cầu đang xử lý nhưng chưa được nhận | Không coi lần kiểm tra sơ bộ là cam kết; kiểm tra cuối theo phiên bản có hiệu lực |
| Đơn đã được nhận, còn hạn | Giữ điều kiện đã chốt; không hủy chỉ vì lịch mới rút ngắn |
| Đơn hết hạn/hủy | Không khôi phục bằng thao tác tải lại; nếu mua lại thì là yêu cầu mới theo lịch hiện tại |

Với khóa bán khẩn cấp, có thể cần chính sách khác cho các đơn đã nhận. Khi đó phải xác định rõ ai được khóa, có ảnh hưởng đơn đã trả tiền không, cách thông báo và xử lý tiền/tồn. Không biến thao tác “đóng nút mua” thành một lệnh hủy tất cả đơn không được phê duyệt.

Bản xem trước thay đổi nên thể hiện giờ địa phương, múi giờ, thời điểm chuẩn hóa, phiên bản cũ/mới và phạm vi tác động. Lịch rút ngắn vào quá khứ cần cảnh báo; không cho người vận hành tưởng đang thay một nhãn hiển thị trong khi thực tế làm mất quyền checkout của khách.

## 11. Tiêu chí nghiệm thu trọng tâm

Các tình huống dùng bộ dữ kiện ở mục 7; trừ nơi nêu khác, tồn đủ và mọi điều kiện ngoài thời gian đều đạt.

| Mã | Given | When | Then |
|---|---|---|---|
| AC-01 | A có cửa sổ `[09:00, 09:10)` | Xét lần lượt tại 08:59:59.999, 09:00:00.000 và 09:10:00.000 | Lần lượt từ chối chưa mở, nhận theo giá thường và từ chối đã đóng; không giữ tồn cho hai lần bị từ chối |
| AC-02 | Hai khách xem cùng đợt từ hai múi giờ | Cùng một yêu cầu hợp lệ được xét tại cùng thời điểm chuẩn hóa | Quyền mua giống nhau; giờ hiển thị có thể khác nhưng không dịch lịch theo trình duyệt |
| AC-03 | Người vận hành đổi múi giờ lịch | Chọn giữ thời điểm thực rồi xem trước | Mốc chuẩn hóa không đổi; giờ địa phương thay tương ứng; chưa áp dụng nếu chưa xác nhận |
| AC-04 | Giỏ có hai A và một B, checkout toàn bộ | Xét đúng 09:05:00.000 | Báo B hết giờ; không có đơn được nhận, giữ tồn hay khoản thu cho phần A |
| AC-05 | Hai A được nhận lúc 09:07:59.900 | Thanh toán được chấp nhận lúc 09:11:00 | Giữ tổng 540.000 đồng và hai A; đóng bán lúc 09:10 không hủy đơn còn hạn |
| AC-06 | Giá giỏ hiển thị 540.000 đồng nhưng chưa có đơn | Yêu cầu được xét lúc 09:08:00.050 | Giá mới là 600.000 đồng; yêu cầu xác nhận thay đổi trước khi thu, không tiếp tục coi là giá đã chốt |
| AC-07 | O-02 đã tạo, phản hồi mạng bị mất | Gửi lại cùng mã/nội dung lúc 09:10:01 | Trả O-02 và hạn giữ cũ; không tạo đơn, giữ tồn hay gia hạn lần hai |
| AC-08 | Chỉ còn một A, hai khách cạnh tranh trong giờ | Hai yêu cầu mỗi yêu cầu một A được quyết định | Tối đa một đơn giữ được một A; yêu cầu thua không bị thu tiền; tổng giữ không vượt một |
| AC-09 | Đơn còn đang giữ, hạn 09:12:59.900 | Xét thanh toán đúng 09:12:59.900 | Không chuyển sang đã thanh toán theo chính sách này; xử lý hết hạn nhất quán, không vừa hoàn tồn vừa thực hiện đơn |
| AC-10 | O-02 đã giao hai A và cho phép trả một A | Trả được chấp nhận sau giờ đóng bán | Hoàn 270.000 đồng theo giá giao dịch; không tính lại theo giá 300.000 đồng và không tự mở bán lại hàng trả |

Bổ sung kiểm thử cấu hình cho `E <= S`, thiếu múi giờ, giờ địa phương không tồn tại hoặc trùng, lịch bắt buộc không có giao và tác vụ đóng bán chạy chậm. Kết quả cần kiểm tra ở **đơn, từng dòng, tiền và tồn**, không chỉ nhãn nút trên trang.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Chỉ ghi “bán đến 09:10” | Mỗi thành phần hiểu khác ranh giới | Dùng `[S, E)` và ví dụ đúng tại mốc |
| So sánh giờ trình duyệt | Đổi đồng hồ có thể làm thông báo sai | Quyền mua theo thời gian quyết định của hệ thống |
| Hết ưu đãi đồng nghĩa hết bán | Từ chối đơn lẽ ra mua được giá thường | Tách kiểm tra bán và xác lập giá |
| Thêm vào giỏ được coi là giữ chỗ | Khách tưởng đã có giá/tồn nhưng hệ thống chưa giữ | Nêu rõ điểm chốt đơn và hạn giữ |
| Tác vụ đóng bán là hàng rào duy nhất | Tác vụ chậm khiến nhận đơn quá giờ | Kiểm tra cuối bằng mốc thời gian, độc lập giao diện |
| Gửi lại làm mới hạn giữ | Khách giữ tồn vô hạn hoặc tạo đơn trùng | Dùng lại quyết định gốc và hạn gốc |
| Giải phóng hàng sau đóng bán thì bán lại ngay | Nhận đơn mới ngoài lịch | Xét cả tồn và cửa sổ đối với lần mua mới |
| Đổi múi giờ không xem trước | Mở sớm hoặc muộn ngoài ý định | Chọn giữ thời điểm thực hay giờ địa phương |
| Hoàn theo giá hiện tại | Hoàn sai tiền của giao dịch | Căn cứ số lượng và giá thực trả phân bổ theo dòng |

## Bài thực hành

Các bài độc lập; mọi mốc trong từng bài dùng cùng ngày được nêu. Không chuyển tồn hoặc tiền từ bài này sang bài khác.

### Bài 1: Đổi múi giờ và ý định thực sự

**Dữ kiện:** Lịch bắt đầu `2026-12-20 09:00 +07:00`, tức `2026-12-20T02:00:00Z`. Người vận hành muốn giữ nguyên thời điểm thực nhưng xem lịch ở múi giờ có độ lệch `+08:00` tại ngày đó.

**Đầu ra:** Ghi giờ hiển thị mới, thời điểm UTC sau sửa, và mức dịch mốc nếu hệ thống nhầm sang giữ nguyên 09:00 địa phương. Nêu một kiểm tra cần có trước khi áp dụng cấu hình.

<details>
<summary>Đáp án Bài 1</summary>

Giữ `2026-12-20T02:00:00Z` và hiển thị 10:00 tại độ lệch `+08:00`. Nếu giữ 09:00 ở độ lệch mới, thời điểm thực thành 01:00Z, sớm hơn ý định một giờ. Màn hình phải cho chọn giữ thời điểm thực hay giờ địa phương, rồi xem trước cả giờ địa phương, độ lệch và UTC trước khi xác nhận; không đổi âm thầm.

</details>

### Bài 2: Hai cửa sổ và một giỏ hỗn hợp

**Dữ kiện:** Ngày 20/12/2026, độ lệch +07:00: A bán trong `[09:00, 09:10)`, giá ưu đãi 270.000 đồng trong `[09:02, 09:08)`, giá thường 300.000 đồng; B bán trong `[09:00, 09:05)`, giá 100.000 đồng. Giỏ có một A và một B; tồn đều đủ, không có phí hay giảm khác. Checkout nhận toàn bộ hoặc không nhận, lấy thời điểm hệ thống quyết định làm căn cứ. Khách thêm B lúc 09:04 nhưng yêu cầu được xét đúng 09:05:00.000, chưa có đơn hay giữ chỗ trước đó.

**Đầu ra:** Xác định quyền mua từng dòng, kết quả toàn giỏ, tiền được thu, lượng tồn được giữ và cách để khách tiếp tục mà không tự đổi nội dung đơn.

<details>
<summary>Đáp án Bài 2</summary>

B đã đóng bán vì điểm cuối không được bao gồm. A vẫn được bán giá 270.000 đồng nhưng checkout toàn bộ thất bại: không thu tiền và không giữ tồn cho cả hai dòng. Báo B hết giờ, cho khách sửa giỏ rồi xác nhận lại. Nếu yêu cầu mới chỉ còn một A được xét trước 09:08 và còn tồn, có thể nhận giá 270.000 đồng; tại hoặc sau 09:08 nhưng trước 09:10 thì cần xác nhận giá thường 300.000 đồng. Thêm B vào giỏ lúc 09:04 không tạo quyền giữ chỗ.

</details>

### Bài 3: Gửi lại, quá hạn và hoàn một phần

**Dữ kiện:** Ngày 20/12/2026, độ lệch +07:00: A bán trong `[09:00, 09:10)`, giá thường 300.000 đồng và giá ưu đãi 270.000 đồng trong `[09:02, 09:08)`. O-02 đã được nhận lúc 09:07:59.900, chốt hai A với 540.000 đồng, giữ hai A đến 09:12:59.900. Không có phí hay giảm giá khác; mỗi A được phân bổ thực trả 270.000 đồng. Đơn đã nhận được giữ nguyên giá dù hết giờ bán; chỉ chấp nhận thanh toán khi thời điểm hệ thống quyết định nhỏ hơn hạn giữ. Cùng mã yêu cầu và cùng nội dung trả về đơn cũ, không tạo đơn mới.

**Đầu ra:** Lập bảng kết quả cho ba nhánh độc lập: (a) gửi lại cùng yêu cầu lúc 09:10:01; (b) hệ thống xét thanh toán đúng 09:12:59.900, giả sử bên thanh toán đã thu tiền; (c) đơn đã thanh toán hợp lệ, giao đủ và chấp nhận trả một A. Nêu mã đơn/quyền giữ, xử lý tiền và số lượng tương ứng. Không cộng dồn ba nhánh.

<details>
<summary>Đáp án Bài 3</summary>

| Nhánh | Kết quả và lý do |
|---|---|
| (a) Gửi lại | Trả O-02, giá 540.000 đồng và hạn 09:12:59.900; tổng giữ vẫn hai A, không gia hạn. Quyết định cũ đã tồn tại nên không xét đây là lần mua mới sau đóng bán. |
| (b) Đúng hạn | Không chuyển sang đã thanh toán theo hợp đồng `t < hạn`; xử lý hết hạn và giải phóng quyền giữ một lần. Khoản tiền bên ngoài đã thu phải vào đối soát chênh lệch; không tự tái giữ hai A hay giao hàng khi không còn quyền tồn. |
| (c) Trả một A | Hoàn 270.000 đồng; khách giữ lại một A có giá trị thực trả 270.000 đồng. Căn cứ giao dịch gốc và lượng trả đủ điều kiện, không dùng giá hiện tại 300.000 đồng. Hàng trả có nhập tồn hay không còn phụ thuộc kiểm tra hậu mãi, không tự mở bán lại ngoài lịch. |

</details>

### Bài 4: Thiết kế nghiệm thu cho lịch thay đổi và sản phẩm cuối

**Dữ kiện:** Ngày 21/12/2026, tất cả giờ địa phương dưới đây có độ lệch +07:00. Kênh web bắt buộc mở `[10:00, 10:15)`. Lịch C-v1 mở `[10:03, 10:10)`; D-v1 mở `[10:00, 10:12)`. Các lịch kênh và sản phẩm cùng bắt buộc. C có giá thường 200.000 đồng, giá ưu đãi 180.000 đồng trong `[10:03, 10:08)`; D có giá 80.000 đồng. Không có phí hoặc giảm khác. Tồn khả dụng ban đầu: C một, D năm. Hai khách mỗi người checkout một C và một D; cả hai quyết định lúc 10:07:59.900, cùng đủ điều kiện khác. Checkout toàn bộ; chỉ một yêu cầu có thể giữ C cuối; người thua không được giữ riêng D. Giá/tồn được giữ năm phút kể từ khi nhận; thanh toán phải được chấp nhận trước hạn và không bị rút ngắn bởi sửa lịch. C-v2 có hiệu lực lúc 10:07:59.950, rút cuối bán C thành 10:07:59.950; không hủy đơn đã nhận. Yêu cầu gửi lại cùng mã/nội dung không tạo giữ mới.

**Đầu ra:** Xác định cửa sổ hiệu lực ban đầu cho C/D và các mốc UTC; tính số đơn tối đa được nhận, giá từng dòng/tổng, lượng giữ, tồn khả dụng sau quyết định và hạn giữ của người thắng. Viết bốn tiêu chí Given–When–Then phủ: cạnh tranh tồn, yêu cầu mới sau sửa lịch, thanh toán đơn cũ lúc 10:11 và gửi lại yêu cầu. Nêu dữ liệu cần lưu để phân biệt C-v1/C-v2.

<details>
<summary>Đáp án Bài 4</summary>

- Giao lịch bắt buộc: C có `[10:03, 10:10)` tức `[03:03Z, 03:10Z)`; D có `[10:00, 10:12)` tức `[03:00Z, 03:12Z)` ngày 21/12/2026.
- Tối đa một đơn được nhận tại 10:07:59.900 (03:07:59.900Z). Đơn đó chốt C 180.000 đồng, D 80.000 đồng, tổng 260.000 đồng; giữ C một/D một, còn khả dụng C không/D bốn. Không xác định trước khách nào thắng vì đề không nêu thứ tự ưu tiên; yêu cầu kiểm thử là không vượt tồn.
- Hạn giữ của đơn thắng là 10:12:59.900, tức 03:12:59.900Z. Nó vượt giờ đóng C và D nhưng hợp lệ theo chính sách đã cho; sửa lịch không thay quyền đã chốt.

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-AC1 | Hai giỏ hợp lệ, C còn một và D còn năm | Hai yêu cầu được quyết định tại 10:07:59.900 | Chỉ một đơn giữ C một/D một, tổng 260.000 đồng; người thua không bị thu và không giữ D; tồn còn C không/D bốn |
| BT4-AC2 | C-v2 có hiệu lực từ 10:07:59.950 | Một yêu cầu mới được xét đúng 10:08 | C đã đóng; không nhận toàn giỏ và không giữ D, dù trang cũ còn nút mua |
| BT4-AC3 | Đơn thắng đã nhận theo C-v1 và còn hạn | Hệ thống chấp nhận thanh toán lúc 10:11 | Chuyển đơn sang đã thanh toán 260.000 đồng bằng lượng đã giữ, không lấy C-v2 để hủy hoặc tính lại giá C |
| BT4-AC4 | Đơn thắng tồn tại, phản hồi mạng bị mất | Cùng mã và nội dung được gửi lại lúc 10:08:01 | Trả đúng đơn, giá 260.000 đồng và hạn 10:12:59.900; không tạo hoặc gia hạn giữ chỗ |

Lưu mã yêu cầu, mã đơn, `decision_at`, phiên bản lịch kênh/C/D và cửa sổ chuẩn hóa đã áp dụng, mã ưu đãi, giá phân bổ từng dòng, số lượng giữ và hạn giữ. Nhờ đó chứng minh đơn cũ được nhận theo C-v1, còn yêu cầu mới bị từ chối theo C-v2, không chỉ dựa vào giờ hiện tại của trang.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một độ lệch như `+07:00` không thay thế hoàn toàn tên múi giờ khi cấu hình một lịch lặp?
2. Khoảng `[S, E)` giúp giải quyết điều gì nếu đợt bán thứ hai bắt đầu đúng lúc đợt thứ nhất kết thúc?
3. Đồng hồ đếm ngược đã về không nhưng đơn còn hạn giữ. Dấu hiệu đó có đủ để hủy đơn không? Vì sao?
4. Vì sao hai dòng trong cùng giỏ cần chung `decision_at` nhưng vẫn cần phiên bản lịch riêng?
5. Nếu giờ địa phương người vận hành nhập có hai cách quy đổi hợp lệ, cần bổ sung quyết định gì trước khi phát hành lịch?
6. Sau khi hàng của đơn hết hạn được giải phóng hoặc hàng trả được nhập lại, điều kiện nào vẫn có thể ngăn nhận đơn mua mới?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Độ lệch chỉ nêu chênh lệch UTC tại một mốc; tên múi giờ gắn với quy tắc theo địa điểm và có thể thay đổi theo ngày. Lịch lặp giữ 09:00 địa phương phải xác định lại các thời điểm thực, không mặc định cộng 24 giờ hay dùng một độ lệch mãi mãi.
2. Đúng tại E, đợt thứ nhất đã đóng; nếu S của đợt thứ hai bằng E thì đợt thứ hai vừa mở. Không có quyền mua chồng lên nhau chỉ vì cả hai đều bao gồm mốc nối, và không cần chế ra phần giây cuối cùng của đợt trước.
3. Không. Đồng hồ thường biểu diễn cửa sổ nhận đơn mới, còn đơn đã nhận có hạn giữ riêng. Phải xét trạng thái và chính sách của đơn; trong ví dụ, đơn còn hạn giữ tiếp tục thanh toán được dù đã đóng bán.
4. Thời điểm chung tránh giỏ bị xét tại hai phía của một ranh giới mà vẫn tuyên bố cùng quyết định. Phiên bản riêng xác định đúng cửa sổ của mỗi biến thể/kênh; cùng một thời điểm không đồng nghĩa mọi dòng dùng cùng lịch hoặc có cùng kết quả.
5. Yêu cầu chọn lần xuất hiện hoặc độ lệch cụ thể, xem trước thời điểm chuẩn hóa và kiểm tra lại S < E. Không tự chọn một nhánh vì hai nhánh có thể làm chương trình mở vào hai thời điểm khác nhau.
6. Cửa sổ bán có thể đã kết thúc, sản phẩm bị khóa hoặc điều kiện kênh/đối tượng không đạt. Tồn có sẵn chỉ là một điều kiện; nhập lại tồn không khôi phục quyền mua hay mở lại lịch tự động.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lịch nêu ngày giờ địa phương, tên múi giờ, thời điểm chuẩn hóa và phiên bản đã duyệt.
- [ ] Đã kiểm tra S < E, nghĩa của không có điểm cuối và kết quả đúng tại S/E theo độ chính xác cam kết.
- [ ] Màn hình đổi múi giờ phân biệt giữ thời điểm thực với giữ giờ địa phương và có bản xem trước.
- [ ] Giờ không tồn tại hoặc trùng được từ chối/yêu cầu chọn rõ; lịch lặp không mặc định mọi ngày dài 24 giờ.
- [ ] Giỏ nhiều dòng có một thời điểm xét, lịch áp dụng riêng từng dòng và chính sách nhận toàn bộ/tách đơn rõ ràng.
- [ ] Quyết định cuối kiểm tra cửa sổ độc lập với nút mua, bộ nhớ đệm và tác vụ đóng bán.
- [ ] Giá, quyền ưu đãi, số lượng giữ và hạn giữ được ghi theo dòng trong cùng quyết định chấp nhận nhất quán.
- [ ] Kiểm thử hai khách mua sản phẩm cuối chỉ giữ thành công tối đa lượng tồn có sẵn; không còn giữ tạm của giỏ thất bại.
- [ ] Gửi lại cùng mã/nội dung trả đúng đơn và hạn gốc; cùng mã khác nội dung có kết quả xung đột rõ ràng.
- [ ] Thanh toán đúng hạn và tranh chấp với hết hạn có một kết quả nhất quán; tiền đến muộn có đường đối soát.
- [ ] Sửa lịch phân biệt giỏ chưa chốt với đơn đã nhận; lịch mới không âm thầm xóa quyền giữ cũ.
- [ ] Trả một phần dùng số lượng đủ điều kiện và giá thực trả phân bổ, không vượt tiền đã trả hoặc tự mở bán lại hàng nhập tồn.

## 12. Điểm cần chốt trong đặc tả

Một lịch mở bán dùng được phải trả lời đủ: **bán cái gì, cho ai, ở đâu, theo múi giờ nào, trong khoảng nào và xét tại thời điểm nào**. Khi nhận đơn, lưu được phiên bản lịch, giá theo từng dòng, lượng giữ và hạn giữ. Khi lịch kết thúc, chặn đúng yêu cầu mua mới nhưng không tự xóa quyền của đơn đã được nhận. Khi có gửi lại, thanh toán đến muộn hoặc trả một phần, xử lý theo giao dịch gốc và chính sách đã nêu, không lấy đồng hồ hiển thị thay cho quyết định nghiệp vụ.

## Tài liệu tham khảo

- [IANA — Time Zone Database](https://www.iana.org/time-zones): Tra cứu nguồn dữ liệu quy tắc múi giờ theo địa điểm, độ lệch UTC và các thay đổi theo thời gian khi thiết kế cấu hình lịch.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/info/rfc3339/): Tham chiếu cách biểu diễn thời điểm có ngày, giờ và độ lệch UTC; RFC này không đặc tả khoảng mở bán hay quy tắc giữ chỗ.
- [W3C — Working with Time and Timezones](https://www.w3.org/TR/timezone/): Tài liệu hướng dẫn đang ở dạng Group Note Draft, dùng để phân biệt giờ địa phương, thời điểm thực và lịch lặp; không coi đây là quy chuẩn bắt buộc hoặc chính sách bán hàng.

Các quy tắc `[S, E)`, giữ giá năm phút, nhận toàn bộ giỏ và hoàn theo phân bổ trong bài là lựa chọn nghiệp vụ giả định đã nêu, không phải yêu cầu do ba nguồn trên áp đặt.
