# Lập bảng sự kiện ghi rõ lúc phát, thuộc tính, đơn vị đếm và ví dụ dữ liệu mong đợi

> **Trọng tâm bài học:** Thiết kế bảng sự kiện như một hợp đồng đo có thể kiểm thử, từ thời điểm phát đến thuộc tính, đơn vị và kết quả đếm mong đợi. **Nguyên tắc cốt lõi:** Mỗi sự kiện chỉ chứng minh điều nguồn phát thực sự quan sát được; không đánh đồng lần nhấn, yêu cầu, quyền nhận, lần cấp trong sổ và xác nhận trên giao diện.

## Mục tiêu học tập

- Chuyển một câu hỏi sản phẩm thành hợp đồng ghi nhận sự kiện có thể kiểm thử.
- Ghi rõ nguồn phát, điều kiện phát, thuộc tính, đơn vị đếm và quy tắc chống đếm lặp.
- Nối hành vi trên giao diện với kết quả nghiệp vụ mà không đánh đồng chúng.
- Chuẩn bị ví dụ dữ liệu đúng, sai và các phép kiểm tra để bàn giao cho kỹ thuật, phân tích dữ liệu và QA.

Một nút được nhấn hai lần không đồng nghĩa với hai người dùng, hai yêu cầu không đồng nghĩa với hai lần được cấp thưởng, và sổ giao dịch đã cộng tiền không đồng nghĩa với người chơi đã nhìn thấy xác nhận. Bảng sự kiện tốt giúp nhóm sản phẩm giữ được những khác biệt đó khi triển khai, kiểm thử và đọc số liệu.

Trong quản lý sản phẩm, biểu mẫu này là cầu nối giữa vấn đề của người dùng, phạm vi PRD, tiêu chí nghiệm thu và chỉ số đánh giá sau ra mắt. Nó giúp trả lời: thay đổi có giải quyết vấn đề không, có gây hại không, và bằng chứng nào đủ để quyết định tiếp tục hoặc dừng? Một danh sách tên sự kiện chưa trả lời được những câu hỏi ấy.

## 1. Bắt đầu từ quyết định, không bắt đầu từ tên sự kiện

Giả sử nhóm muốn biết liệu giao diện mới có giúp người chơi biết rằng họ đã nhận thưởng hay không. Nếu chỉ đo `button_clicked`, nhóm biết có bao nhiêu thao tác được tiếp nhận nhưng chưa biết:

- Thao tác có tới máy chủ không.
- Máy chủ đã cấp thưởng hay chỉ trả lại kết quả cấp thưởng cũ.
- Xác nhận có thực sự xuất hiện trong vùng nhìn thấy của ứng dụng không.
- Người chơi có phải chờ quá lâu hoặc gặp phiên bị văng không.

Mỗi câu hỏi đòi hỏi một loại bằng chứng khác nhau. Trước khi điền biểu mẫu, chốt bốn điều:

| Điều phải chốt | Câu hỏi thực hành | Sản phẩm đầu ra |
|---|---|---|
| Quyết định | Dữ liệu sẽ giúp mở rộng, giữ nguyên hay dừng thay đổi nào? | Một câu quyết định có phạm vi rõ |
| Chỉ số | Tử số, mẫu số, cửa sổ thời gian và ngưỡng là gì? | Công thức chỉ số |
| Đơn vị | Đang đếm tài khoản, phiên, thao tác, yêu cầu hay quyền nhận? | Từ điển đơn vị và khóa |
| Bằng chứng | Hệ thống nào thực sự biết sự việc đã xảy ra? | Nguồn chuẩn cho từng kết luận |

Không thêm mọi sự kiện có thể nghĩ ra. Ưu tiên các sự kiện cần để đánh giá giả thuyết, kiểm tra rủi ro và giải thích chỗ đứt trong hành trình. Hoạt ảnh hoặc bộ lọc chưa nằm trong phạm vi phát hành không nên làm chậm những sự kiện bắt buộc cho luồng nhận thưởng.

## 2. Tình huống xuyên suốt: nhận thưởng Q01

Hành Trình Sao chuẩn bị mùa M01. Người chơi hoàn thành trận; máy chủ đã cấp **100 vàng cho Q01**, nhưng phản hồi bị mất. Giao diện cũ vẫn cho bấm lại khi người chơi chưa biết kết quả. Giao diện mới hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả. **Mỗi tài khoản chỉ được nhận thưởng Q01 một lần trong mùa.**

Bằng chứng đầu vào gồm:

- PV01 và PV02 là phỏng vấn giả lập. Người chơi diễn giải nút còn sáng là chưa nhận được và muốn nhìn thấy số vàng đã cộng trước khi rời màn hình.
- GD01 là sổ giao dịch thử: hai yêu cầu của P01 trỏ cùng quyền Q01, nhưng chỉ có một bút toán cộng 100 vàng.
- DA01 cho biết đối tác giao muộn 10 ngày làm việc. Có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử. Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

PV01/PV02 là bằng chứng về trải nghiệm được người chơi mô tả. GD01 là bằng chứng nghiệp vụ cho ca thử đã nêu. Không suy rộng từ một ca GD01 rằng toàn hệ thống không thể cấp trùng. Cũng không dùng một dòng sự kiện giao diện để khẳng định sổ thưởng đã ghi đúng.

Trong thử nghiệm của tình huống:

- Phân nhóm theo **tài khoản**, dự kiến chia đều 50/50.
- Mỗi tài khoản chỉ có **một phiên đủ điều kiện**.
- Chỉ số chính là tỷ lệ tài khoản nhìn thấy xác nhận trong **60 giây kể từ lúc đủ điều kiện**.
- Mẫu số gồm **mọi tài khoản đã phân nhóm**, không chỉ tài khoản có bản ghi hiển thị.
- Mỗi tài khoản được tính tối đa một lần ở tử số, dù xác nhận được hiển thị lặp.
- Mức cải thiện tối thiểu có giá trị là **2 điểm phần trăm**.
- Dừng mở rộng nếu tỷ lệ phiên bị văng **vượt 1%** hoặc phát hiện cấp trùng. Đây là ngưỡng quy ước của bài tập.

Q01 đã hoàn thành trước khi người chơi chờ xác nhận. **Hoàn thành nhiệm vụ, đủ điều kiện theo hợp đồng đo, ghi sổ và hiển thị xác nhận là những mốc phải phân biệt.** Không lấy lúc nhấn nút, lúc ghi sổ hoặc lúc mở lại ứng dụng để tự đặt lại đồng hồ 60 giây.

Các tên sự kiện, trường dữ liệu, khóa và bản ghi ở phần sau là **thiết kế đề xuất để triển khai/kiểm thử**, không phải mô tả một schema đã tồn tại trong dự án. Các số liệu hai đợt thử là dữ kiện được cung cấp riêng, không phải dữ liệu sinh ra từ schema minh họa này.

## 3. Từ điển đơn vị: mỗi loại khóa trả lời một câu hỏi

| Đơn vị | Khóa đề xuất | Ý nghĩa và quy tắc |
|---|---|---|
| Tài khoản | `account_key` | Mã giả danh ổn định để phân nhóm và đếm người tham gia; không dùng tên, email hoặc số điện thoại |
| Đợt thử | `trial_id` | Phân biệt A và B; dữ liệu thuộc đợt nào giữ trong đợt đó |
| Lần phân nhóm | `assignment_id` | Một bản ghi phân nhóm có thẩm quyền cho mỗi `(trial_id, account_key)`; nhóm không đổi giữa các phiên |
| Phiên ứng dụng | `session_id` | Một phiên theo quy ước bắt đầu/kết thúc đã thống nhất; mở lại có thể tạo phiên mới |
| Phiên đủ điều kiện | `eligible_session_id` | Phiên thuộc mẫu quan sát của tài khoản trong đợt thử; tình huống cho mỗi tài khoản đúng một phiên này |
| Lượt hiển thị màn | `view_id` | Một lượt màn hình xuất hiện; không phải một tài khoản mới |
| Lần nhấn | `interaction_id` | Một thao tác được ứng dụng tiếp nhận; ghi `action_kind=claim` hoặc `lookup`; nút bị vô hiệu hóa không phát thao tác thành công |
| Yêu cầu | `request_id` | Một lượt yêu cầu tới API; bảng này đề xuất cấp mã riêng cho mỗi lượt gửi, kể cả gửi lại |
| Quyền nhận | `entitlement_key` | Đại diện quyền theo `(account_key, season_id, reward_id)`; không đổi khi nhấn lại hoặc đổi phiên |
| Lần cấp trong sổ | `grant_id` | Tham chiếu bút toán cấp thưởng đã cam kết; hai yêu cầu có thể cùng trỏ một `grant_id` |
| Xác nhận hiển thị | `confirmation_id` | Một lần hiển thị xác nhận theo điều kiện quan sát; có thể có nhiều lần cho cùng quyền nhận |
| Bản ghi sự kiện | `event_id` | Dùng loại bản sao vận chuyển của cùng một sự kiện; không thay thế các khóa nghiệp vụ trên |

Với P01 trong M01, quyền Q01 vẫn là **một quyền** dù có hai lần nhấn, hai yêu cầu hoặc hai phiên. `request_id` mới không được tạo ra quyền nhận thưởng mới. Cơ chế chống cấp trùng phải do hệ thống nghiệp vụ bảo đảm theo quyền nhận; bảng sự kiện chỉ giúp quan sát và kiểm chứng.

Nếu SDK thực tế dùng lại mã yêu cầu khi thử lại, hợp đồng triển khai phải bổ sung khóa lượt thử như `attempt_id` hoặc điều chỉnh định nghĩa `request_id` cho nhất quán. Không để hai đội cùng dùng một tên trường nhưng hiểu hai đơn vị khác nhau.

## 4. Mẫu bảng sự kiện dùng lại được

Mỗi dòng biểu mẫu nên có đủ các cột sau. Có thể tách thành hai bảng để dễ đọc, nhưng không được bỏ mất ý nghĩa của cột.

| Trường trong biểu mẫu | Nội dung phải viết |
|---|---|
| Câu hỏi sản phẩm | Sự kiện phục vụ quyết định hay phép kiểm tra nào |
| Tên và phiên bản | Tên nhất quán, chỉ rõ ý nghĩa; phiên bản schema |
| Chủ sở hữu | Vai trò chịu trách nhiệm phát và xác nhận đúng nghĩa |
| Nguồn phát | Ứng dụng, API, sổ giao dịch hay hệ thống báo lỗi |
| Lúc phát | Điều kiện chính xác, trước/sau thao tác nào, phát một lần theo đơn vị nào |
| Không phát khi | Các trường hợp dễ gây hiểu nhầm hoặc đếm thừa |
| Thuộc tính | Tên trường, kiểu, bắt buộc hay có điều kiện, miền giá trị, nguồn lấy |
| Thời gian | Mốc sự việc thực sự xảy ra và mốc tiếp nhận nhật ký; quy tắc đồng hồ |
| Đơn vị và khóa | Đếm cái gì; dùng khóa nào để loại bản sao hoặc nhóm lại |
| Ví dụ mong đợi | Bản ghi minh họa và kết quả đếm sau khi xử lý |
| Kiểm thử | Dữ liệu cần thấy, dữ liệu không được thấy, cách đối chiếu nguồn chuẩn |

**Một dòng chưa đạt:** “`reward_success`: phát khi thành công, có `user_id`.”

**Một dòng rõ hơn:** “`reward_confirmation_visible` phiên bản 1: ứng dụng phát khi xác nhận Q01 dựa trên kết quả máy chủ đã được vẽ trong vùng nhìn thấy lúc ứng dụng ở tiền cảnh. Một bản ghi cho mỗi lần xác nhận xuất hiện theo `confirmation_id`. Bắt buộc có tài khoản, phiên, quyền nhận và tham chiếu cấp thưởng đã xác minh. Tài khoản chỉ được tính một lần ở chỉ số chính.”

Cách viết thứ hai vẫn cần được kỹ thuật và QA xác nhận khả năng quan sát. Nếu không lấy được tham chiếu cấp thưởng từ API, phải ghi thành thiếu hụt hợp đồng dữ liệu cần giải quyết, không điền một mã giả rồi coi là đã nối được với sổ.

## 5. Bảng sự kiện đề xuất cho Q01

### 5.1. Thời điểm phát và đơn vị đếm

| Sự kiện đề xuất | Nguồn / chủ sở hữu | Phát khi nào | Đơn vị và chống đếm lặp |
|---|---|---|---|
| `experiment_assigned` | Dịch vụ phân nhóm / kỹ thuật thử nghiệm | Bản ghi phân nhóm tài khoản trong một đợt đã được lưu thành công; không chờ tới lúc giao diện hiển thị | Một phân nhóm theo `(trial_id, account_key)`; phát lại bản ghi cũ phải giữ định danh |
| `reward_eligible` | Máy chủ nghiệp vụ / kỹ thuật backend | Quyền Q01 được xác nhận đủ điều kiện; lưu `eligible_at` có thẩm quyền dùng cho cửa sổ đo | Một mốc đủ điều kiện cho quyền trong phạm vi đợt; không tạo lại khi lấy kết quả hoặc mở lại |
| `reward_screen_visible` | Ứng dụng / kỹ thuật giao diện | Màn nhận thưởng thực sự xuất hiện trong vùng nhìn thấy ở tiền cảnh | Một `view_id`; không phát chỉ vì đã điều hướng hoặc tải dữ liệu |
| `reward_action_tapped` | Ứng dụng / kỹ thuật giao diện | Ứng dụng tiếp nhận hành động nhận thưởng hoặc lấy lại kết quả | Một `interaction_id`; `action_kind` phân biệt `claim` và `lookup` |
| `reward_request_received` | API / kỹ thuật backend | Máy chủ nhận một yêu cầu nhận thưởng hoặc tra cứu | Một `request_id`; không suy ra số yêu cầu từ số lần nhấn |
| `reward_grant_recorded` | Sổ thưởng / kỹ thuật backend | Bút toán cộng thưởng đã cam kết thành công; nên xuất nhật ký qua cơ chế gắn với giao dịch để giảm thất lạc | Một `grant_id`; bản sao sự kiện không phải một lần cấp mới |
| `reward_result_received` | Ứng dụng / kỹ thuật giao diện | Ứng dụng thực sự nhận được kết quả có xác nhận từ máy chủ, kể cả kết quả đã cấp trước đó | Một kết quả của một yêu cầu; `result_status` phân biệt `granted`, `already_granted`, `pending`, `failed` |
| `reward_state_visible` | Ứng dụng / kỹ thuật giao diện | Trạng thái `checking` hoặc `error` thực sự xuất hiện | Một lần chuyển trạng thái hiển thị theo `state_transition_id`; không phát liên tục theo vòng vẽ |
| `reward_confirmation_visible` | Ứng dụng / kỹ thuật giao diện | Xác nhận nhận thưởng từ kết quả đã xác minh xuất hiện; có số 100 vàng và tham chiếu quyền/cấp thưởng phù hợp | Một `confirmation_id` cho một lần xuất hiện; chỉ số chính gom về tài khoản |
| `eligible_session_crashed` | Hệ thống ghi lỗi / kỹ thuật độ tin cậy | Phát hiện sự cố làm văng phiên đủ điều kiện; có thể gửi báo cáo sau khi mở lại | Loại bản sao bằng `crash_id`; tỷ lệ đếm số `eligible_session_id` khác nhau có sự cố |

“Nhìn thấy” trong chỉ số được vận hành bằng tín hiệu xác nhận đã hiển thị theo điều kiện trên. Đây là bằng chứng thiết bị ghi nhận được, không phải bằng chứng người chơi đã đọc hoặc hiểu. Phỏng vấn và kiểm thử người dùng vẫn cần để đánh giá mức độ hiểu.

`reward_screen_visible` là đề xuất cho đo lường về sau. Bộ dữ liệu đầu vào chỉ nêu “có bản ghi hiển thị”; chưa cung cấp tên hoặc định nghĩa kỹ thuật của bản ghi đó. Không tự khẳng định nó chính là sự kiện đề xuất này hay là bản ghi xác nhận.

### 5.2. Thuộc tính cần có

Tất cả các sự kiện có `event_name`, `schema_version`, `event_id`, `source`, `occurred_at`, `ingested_at`. Thời gian nên dùng định dạng có múi giờ rõ, ví dụ ISO 8601 với hậu tố `Z` cho UTC. `occurred_at` là lúc sự việc xảy ra; `ingested_at` là lúc hệ thống phân tích tiếp nhận. Hai trường không được thay thế cho nhau.

| Nhóm trường | Quy tắc đề xuất |
|---|---|
| Định danh tài khoản và thử nghiệm | `account_key`, `trial_id`, `assignment_id`, `variant`; `variant` lấy theo bản phân nhóm chuẩn, không tự đoán từ màu hoặc phiên bản màn hình |
| Định danh nghiệp vụ | `season_id=M01`, `reward_id=Q01`, `entitlement_key`; giữ nhất quán qua mọi lần nhấn và mở lại |
| Phiên và màn | `session_id`, `eligible_session_id`, `view_id` trên sự kiện giao diện khi có nghĩa; sự kiện backend không có phiên thì để trống có lý do, không bịa phiên |
| Thao tác và yêu cầu | `interaction_id`, `action_kind`, `request_id`, `operation=claim\|lookup`; tra cứu tự động có thể không có `interaction_id` và phải ghi `trigger=app_reopen` hoặc nguyên nhân tương ứng |
| Kết quả cấp thưởng | `grant_id`, `amount`, `currency`; bắt buộc trên bản ghi cấp thưởng, và trên kết quả/xác nhận khẳng định đã được cấp; ví dụ này dùng `amount=100`, `currency=gold` |
| Mốc đo | `eligible_at` lấy từ nguồn nghiệp vụ có thẩm quyền; không lấy thời gian nhấn nút làm mốc thay thế |
| Khả năng kiểm tra giao diện | `app_version`, `platform`, `state`, `confirmation_id` hoặc `state_transition_id` theo loại sự kiện |
| Sự cố | `crash_id`, phiên xảy ra sự cố, thời điểm sự cố và phiên bản ứng dụng; không dùng phiên gửi báo cáo thay cho phiên đã văng |

Thuộc tính bắt buộc có điều kiện phải được ghi rõ. Ví dụ: `grant_id` chưa có ý nghĩa với trạng thái `pending`, nhưng không được thiếu khi bản ghi khẳng định `already_granted`. Không dùng chuỗi rỗng hoặc giá trị `unknown` để che lỗi liên kết.

Một phiên bản schema chỉ được đổi ý nghĩa khi có kế hoạch chuyển đổi rõ. Nếu đổi `reward_result_received` thành “máy chủ chuẩn bị gửi kết quả”, phải dùng tên hoặc phiên bản mới và cập nhật nơi sử dụng. Nếu giữ tên cũ, phân tích có thể gộp hai loại bằng chứng không tương đương.

### 5.3. Đồng hồ và dữ liệu đến trễ

Cửa sổ 60 giây đòi hỏi so sánh thời gian từ máy chủ với thời gian hiển thị trên thiết bị. Đề xuất kỹ thuật phải chỉ rõ cách hiệu chỉnh lệch đồng hồ và ghi nhận sai số. Khi chưa kiểm chứng được cách đồng bộ thời gian, các bản ghi sát ranh giới không đủ chắc chắn để kết luận chỉ số đã đo đúng.

- Sự kiện gửi sau do mất mạng vẫn giữ thời điểm xảy ra ban đầu.
- Không dùng `ingested_at` để làm một xác nhận muộn thành sớm hoặc ngược lại.
- Chốt thời gian chờ tiếp nhận dữ liệu muộn trước khi tính báo cáo cuối.
- Không đổi thứ tự nghiệp vụ chỉ để khớp thứ tự dòng trong kho dữ liệu.
- Theo dõi riêng bản ghi thiếu khóa, thời gian bất hợp lý và xác nhận xuất hiện trước mốc đủ điều kiện. Không âm thầm bỏ những tài khoản này khỏi mẫu số.

## 6. Nối sự kiện đúng quan hệ, không nối chỉ bằng thời gian gần nhau

Quan hệ mong đợi của thiết kế đề xuất:

```mermaid
flowchart TD
    A["Tài khoản trong một đợt"] --> B["Một phân nhóm chuẩn"]
    B --> C["Một phiên đủ điều kiện trong tình huống"]
    A --> D["Một quyền Q01 trong M01"]
    C --> E["Các lượt hiển thị và lần nhấn"]
    E --> F["Các yêu cầu claim hoặc lookup"]
    D --> F
    F --> G["Đối chiếu quyền trong sổ thưởng"]
    G --> H["Tối đa một lần cấp hợp lệ cho quyền"]
    G --> I{"Phản hồi tới ứng dụng?"}
    I -->|"Có"| J["Ứng dụng nhận kết quả đã xác minh"]
    I -->|"Không"| M["Chỉ hiển thị trạng thái đang kiểm tra"]
    M -->|"Lấy lại kết quả"| F
    J --> K["Xác nhận thực sự hiển thị"]
    H -. "đối soát bằng grant_id và quyền" .-> K
    K --> L["Gom về tài khoản trước khi tính tỷ lệ"]
```

Các cạnh mô tả quan hệ cần đối chiếu, không khẳng định mọi bước đều xảy ra. Phản hồi bị mất thì không đi tiếp tới nhánh ứng dụng nhận kết quả; một yêu cầu `lookup` sau đó có thể lấy lại cùng kết quả đã cấp. Mở lại ứng dụng có thể thêm lượt hiển thị, không thêm quyền nhận hay phân nhóm.

Nối bảng phân nhóm với giao diện bằng `(trial_id, account_key)` và kiểm tra `assignment_id`. Nối các sự kiện nghiệp vụ bằng quyền nhận. Nối xác nhận “đã cấp” với sổ bằng `grant_id` và đối chiếu lại tài khoản, mùa, phần thưởng, số vàng. Một mã trùng nhau nhưng khác chủ tài khoản phải bị phát hiện, không coi là nối thành công.

Không nối hai sự kiện chỉ vì cùng tài khoản và cách nhau vài giây. Một tài khoản có thể có nhiều yêu cầu và nhiều lượt hiển thị. Cũng không nối thẳng mọi yêu cầu với mọi xác nhận rồi đếm số dòng: hai yêu cầu nhân với hai xác nhận có thể tạo bốn dòng dù chỉ có một quyền và một lần cấp.

Trước khi nối vào bảng phân nhóm để tính chỉ số tài khoản, gom dữ liệu xác nhận về một dòng cho mỗi `(trial_id, account_key)`. Trước khi tính tỷ lệ phiên bị văng, gom báo cáo lỗi về một dòng cho mỗi phiên đủ điều kiện. Giữ bảng chi tiết để điều tra nhưng không lấy số dòng sau phép nối làm mẫu số.

## 7. Sản phẩm mẫu: bảng sự kiện và dữ liệu mong đợi khi mất phản hồi

**Dữ liệu giả lập để kiểm thử schema đề xuất, không phải nhật ký đã quan sát trong GD01.** Chọn tài khoản P01, đợt B, nhóm `new`, mùa M01, quyền `P01/M01/Q01`. Các mốc dưới đây là số giây sau `eligible_at`; không phải thời gian thực của dự án.

| Giây | Nguồn | Sự kiện | Khóa đáng chú ý | Điều được phép kết luận |
|---:|---|---|---|---|
| 0 | Máy chủ | `reward_eligible` | quyền `P01/M01/Q01`, phiên đủ điều kiện S1 | Có mốc bắt đầu cửa sổ đo |
| 1 | Ứng dụng | `reward_screen_visible` | `session_id=S1`, `view_id=V1` | Màn đã hiển thị theo hợp đồng đo |
| 2 | Ứng dụng | `reward_action_tapped` | `interaction_id=I1`, `action_kind=claim` | Ứng dụng tiếp nhận một lần nhấn nhận |
| 3 | API | `reward_request_received` | `request_id=R1`, `operation=claim`, `interaction_id=I1` | Máy chủ nhận yêu cầu thứ nhất |
| 4 | Sổ thưởng | `reward_grant_recorded` | `request_id=R1`, `grant_id=G1`, 100 vàng | Sổ đã ghi một lần cấp |
| 5 | Ứng dụng | `reward_state_visible` | `state=checking`, V1 | Người chơi đang được báo chờ kiểm tra; chưa có xác nhận đã nhận |
| 12 | Ứng dụng | `reward_action_tapped` | `interaction_id=I2`, `action_kind=lookup` | Người chơi yêu cầu lấy lại kết quả |
| 13 | API | `reward_request_received` | `request_id=R2`, `operation=lookup`, cùng quyền | Yêu cầu thứ hai không phải quyền thứ hai |
| 14 | Ứng dụng | `reward_result_received` | R2, `result_status=already_granted`, G1 | Thiết bị nhận được bằng chứng đã cấp trước đó |
| 15 | Ứng dụng | `reward_confirmation_visible` | `confirmation_id=C1`, R2, G1 | Xác nhận đã hiển thị trong 60 giây |

Tại giây 4, sổ đã ghi nhưng phản hồi R1 bị mất. Vì vậy không được tạo `reward_result_received` hoặc `reward_confirmation_visible` cho R1 chỉ vì backend đã xử lý thành công. R2 trả lại kết quả G1; không tạo G2.

Một bản ghi xác nhận đầy đủ theo thiết kế đề xuất có thể như sau:

```json
{
  "event_name": "reward_confirmation_visible",
  "schema_version": 1,
  "event_id": "EV-C1",
  "source": "app",
  "occurred_at": "2030-01-01T00:00:15Z",
  "ingested_at": "2030-01-01T00:00:18Z",
  "account_key": "P01",
  "trial_id": "B",
  "assignment_id": "B-P01",
  "variant": "new",
  "session_id": "S1",
  "eligible_session_id": "S1",
  "view_id": "V1",
  "season_id": "M01",
  "reward_id": "Q01",
  "entitlement_key": "P01/M01/Q01",
  "request_id": "R2",
  "grant_id": "G1",
  "confirmation_id": "C1",
  "amount": 100,
  "currency": "gold",
  "eligible_at": "2030-01-01T00:00:00Z",
  "app_version": "test-build"
}
```

Ngày giờ trên hoàn toàn giả lập. `eligible_at` trong sự kiện ứng dụng phải đối chiếu với nguồn chuẩn, không tin giá trị thiết bị gửi chỉ vì trường đó tồn tại.

Kết quả đếm của kịch bản này: **một tài khoản, một phiên đủ điều kiện, hai lần nhấn được tiếp nhận, hai yêu cầu, một quyền nhận, một lần cấp trong sổ, một xác nhận hiển thị**. Tử số chính tăng một. Nếu SDK gửi lại bản ghi EV-C1, loại bản sao bằng `event_id`. Nếu người chơi thấy xác nhận lần nữa với C2, có thể giữ đó là lần hiển thị khác, nhưng tử số tài khoản vẫn chỉ tăng một.

**Ba lựa chọn thiết kế và lý do:**

1. **Tách ba nguồn bằng chứng:** API phát sự kiện đã nhận R1/R2, sổ phát sự kiện đã cam kết G1, ứng dụng phát xác nhận C1. Nhờ vậy phản hồi mất không bị biến thành bằng chứng người chơi đã thấy kết quả.
2. **Giữ quyền ổn định, cho phép yêu cầu thay đổi:** R2 trỏ lại `P01/M01/Q01` và G1. Cách này cho phép đo công sức thử lại mà không tạo quyền hay lần cấp mới trong phân tích; bản thân chống cấp trùng vẫn là trách nhiệm nghiệp vụ.
3. **Giữ mốc đo và cấp độ tổng hợp:** Tính 15 giây từ `eligible_at`, sau đó gom về tài khoản trước khi nối phân nhóm. Không lấy 2 yêu cầu hoặc 2 lần hiển thị làm 2 thành công, cũng không đặt lại đồng hồ lúc R2.

**Nhánh ngoại lệ của cùng thiết kế:** Nếu R2 còn trả `pending`, ứng dụng chỉ hiển thị trạng thái đang kiểm tra, không phát xác nhận đã nhận 100 vàng và chưa tăng tử số. Nếu R2 trả G1 nhưng khóa tài khoản/quyền hoặc số vàng không khớp sổ, cách ly bản ghi khỏi tập xác nhận hợp lệ và báo lỗi đối soát; không sửa khóa bằng suy đoán. Tài khoản vẫn nằm trong mẫu số phân nhóm.

## 8. Bốn ca nghiệm thu cho bảng sự kiện

Bảng sau là **bốn kịch bản kiểm thử độc lập**, không phải bốn bước cộng dồn trên cùng tài khoản. Mỗi ca bắt đầu bằng dữ liệu chuẩn riêng với một quyền Q01 đủ điều kiện. Các số yêu cầu là số mong đợi của kịch bản đã chọn, không phải yêu cầu ép mọi thiết kế phải gửi lại khi có thể chặn nhấn.

| Ca | Kịch bản đề xuất | Giao diện và sự kiện mong đợi | Đối chiếu sổ và đơn vị |
|---|---|---|---|
| Thành công | Nhấn nhận một lần, phản hồi đến bình thường | Một hành động `claim`, một yêu cầu, nhận kết quả, xác nhận hiện 100 vàng | Một quyền, một `grant_id`; xác nhận nối đúng bút toán |
| Mất phản hồi | R1 đã cấp nhưng mất phản hồi; người chơi nhấn lấy lại, R2 tra cứu | Có trạng thái đang kiểm tra; không có sự kiện nhận kết quả giả cho R1; R2 trả kết quả cũ và xác nhận được hiển thị | Hai hành động thuộc hai loại, hai yêu cầu, vẫn chỉ một lần cấp; thời gian đo không đặt lại ở R2 |
| Nhấn lại | Hai lần nhấn nhận được tiếp nhận và tạo R1/R2 trong ca thử này | Có hai `interaction_id`, hai `request_id`; có thể cùng trả một kết quả cấp thưởng | Cùng `entitlement_key` và cùng G1; không ghi hai lần cấp, không đếm hai tài khoản |
| Mở lại ứng dụng | Sau khi R1 đã cấp nhưng chưa thấy xác nhận, đóng ứng dụng rồi mở S2; bản mới tự tra cứu trong kịch bản này | S2 có lượt hiển thị mới, yêu cầu `lookup` với `trigger=app_reopen`, không bịa một lần nhấn; xác nhận nối G1 | Không tạo lại quyền, phân nhóm hay `eligible_at`; phiên đủ điều kiện gốc vẫn là S1; không thêm mẫu số thử nghiệm vì có S2 |

Tự tra cứu khi mở lại là lựa chọn thiết kế minh họa, không phải tính năng đã được xác nhận trong đầu vào. Nếu triển khai yêu cầu người chơi bấm lấy kết quả, thay nguyên nhân yêu cầu và thêm thao tác tương ứng trong ca kiểm thử.

Đóng ứng dụng chủ động không phải một phiên bị văng. Nếu S1 bị văng và báo cáo chỉ gửi khi mở S2, bản ghi lỗi vẫn phải quy về S1. Trong tình huống mỗi tài khoản có một phiên đủ điều kiện, S2 là phiên ứng dụng mới nhưng không tự động trở thành một phiên đủ điều kiện thứ hai.

Ngoài kết quả số dòng, QA phải kiểm tra nội dung người chơi quan sát được: trạng thái chờ không khẳng định đã nhận, xác nhận hiển thị đúng số vàng, và số dư có thể đối soát với kết quả nghiệp vụ. Bảng sự kiện không thay thế kiểm thử màn hình hoặc kiểm tra sổ thưởng.

## 9. Từ bảng sự kiện tới chỉ số, không đổi mẫu số giữa chừng

### 9.1. Chỉ số tài khoản nhìn thấy xác nhận đúng hạn

Với từng đợt thử và nhóm:

```text
Mẫu số = số tài khoản khác nhau trong bản phân nhóm chuẩn.

Tử số = số tài khoản thuộc mẫu số có ít nhất một xác nhận hợp lệ
         cho Q01/M01 với:
         0 <= confirmed_at - eligible_at <= 60 giây.

Tỷ lệ = tử số / mẫu số.
```

`confirmed_at` ở đây là thời điểm `reward_confirmation_visible`, không phải thời điểm cấp vàng. Dùng lần xác nhận hợp lệ sớm nhất cho tài khoản và quyền đang xét. Theo thiết kế đề xuất, xác nhận hợp lệ phải nối được tới bằng chứng cấp thưởng đúng quyền. Sự kiện có `grant_id` không tồn tại cần điều tra, không coi chuỗi định danh là bằng chứng đã cấp.

Về triển khai phân tích, bắt đầu từ tập phân nhóm rồi nối trái sang tập xác nhận đã gom theo tài khoản. Không bắt đầu từ tập sự kiện màn hình, vì làm vậy sẽ mất các tài khoản không có bản ghi hiển thị. Nếu thiếu sự kiện hoặc thiếu mốc thời gian, tài khoản vẫn thuộc mẫu số; phần dữ liệu chưa xác định phải được báo riêng để đánh giá chất lượng đo, không tự suy thành người chơi chắc chắn không thấy gì ngoài thực tế.

Một tài khoản không có bằng chứng xác nhận đúng hạn sẽ không đóng góp vào tử số quan sát được. Chỉ chốt kết quả sau cửa sổ theo dõi và thời gian chờ dữ liệu đã thống nhất. Mất sự kiện theo nhóm có thể làm sai kết luận, nên không được coi phép chia đúng là bằng chứng hệ thống đo đã đúng.

### 9.2. Chỉ số an toàn có đơn vị khác

```text
Tỷ lệ phiên bị văng =
    số phiên đủ điều kiện khác nhau có sự cố làm văng
    / tổng số phiên đủ điều kiện của nhóm.
```

Không chia số báo cáo lỗi cho số lần hiển thị. Một phiên có nhiều báo cáo lỗi vẫn chỉ tính một phiên bị văng. Trong tình huống này mỗi tài khoản có đúng một phiên đủ điều kiện nên hai mẫu số bằng nhau về số lượng, nhưng vẫn phải giữ hai định nghĩa riêng. Nếu điều kiện này thay đổi ở dự án khác, không tái sử dụng công thức tài khoản cho phiên.

Cấp trùng là một phép kiểm tra trên nguồn sổ: tìm quyền `(account_key, M01, Q01)` có hơn một bút toán cấp thưởng hợp lệ. Hai bản sao sự kiện của G1 không phải cấp trùng; G1 và G2 là hai bút toán cấp cùng quyền thì phải điều tra và dừng mở rộng theo quy ước bài tập. Không phát hiện qua analytics không đủ để chứng minh sổ không có cấp trùng; cần đối soát với nguồn chuẩn.

### 9.3. Kiểm tra bằng dữ kiện đợt B

Đợt B dùng tập tài khoản khác đợt A và đã đủ thời gian theo dõi. Mỗi nhóm có 5.000 tài khoản được phân nhóm. Nhóm cũ có 3.500 tài khoản xác nhận trong 60 giây; nhóm mới có 3.750.

- Nhóm cũ: `3500 / 5000 = 70%`.
- Nhóm mới: `3750 / 5000 = 75%`.
- Thay đổi tuyệt đối: `75% - 70% = +5 điểm phần trăm`, không phải “tăng 5% tương đối”.

Có 4.950 tài khoản nhóm cũ và 4.940 tài khoản nhóm mới có bản ghi hiển thị. Nếu dùng các số này làm mẫu số, ta sẽ tính khoảng 70,71% và 75,91%, là một câu hỏi khác trên tập đã đi qua bước hiển thị. Việc bỏ người không có bản ghi có thể tạo thiên lệch sau phân nhóm. Bảng sự kiện phải giúp nhìn thấy sự rơi rụng này, không che nó đi.

Phiên bị văng là `30 / 5000 = 0,6%` ở nhóm cũ và `70 / 5000 = 1,4%` ở nhóm mới. Dù chỉ số xác nhận tăng và hai đợt đều không phát hiện cấp trùng, nhóm mới vượt ngưỡng 1%, nên kết quả này không cho phép tiếp tục mở rộng. Dữ kiện bài tập yêu cầu dừng mở rộng và quay về giao diện ổn định trong khi xác minh nguyên nhân.

Đợt A lệch 60/40 ngay ở phân nhóm dù dự kiến 50/50 và kết thúc khi phát hiện bất thường. Đó là lý do phải có nguồn phân nhóm độc lập với sự kiện hiển thị. Không gộp A với B, không sửa nhãn đợt để làm số phân nhóm có vẻ cân bằng. Phần tính khoảng tin cậy và khuyến nghị ra mắt đầy đủ là công việc phân tích tiếp theo; bài này tập trung bảo đảm dữ liệu đầu vào cho công việc ấy có đúng nghĩa.

## 10. Kiểm tra chất lượng từ phân nhóm tới kết quả

Một bảng sự kiện chỉ đáng tin khi kiểm tra được cả nơi có dữ liệu lẫn nơi thiếu dữ liệu.

| Lớp kiểm tra | Phép kiểm tra đề xuất | Khi có bất thường |
|---|---|---|
| Phân nhóm | Mỗi tài khoản đúng một nhóm trong đợt; so số được gán với thiết kế 50/50 | Điều tra cơ chế phân nhóm và nhật ký trước khi diễn giải tác động |
| Hiển thị | So tỷ lệ có/không có bản ghi hiển thị theo nhóm và phiên bản; phân biệt không hiển thị với lỗi gửi sự kiện | Giữ nguyên mẫu số phân nhóm, báo lỗ hổng đo |
| Thuộc tính | Đúng kiểu dữ liệu, đúng M01/Q01, không thiếu khóa bắt buộc có điều kiện | Cách ly bản ghi sai và báo số lượng theo nhóm |
| Tính duy nhất | Bản sao `event_id`; nhiều phân nhóm cùng tài khoản; nhiều G cho một quyền | Tách lỗi vận chuyển khỏi vi phạm nghiệp vụ |
| Liên kết | Xác nhận nối đúng tài khoản, quyền, G và số 100 vàng; yêu cầu tra cứu không sinh lần cấp mới | Không coi liên kết thiếu hoặc sai là đã đối soát |
| Thời gian | Giữ `eligible_at`; so độ trễ tiếp nhận, lệch đồng hồ và thứ tự hợp lý | Không đổi cửa sổ đo để cứu kết quả |
| An toàn | Phiên bị văng quy đúng phiên; đối soát sổ thưởng độc lập | Áp dụng ngưỡng dừng, giữ dữ liệu để điều tra |

Các sự kiện bị loại vì lỗi schema phải có số đếm và lý do. Đếm theo `event_id` cho chất lượng đường truyền, theo tài khoản cho chất lượng mẫu thử, theo quyền cho cấp thưởng. Báo “10 bản ghi lỗi” mà không biết thuộc một hay mười tài khoản sẽ khó đánh giá mức ảnh hưởng.

Chỉ thu thập thuộc tính cần thiết. Dùng mã giả danh có kiểm soát truy cập; không ghi thông tin đăng nhập, token, email, nội dung cá nhân hoặc dữ liệu đầy đủ của yêu cầu vào sự kiện. Quy định ai được xem dữ liệu chi tiết và giữ bao lâu trước khi triển khai, thay vì mặc định mọi thành viên đều cần toàn bộ nhật ký.

## 11. Bàn giao một bảng sự kiện có thể dùng được

Gói bàn giao tối thiểu gồm:

1. Câu hỏi quyết định, công thức chỉ số và ngưỡng an toàn.
2. Bảng sự kiện có điều kiện phát cụ thể, không chỉ có tên.
3. Từ điển thuộc tính và đơn vị, kèm chủ sở hữu nguồn chuẩn.
4. Các kịch bản độc lập: thành công, mất phản hồi, nhấn lại, mở lại.
5. Dữ liệu mong đợi có khóa nối và kết quả đếm sau loại bản sao.
6. Danh sách thiếu hụt còn cần xác nhận, như tham chiếu sổ từ API, quy tắc phiên và đồng bộ thời gian.

PM chịu trách nhiệm giữ ý nghĩa sản phẩm, mẫu số và quyết định cần hỗ trợ. Kỹ thuật xác nhận thời điểm phát có khả thi và đúng nghĩa. Phân tích dữ liệu xác nhận phép nối, cửa sổ đo và quy tắc đếm. QA dùng cùng ví dụ để kiểm tra giao diện lẫn sổ thưởng.

Bảng sự kiện đạt yêu cầu khi hai người khác nhau có thể đọc nó, chạy cùng một ca và đi tới cùng kết quả đếm. Mục tiêu không phải có thật nhiều sự kiện, mà là không phải đoán một bản ghi đang chứng minh điều gì.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Phát `reward_confirmation_visible` ngay khi backend ghi G1 | Trộn bằng chứng ghi sổ với bằng chứng hiển thị; mất phản hồi vẫn bị tính thành công trên giao diện | Backend chỉ phát `reward_grant_recorded`; ứng dụng chỉ phát xác nhận sau khi vẽ kết quả đã xác minh. Ca mất phản hồi phải có G1 nhưng chưa có C1 |
| Dùng `request_id` làm quyền nhận hoặc cộng số yêu cầu thành số người thành công | Thử lại sinh nhiều yêu cầu cho cùng quyền, khiến chỉ số và kiểm tra cấp trùng đều sai | Giữ `entitlement_key` ổn định qua R1/R2; đếm lần cấp theo sổ và gom xác nhận về tài khoản trước khi tính tỷ lệ |
| Nối mọi yêu cầu với mọi xác nhận bằng tài khoản và thời gian gần nhau | Phép nối nhiều-nhiều nhân dòng; có thể nối nhầm mùa hoặc phần thưởng | Nối theo quyền, tham chiếu G và đối chiếu tài khoản/M01/Q01/100 vàng; tổng hợp về đúng đơn vị trước khi nối bảng phân nhóm |
| Chỉ chia số xác nhận cho người có bản ghi màn hình | Loại tài khoản sau phân nhóm có thể tạo thiên lệch khác nhau giữa cũ và mới | Bắt đầu từ nguồn phân nhóm chuẩn, nối trái sang xác nhận đã gom; báo tỷ lệ thiếu hiển thị riêng, không đổi mẫu số 5.000 của mỗi nhóm B |
| Đặt `eligible_at` mới khi mở S2 hoặc dùng thời gian nhận nhật ký | Xác nhận tại giây 72 có thể bị biến thành đúng hạn nếu đồng hồ đặt lại | Giữ mốc đủ điều kiện từ nguồn chuẩn; dùng thời gian xảy ra đã kiểm chứng và cửa sổ 60 giây, theo dõi độ trễ tiếp nhận riêng |
| Xóa G2 như bản sao chỉ vì cùng tài khoản và quyền với G1 | Có thể che mất một lần cấp trùng thật; một quyền không đồng nghĩa chỉ được giữ một dòng bất kể dữ liệu | Loại bản sao vận chuyển theo `event_id`; khi khác `grant_id`, đối chiếu các bút toán nguồn và loại nghiệp vụ. Nếu đúng hai lần cấp cùng quyền thì dừng mở rộng và điều tra |
| Gộp A và B hoặc mở rộng vì tỷ lệ xác nhận B tăng | A sai phân nhóm; B vi phạm ngưỡng an toàn dù chỉ số chính tăng | Giữ `trial_id` tách biệt, điều tra A; với B báo 70% → 75% cùng 1,4% phiên bị văng ở nhóm mới và quay về giao diện ổn định trong khi xác minh |

## Bài thực hành

Bốn bài độc lập, tăng dần từ điền hợp đồng tới xử lý biên và thiết kế phép tổng hợp. Các nhật ký nhỏ dưới đây là dữ liệu giả lập cho schema đề xuất; không cộng chúng vào GD01 hay số liệu A/B. Không cần thêm hoạt ảnh hoặc bộ lọc lịch sử.

### Bài 1. Hoàn thiện ba dòng hợp đồng

**Đầu vào:** Một tài khoản T01 có một quyền Q01/M01. R1 là yêu cầu `claim`, sổ cam kết G1 cộng 100 vàng, sau đó ứng dụng nhận kết quả và hiển thị C1. Không có thử lại trong ca này.

**Đầu ra:** Viết ba dòng `reward_request_received`, `reward_grant_recorded`, `reward_confirmation_visible`, mỗi dòng đủ nguồn, lúc phát, lúc không phát, thuộc tính bắt buộc, đơn vị, khóa chống đếm lặp và một ví dụ giá trị. Ghi số yêu cầu, quyền, lần cấp và xác nhận mong đợi.

### Bài 2. Phân biệt bản sao với vi phạm nghiệp vụ

**Đầu vào:** Ca giả lập riêng của T02 có `entitlement_key=T02/M01/Q01`. Kho phân tích nhận hai bản sao giống nhau của `event_id=EV-G1, grant_id=G1` và một sự kiện `event_id=EV-G2, grant_id=G2`, đều ghi 100 vàng cho cùng quyền. Chưa đọc sổ nguồn.

**Đầu ra:** Lập hai nhánh kiểm tra: bản sao G1 và sự kiện G2. Nêu số sự kiện còn sau loại bản sao vận chuyển, nguồn cần đối chiếu, điều chưa được kết luận và hành động nếu sổ xác nhận G1/G2 đều là bút toán cấp thưởng hợp lệ.

### Bài 3. Xác nhận sau khi mở lại

**Đầu vào:** Trong ca giả lập riêng, P01 đủ điều kiện tại giây 0 ở S1. R1 được nhận tại giây 3, G1 cộng 100 vàng tại giây 4 nhưng phản hồi mất. Người chơi chủ động đóng ứng dụng, mở S2 ở giây 70; thiết kế ca thử tự tra cứu bằng R2, xác nhận G1 hiện ở giây 72. Không có sự cố làm văng.

**Đầu ra:** Ghi số tài khoản, phiên ứng dụng, phiên đủ điều kiện, quyền, yêu cầu, lần cấp, xác nhận và đóng góp vào tử số 60 giây. Chỉ rõ có phát sự kiện nhấn cho R2 không, mốc thời gian nào phải giữ và có tính S1 là phiên bị văng không.

### Bài 4. Thiết kế phép tổng hợp và chốt điều kiện dùng báo cáo

**Đầu vào:** Dùng riêng đợt B: cũ có 5.000 tài khoản phân nhóm, 4.950 có bản ghi hiển thị, 3.500 xác nhận trong 60 giây, 30 phiên bị văng; mới tương ứng 5.000, 4.940, 3.750, 70. Mỗi tài khoản có một phiên đủ điều kiện. Có thể có nhiều sự kiện xác nhận hoặc báo lỗi trên cùng đơn vị; nguồn phân nhóm và nguồn sổ độc lập với analytics. Đợt A đã dừng vì phân nhóm 60/40.

**Đầu ra:** Mô tả luồng nối và tổng hợp đủ để người khác tạo báo cáo mà không nhân dòng. Tính tỷ lệ chính, chênh lệch điểm phần trăm, tỷ lệ phiên bị văng; viết một câu giải thích vì sao không dùng mẫu số hiển thị. Cuối cùng ghi quyết định được phép rút ra từ B và hai kiểm tra phải xong trước khi dùng dữ liệu của lần thử lại. Không gộp A vào B.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một cách điền đạt yêu cầu:

| Sự kiện | Nguồn, lúc phát / không phát | Thuộc tính và ví dụ tối thiểu | Đơn vị và loại bản sao |
|---|---|---|---|
| `reward_request_received` | API, sau khi nhận R1; không phát từ lần nhấn chưa tới máy chủ, không dùng làm thông báo đã cấp | Trường chung gồm tên, phiên bản, `event_id`, nguồn, thời gian xảy ra/tiếp nhận; tài khoản, đợt/phân nhóm, M01/Q01, quyền; `request_id=R1`, `operation=claim`, liên kết thao tác khi có | Một yêu cầu R1; loại bản sao sự kiện theo `event_id`, gom theo `request_id` khi đếm yêu cầu |
| `reward_grant_recorded` | Sổ thưởng, sau khi cam kết G1; không phát trước khi cam kết hoặc khi tra cứu lại G1 | Trường chung và định danh tài khoản/quyền; `request_id=R1`, `grant_id=G1`, `amount=100`, `currency=gold` | Một lần cấp G1; bản sao giữ nguyên định danh sự kiện, kiểm tra số lần cấp trên sổ |
| `reward_confirmation_visible` | Ứng dụng, sau khi C1 thật sự hiển thị từ kết quả đã xác minh; không phát khi chỉ nhận kết quả hoặc chỉ hiện trạng thái đang kiểm tra | Trường chung và định danh tài khoản/đợt/phân nhóm/quyền; `session_id`, `eligible_session_id`, `view_id`, `request_id=R1`, `grant_id=G1`, `confirmation_id=C1`, 100 vàng, `eligible_at`, phiên bản ứng dụng | Một lần xác nhận C1; loại bản sao theo `event_id`, gom về tài khoản cho chỉ số chính |

Kỳ vọng một yêu cầu, một quyền, một lần cấp, một xác nhận. Ba dòng khác nhau vì nguồn có thẩm quyền và điều kiện chứng minh khác nhau; nhận R1 không đủ để khẳng định G1 hoặc C1 tồn tại. Các kiểu dữ liệu, trường bắt buộc có điều kiện và quy ước đồng hồ phải được chốt trong từ điển kèm theo, không suy từ ví dụ giá trị.

**Bài 2.** Còn hai sự kiện khác nhau sau khi loại bản sao `EV-G1`: EV-G1/G1 và EV-G2/G2. Cần đọc sổ nguồn cùng loại bút toán, tài khoản, mùa, phần thưởng và số vàng; chưa thể khẳng định sổ đã cấp hai lần chỉ từ analytics. Nếu cả G1 và G2 thực sự là hai bút toán cấp hợp lệ cùng quyền thì đó là cấp trùng, phải dừng mở rộng và điều tra theo ngưỡng bài tập. Chỉ xóa G2 trong báo cáo không khắc phục lỗi nghiệp vụ.

**Bài 3.** Một tài khoản; hai phiên ứng dụng S1/S2 nhưng chỉ một phiên đủ điều kiện S1; một quyền, hai yêu cầu, một lần cấp G1, một xác nhận. Đóng góp tử số đúng hạn bằng 0 vì `72 - 0 > 60`. R2 tự tra cứu nên ghi `operation=lookup`, `trigger=app_reopen`, không bịa lần nhấn hoặc `interaction_id`. Giữ `eligible_at` giây 0 và `eligible_session_id=S1`. Chủ động đóng ứng dụng không phải bị văng, nên ca này không tăng tử số an toàn. Đổi phiên không đổi quyền hoặc mẫu số tài khoản.

**Bài 4.** Bắt đầu từ nguồn phân nhóm duy nhất theo `(trial_id, account_key)`; kiểm tra một nhóm/tài khoản. Đối soát xác nhận với G và quyền đúng tài khoản/M01/Q01/100 vàng, lọc cửa sổ hợp lệ rồi gom về một dòng/tài khoản trước khi nối trái vào phân nhóm. Gom báo lỗi về một dòng/phiên đủ điều kiện và nối tập phiên chuẩn; không nối trực tiếp mọi yêu cầu với mọi xác nhận/báo lỗi.

Tỷ lệ chính là `3500/5000=70%` và `3750/5000=75%`, chênh `+5 điểm phần trăm`. Tỷ lệ phiên bị văng là `30/5000=0,6%` và `70/5000=1,4%`. Mẫu số hiển thị đã loại người không tới bước đó hoặc thiếu sự kiện, có thể khác nhau theo nhóm nên làm lệch kết luận so với toàn bộ tài khoản được phân nhóm. Không mở rộng: nhóm mới vượt 1%; quay về giao diện ổn định trong khi xác minh. Trước khi dùng dữ liệu lần thử lại, ít nhất phải kiểm chứng cơ chế phân nhóm/đường ghi nhận từ phân nhóm đến hiển thị và kiểm chứng bản sửa qua luồng lấy lại kết quả cùng đối soát sổ thưởng. A là đợt độc lập có bất thường, không gộp để tăng cỡ mẫu B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên `reward_success` không kèm điều kiện phát chưa đủ làm hợp đồng đo?
2. `event_id`, `request_id` và `entitlement_key` có thay thế nhau được không?
3. Điều gì xảy ra với ý nghĩa báo cáo nếu một phiên bản phát xác nhận khi nhận API, phiên bản khác chỉ phát sau khi vẽ giao diện?
4. Vì sao có `grant_id` trên sự kiện ứng dụng vẫn chưa đủ chứng minh đã nối đúng bút toán?
5. Một xác nhận xảy ra ở giây 55 nhưng nhật ký đến ở giây 90 có nhất thiết bị tính ngoài 60 giây không? Cần điều kiện gì trước khi tính?
6. Tín hiệu giao diện đã hiển thị có chứng minh người chơi đã hiểu số vàng được cộng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không rõ “thành công” là API nhận yêu cầu, sổ cam kết hay ứng dụng hiển thị. Phải chỉ rõ nguồn, lúc phát/không phát và đơn vị để kỹ thuật và QA chứng minh cùng một sự việc.
2. Không. `event_id` loại bản sao của bản ghi, `request_id` nhận diện yêu cầu, `entitlement_key` giữ quyền nghiệp vụ qua nhiều lần thử. Thay lẫn làm mất khả năng phân biệt thử lại với cấp trùng.
3. Hai phiên bản đo hai điều khác nhau; gộp chung có thể tạo thay đổi tỷ lệ do cách ghi nhận thay vì trải nghiệm. Cần quản lý tên/phiên bản schema và tách dữ liệu không tương đương, rồi kiểm thử lại hợp đồng.
4. Mã chỉ là tham chiếu cần xác minh. Phải kiểm tra G tồn tại trong sổ và khớp tài khoản, mùa, phần thưởng, số vàng; cùng chuỗi ký tự nhưng sai chủ tài khoản không phải nối đúng.
5. Không nhất thiết: dùng thời gian xảy ra, không thay bằng thời gian tiếp nhận. Chỉ tính đúng hạn khi mốc đủ điều kiện, thời gian hiển thị và độ lệch đồng hồ đã được kiểm chứng, đồng thời báo cáo đã chờ đủ dữ liệu muộn theo kế hoạch.
6. Không. Đó là điều kiện quan sát kỹ thuật, không chứng minh chú ý hay hiểu; cần kiểm thử người dùng hoặc phỏng vấn để kiểm tra cách họ diễn giải. Không gán thêm kết luận nhận thức cho một sự kiện hiển thị.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng sự kiện chỉ rõ câu hỏi sản phẩm, nguồn chịu trách nhiệm và điều kiện phát/không phát có thể kiểm thử.
- [ ] Từ điển phân biệt tài khoản, phiên ứng dụng, phiên đủ điều kiện, lần nhấn, yêu cầu, quyền, lần cấp và xác nhận; có khóa cho từng đơn vị.
- [ ] Thuộc tính có kiểu dữ liệu, miền giá trị, bắt buộc/có điều kiện và ví dụ; bản ghi khẳng định đã cấp không thiếu tham chiếu sổ cần đối soát.
- [ ] Phân nhóm lấy từ nguồn chuẩn theo tài khoản trong đợt; mỗi tài khoản có đúng một nhóm và A/B không bị gộp.
- [ ] Mẫu số chỉ số chính giữ mọi tài khoản phân nhóm; tài khoản thiếu hiển thị vẫn còn và có báo cáo thiếu dữ liệu theo nhóm.
- [ ] Phép nối kiểm tra đúng tài khoản/M01/Q01/100 vàng/G; tổng hợp về tài khoản hoặc phiên trước khi nối tính tỷ lệ để không nhân dòng.
- [ ] Ca thành công, mất phản hồi, nhấn lại và mở lại được chạy độc lập với số quyền/yêu cầu/lần cấp/xác nhận mong đợi.
- [ ] Phản hồi mất không sinh sự kiện ứng dụng đã nhận hoặc đã hiển thị giả; lookup chỉ trả kết quả cũ, không tạo quyền hoặc lần cấp mới.
- [ ] `eligible_at` và phiên đủ điều kiện không đặt lại khi mở S2; sai số đồng hồ và thời gian chờ dữ liệu muộn đã được kiểm chứng.
- [ ] Bản sao vận chuyển được tách khỏi cấp trùng; báo lỗi được quy về phiên bị văng, không phải phiên gửi báo cáo.
- [ ] Ngưỡng dừng trên 1% phiên bị văng hoặc phát hiện cấp trùng có người chịu trách nhiệm xử lý; chỉ số chính tăng không vô hiệu hóa ngưỡng này.
- [ ] Dữ liệu chỉ gồm thuộc tính cần thiết, dùng mã giả danh; quyền truy cập và thời hạn lưu đã được chốt, không có token hay thông tin đăng nhập trong sự kiện.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách mô tả sự kiện và kiểm tra thuộc tính; tên trường Q01 trong bài vẫn là đề xuất của tình huống, không phải khẳng định tuân thủ sẵn một chuẩn hay có sẵn trong hệ thống.

1. [CloudEvents Specification, kho chính thức của CNCF](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md): Tra cứu khái niệm sự việc/sự kiện, nguồn phát và các thuộc tính ngữ cảnh như định danh, loại, thời gian khi xây dựng hợp đồng sự kiện; nhánh `main` có thể chứa bản đang phát triển.
2. [OpenTelemetry, Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): Tra cứu cách mô hình hóa bản ghi, thuộc tính và phân biệt thời điểm sự kiện với thời điểm được hệ thống quan sát. Mốc tiếp nhận kho dữ liệu trong bài vẫn cần hợp đồng riêng, không mặc định đồng nhất với mọi mốc quan sát.
3. [JSON Schema, Object reference](https://json-schema.org/understanding-json-schema/reference/object): Tra cứu `properties`, `required` và quy tắc thuộc tính bổ sung để chuyển từ điển trường thành kiểm tra schema. Schema hợp lệ không thay thế việc đối soát quyền và bút toán nguồn.
