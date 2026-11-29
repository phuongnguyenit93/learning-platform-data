# STEP_5_NEW — PRIME ONLY: Interview, Case Study, Quiz trên file local

## Mục tiêu và ownership

STEP 5 tạo nội dung đánh giá theo **4 Phase**, ba loại **Quiz / Interview / Case Study**.
Toàn bộ kết quả của STEP 5 chỉ tồn tại trong một module tại
`<MODULE_ROOT>/content/temp/step5/`. **STEP 6 NEW** mới hoàn thiện liên kết
Knowledge, xuất vào `content/{quiz,interview,casestudy}/vi/` và dọn staging;
STEP 5 không import, không publish, không cleanup. Phần QA Knowledge
chuyên sâu của workflow cũ hiện thuộc STEP 6 NEW.

**STEP 5 NEW có thể bắt đầu ngay sau khi STEP 3 NEW hoàn thành**, kể cả khi
STEP 4 NEW chưa viết xong Knowledge hoặc đang chạy song song. Hai STEP dùng
phạm vi ghi riêng; STEP 5 chỉ cần Menu cấp 1 và metadata của module, không
đọc nội dung bài học hay phụ thuộc trạng thái `WRITTEN` của STEP 4.
**STEP 6 NEW chỉ được bắt đầu khi cả STEP 4 NEW và STEP 5 NEW đã QA PASS.**

- **Prime**: preflight module, chạy một script khởi tạo, lấy nguyên nội dung
  metadata, điều phối từng Phase/loại, QA/readback, checkpoint khi hợp lệ.
- **Worker**: ghi nội dung của **một loại trong một Phase** và cập nhật
  **duy nhất status của loại mình** sau khi readback QA thành công.
- **Một Worker xử lý toàn bộ group** của một loại ở Phase 4; không tách
  một group thành file/batch/Worker khác, không cần split/merge.
- NORMAL tối đa 3 Worker, SPECIAL theo N được người dùng chỉ định;
  ưu tiên Worker SLEEPING, không có hai writer cùng một loại.

## 0. Preflight — Prime

1. Đọc `GENERAL_AGENT_RULES.md`, toàn bộ `rules/`, tài liệu này và các file
   trong `worker/STEP_5_WORKER_NEW/` trước khi giao. Đối chiếu quyền ghi và
   trạng thái đang chạy; **không mở giao diện IDE để thao tác file**.
2. **Bắt buộc đồng bộ danh sách Phase 1 trước khi bắt đầu điều phối/giao Worker**
   (kể cả khi Prime khởi động lại). Từ root `learning-platform-data`, chạy:

   ```powershell
   python module-generate-agent/scripts/sync_step5_phase1.py
   python module-generate-agent/scripts/sync_step5_phase1.py --apply
   ```

   Lệnh đầu là dry-run; lệnh thứ hai áp dụng đồng bộ. Cả hai phải thành công;
   Prime đọc lại sáu file `module-generate-agent/temp/step5/phase1/`
   `{quiz,interview,casestudy}/{pending,completed}.yml` rồi mới chọn job.
   Script chỉ phân loại theo việc `content/temp/step5/raw/<type>.md` có nội
   dung không rỗng: có thì `completed.yml`, chưa có thì `pending.yml`.
   **`PHASE_1_COMPLETED` trong danh sách chỉ nghĩa là đã có file nội dung,
   không đồng nghĩa Worker đã hoàn tất readback hoặc Prime QA PASS.** Prime
   vẫn phải kiểm tra status Phase và QA thực tế trước khi công nhận kết quả
   hoặc giao Phase tiếp theo. Nếu script lỗi, danh sách xung đột hoặc có
   Worker đang ghi dở thì đối chiếu ownership/output, không giao trùng,
   không tự cập nhật `status/<type>.yml` thay Worker.
3. Xác định chính xác một `<MODULE_ROOT>` bên trong `learning-platform-data/module/`;
   `module_activate.json.isModule = true`, có `module-info.json`,
   `MODULE_LANGUAGE.VALUE` chứa `vi`. STEP 3 NEW phải hoàn thành và
   `content/knowledge/vi/menu-level-1-slug.yml` phải tồn tại, hợp lệ.
   **Không yêu cầu STEP 4 đã viết đủ Knowledge hay có `status: WRITTEN`.**
   QA/refactor Knowledge chuyên sâu và metadata sẽ tiến hành tại STEP 6 NEW.
4. Prime đọc các giá trị `SERVICE_NAME.VALUE`,
   `SERVICE_NAME_DESCRIBE.VALUE`, `SPECIAL_NOTE.VALUE` từ `module-info.json`.
   **Gửi nguyên nội dung của cả ba cho Worker**; `SPECIAL_NOTE` có thể rỗng
   hoặc nhiều dòng. Không chuyển file metadata cho Worker; Worker không được
   tự đọc `module-info.json`, `master.json` hoặc Sheets.
5. **Prime thiết lập working directory/scope của từng Worker là đúng
   `<MODULE_ROOT>` trước khi giao**. Đây là ràng buộc của môi trường agent,
   không phải một trường tự đoán. Nếu không thể bảo đảm Worker được gắn đúng
   module thì BLOCKER; không để Worker tự tìm module theo SERVICE_NAME.
6. Kiểm tra `content/temp/step5/` hiện tại nếu có, không xóa/reset bất cứ
   file nào đã được Worker viết. Không chạy workflow trực tiếp trong repo khác.

## 1. Prime khởi tạo bằng đúng một Python script

Từ root `learning-platform-data`:

```powershell
python script/module-generate/step5/generate-temp-file.py --module "<MODULE_LOCATION>" --dry-run
python script/module-generate/step5/generate-temp-file.py --module "<MODULE_LOCATION>"
```

Script chỉ **khởi tạo**; không tự tạo nội dung học thuật, không cập nhật status
sau Phase 0, không import, không chạy Worker. Script đọc
`content/knowledge/vi/menu-level-1-slug.yml` và tạo **9 file nền**, cộng
**ba file Related rỗng cho mỗi chương**:

```text
<MODULE_ROOT>/content/temp/step5/
├── raw/
│   ├── quiz.md
│   ├── interview.md
│   └── casestudy.md
├── format/
│   ├── quiz.yml
│   ├── interview.yml
│   └── casestudy.yml
├── status/
│   ├── quiz.yml
│   ├── interview.yml
│   └── casestudy.yml
└── readme-related/
    ├── overview/
    │   ├── quiz.yml
    │   ├── interview.yml
    │   └── casestudy.yml
    └── <chapter-slug>/
        ├── quiz.yml
        ├── interview.yml
        └── casestudy.yml
```

`raw`, `format` và mọi file `readme-related/<slug>/*.yml` ban đầu là
**file rỗng**, chờ Worker. Mỗi file
`status/<type>.yml` mới tạo chứa:

```yaml
status: Phase 0
```

Rerun script **không ghi đè nội dung hay trạng thái**; chỉ tạo file còn
thiếu khi xác minh an toàn. File lạ, đường dẫn symlink, trạng thái không
hợp lệ, danh sách chương/slug bị thay đổi, hoặc file đã tiến Phase nhưng
mất dữ liệu bắt buộc → BLOCKER.
Nếu Worker đã viết nội dung nhưng status chưa cập nhật, Prime cần yêu
cầu đúng Worker xác minh/readback trước khi tiếp tục; không reset để chạy lại.
Script không tự suy trạng thái từ file và không làm thay Worker.

## 2. Bảng công việc và quyền cập nhật

| Phase | Quiz | Interview | Case Study |
| --- | --- | --- | --- |
| 1 | Viết `raw/quiz.md`: MCQ A/B/C/D và đáp án đúng | Viết `raw/interview.md`: mỗi câu hỏi một dòng | Viết `raw/casestudy.md`: mỗi tình huống một dòng |
| 2 | Chuyển thành `format/quiz.yml` có group/schema đầy đủ | `format/interview.yml` có group/schema đầy đủ | `format/casestudy.yml` có group/schema đầy đủ |
| 3 | Điền đủ `answers[].explanation` cho A/B/C/D | Điền `questions[].knowledge` | Điền `cases[].resolve` và `cases[].knowledge` |
| 4 | **Không có** | Điền `questions[].answer` cho mọi group | Điền `cases[].answer` cho mọi group |

Phase 2 **tạo sẵn mọi field thuộc Phase 3/4 dưới dạng chuỗi rỗng** và
`index` số nguyên **0,1,2... trong từng group** cho mỗi câu/case, không
thêm/mất item. Phase 3/4 **chỉ cập nhật các giá trị được giao** trong YAML
tổng của loại mình; không sinh thêm file theo group hay ghi vào `raw`.

### Status — Worker sở hữu

| Loại | Chuỗi trạng thái hợp lệ |
| --- | --- |
| Quiz | `Phase 0 → Phase 1 → Phase 2 → Phase 3` (hoàn thành) |
| Interview / Case Study | `Phase 0 → Phase 1 → Phase 2 → Phase 3 → Phase 4` (hoàn thành) |

**Phase 5 (STEP 6 NEW):** Chỉ **Prime** sau khi QA Related toàn module,
merge vào ba YAML tổng và exact readback PASS mới nâng ba file status lên
`Phase 5`. Quiz chuyển Phase 3→5, Interview/Case Study Phase 4→5.
Worker chương không được sửa ba file status tổng.

- Chỉ Worker của loại/Phase hiện tại được sửa **một** file
  `status/<type>.yml`, **sau** khi hoàn tất output, QA và exact readback.
- Chỉ tăng **một Phase**, không nhảy Phase, không reset, không ghi thêm
  field/trạng thái khác. Nếu thất bại, **giữ nguyên Phase đã PASS** và
  báo BLOCKER; nội dung đang viết dở không được coi là hoàn tất.
- Worker nhận job đã ở Phase đích thì kiểm chứng file trước, nếu đầy đủ
  báo `UNCHANGED_ALREADY_COMPLETE`, không ghi lại.
- Prime QA độc lập file output + status mới trước khi giao Phase tiếp;
  Prime **không sửa status thay Worker**. Prime không chỉ tin báo cáo chat.

## 3. Quy tắc nội dung

### Phase 1 — nội dung thô Markdown

- **Interview:** một câu hỏi phỏng vấn trên mỗi dòng, không answer/knowledge.
- **Case Study:** một tình huống/vấn đề thực tế trên mỗi dòng, không giải pháp
  hoặc code/answer; không nhóm.
- **Quiz:** mỗi câu gồm câu hỏi, đúng bốn dòng `A.`/`B.`/`C.`/`D.`,
  một dòng `Đáp án đúng: X`, giữa hai câu là một dòng trống. Không nhóm,
  không YAML, không explanation. Giữ gate Quiz chống lộ đáp án: distractor
  hợp lý, một đáp án đúng duy nhất, độ dài/độ chi tiết cân đối, không cue
  hình thức, đáp án A/B/C/D phân bố gần đều và không pattern. Prime QA
  100% câu trước khi mở Phase 2.
- Cả ba chỉ dựa vào `SERVICE_NAME`, `SERVICE_NAME_DESCRIBE`,
  `SPECIAL_NOTE` Prime giao; không suy nguồn từ Google Sheets, Java hay
  Knowledge khác khi không được cấp. Không bịa API, kết quả thực thi.

### Phase 2 — cấu trúc YAML canonical

```yaml
# format/interview.yml — ví dụ một item
interviewQuestion:
  - groupID: 1
    groupName: "Nhóm"
    questions:
      - index: 0
        question: "Câu hỏi gốc?"
        knowledge: ""
        answer: ""
        readmeRelated:
          anchorList: []
```

```yaml
# format/casestudy.yml — ví dụ một item
caseStudy:
  - groupID: 1
    groupName: "Nhóm"
    cases:
      - index: 0
        situation: "Tình huống gốc"
        resolve: ""
        knowledge: ""
        answer: ""
        readmeRelated:
          anchorList: []
```

```yaml
# format/quiz.yml — ví dụ một item
quiz:
  - groupID: 1
    groupName: "Nhóm"
    questions:
      - index: 0
        question: "Câu hỏi gốc?"
        readmeRelated:
          anchorList: []
        answers:
          - { id: A, answer: "Lựa chọn A", explanation: "" }
          - { id: B, answer: "Lựa chọn B", explanation: "" }
          - { id: C, answer: "Lựa chọn C", explanation: "" }
          - { id: D, answer: "Lựa chọn D", explanation: "" }
        correctAnswerId: B
```

- `groupID` dương, liên tục 1..N, không trùng; `groupName` có ý nghĩa,
  không rỗng. Mỗi item có `index` số nguyên **0-based và liên tục trong
  group**, luôn khởi đầu từ 0 ở group mới, được tạo Phase 2 và bất biến
  ở Phase 3/4/5. Mỗi item có mặt **đúng một lần**, giữ nguyên nội dung/số
  lượng và thứ tự Phase 1 (kể cả khi được phân group).
- `answer` của **Interview/Case Study là chuỗi Markdown**; riêng Case Study Phase 4 phải là **ví dụ thực tế có thể thực hành được** theo đúng domain của module (xem chuẩn bên dưới). Mọi mã nguồn, cấu hình, script hay bảng thực hành đều nằm ngay trong `answer` bằng code fence/Markdown, không sinh field `code` hay `codes`. Quiz vẫn có
  `answers[].answer` là văn bản lựa chọn, **không phải** answer Phase 4.
- Mỗi câu/case có `readmeRelated: {anchorList: []}`; không điền ID,
  không thêm `apiRelated`, `readmeRelated.anchor` hoặc `.file`.
  `anchorList` được STEP 6 NEW xử lý theo Knowledge toàn module,
  lấy proposals từ `readme-related/<chapter-slug>/*.yml`.
- Phase 2 không tự điền các giá trị của Phase 3/4.

### Phase 3 và 4 — hoàn thiện, không thay đổi identity

Phase 3 đọc `format` đã PASS Phase 2 rồi chỉ điền `knowledge` (Interview);
`resolve` và `knowledge` (Case Study); bốn `explanation` (Quiz).
Phase 4 chỉ điền `answer` của Interview và Case Study, **một Worker mỗi
loại đọc/viết toàn bộ group vào đúng một YAML tổng** (xử lý và ghi lần lượt
theo từng cụm **1–2 group** để bảo toàn chất lượng đồng đều, không tách file
riêng per group). Nội dung `answer` của **Interview Phase 4** và **Case Study
Phase 4** phải tuân thủ chuẩn bên dưới; không bịa kết quả đã compile/run nếu
không thực thi thật. Không chỉnh `question`, `situation`, group,
`correctAnswerId`, choices, `index`, `readmeRelated`, hoặc field khác ngoài Phase.

#### Chuẩn trả lời dễ hiểu cho Interview Phase 4

- Mục tiêu là **người đọc hiểu ngay bản chất và vận dụng trả lời phỏng vấn
  được**, tránh viết thành khối văn đặc chữ hoặc chỉ liệt kê checklist khô
  khan mà thiếu giải thích.
- Mỗi `questions[].answer` nên theo khung **4 ý rõ ràng**:
  1. **Trả lời trực diện (1–2 câu mở đầu):** Nêu thẳng câu trả lời cốt lõi để
     người học nắm trọng tâm ngay trong vài giây đầu.
  2. **Giải thích cơ chế / so sánh rõ ràng:** Dựa trên `knowledge`, chia ý
     bằng tiêu đề ngắn, gạch đầu dòng hoặc **bảng so sánh** (khi câu hỏi yêu
     cầu phân biệt/so sánh).
  3. **Ví dụ minh họa ngắn gọn, cụ thể:** Khi câu hỏi liên quan cú pháp, API,
     cấu hình hoặc lỗi thực tế, đính kèm một ví dụ ngắn (code 3–10 dòng, cặp
     input → output hoặc tình huống cụ thể) giúp người học hình dung ngay; chỉ
     đủ minh họa bản chất, không kéo dài thành bài lab như Case Study.
  4. **Lưu ý thực tế / Trade-off / Bẫy phỏng vấn (1–2 ý chốt):** Chỉ rõ giới
     hạn áp dụng hoặc lỗi hiểu nhầm phổ biến mà người phỏng vấn thường hỏi xoáy
     (follow-up).
- **Chia lô 1–2 group khi viết:** Một Worker vẫn sở hữu toàn bộ `format/interview.yml`
  (không tách file per group), nhưng xử lý và ghi lần lượt từng cụm **1–2 group**
  vào cùng file tổng để không bị rút ngắn hay suy giảm chất lượng ở các group cuối.

#### Chuẩn thực hành bắt buộc cho Case Study Phase 4

- **Cấm viết kiểu "mở rộng `resolve`":** Không chấp nhận `answer` chỉ gồm
  văn xuôi gạch đầu dòng diễn giải lại `resolve` hoặc chèn vài dòng snippet
  rời rạc không chạy/không áp dụng được.
- **Bố cục tối thiểu 3 phần trong mỗi `answer`:**
  1. **Phân tích lỗi / Phản ví dụ:** Chỉ rõ nguyên nhân và input/cấu hình cụ
     thể làm phát sinh sự cố trong `situation`.
  2. **Hiện vật thực hành hoàn chỉnh (Runnable / Actionable Artifact):** Đủ
     ngữ cảnh để người học copy về chạy thử, đối chiếu trước/sau hoặc áp dụng
     trực tiếp theo đúng domain của module:
     - **Java Core, Paradigms & Thuật toán / CTDL** (`language/java/**`,
       `paradigm/**`, `computer-science/**`): chương trình Java thuần tự chạy
       độc lập (`public class ...` + `public static void main(String[] args)` +
       hàm kiểm tra/`AssertionError`, không phụ thuộc thư viện ngoài JDK). Với
       Thuật toán/CTDL, `main` phải dựng input thực tế cùng edge case làm phản
       ví dụ bị sai và khẳng định bản cài đặt chuẩn xử lý đúng.
     - **Spring Boot / Framework Java & Support** (`framework/**`,
       `support/**`): bộ mã nguồn thực tế đủ thả vào project chạy gồm cấu hình
       (`application.yml`/properties khi liên quan), đầy đủ class chính
       (`@Configuration`, `@Service`, `@RestController`, `@Repository`,
       `SecurityFilterChain`...) và lớp test kiểm chứng (`@SpringBootTest` /
       `@WebMvcTest` / JUnit 5 / `StepVerifier`) hoặc lệnh `curl` đối chiếu.
     - **Software Design, Architecture, Build & Code Quality**
       (`software-design/**`, `engineering/**`, `code-quality/**`): chương
       trình Java tự chạy minh họa Before -> After (tách interface/port/adapter)
       hoặc file cấu hình hoàn chỉnh (`build.gradle`, `pom.xml`, ArchUnit/rule
       config) kèm lệnh kiểm chứng (`./gradlew check`, `mvn verify`).
     - **Database, Data, Integration & API** (`database/**`, `data/**`,
       `integration/**`): script SQL/NoSQL chạy trọn vẹn (`CREATE TABLE` +
       `INSERT` dữ liệu mẫu + query sai/chậm vs query chuẩn + `EXPLAIN` hoặc
       kịch bản 2 session `T1`/`T2` tái hiện race/deadlock; kèm Java/JDBC/JPA
       khi sự cố ở tầng app), hoặc contract/schema hoàn chỉnh (`.proto`,
       GraphQL SDL, OpenAPI, `curl` đầy đủ header/body, producer/consumer code).
     - **DevOps, Cloud, Network, OS, Runtime, Observability & Security**
       (`devops/**`, `cloud/**`, `network`, `observability`, `operating-system`,
       `runtime`, `security`): cấu hình/manifest/pipeline hoàn chỉnh chạy hoặc
       validate được (`Dockerfile` multi-stage, Kubernetes YAML, CI/CD YAML,
       Terraform HCL, PromQL/alert rule, `nginx.conf`, lệnh CLI `docker` /
       `kubectl` / `jcmd` / `jfr` / `ss`...); với Security phải có cặp mã/cấu
       hình Before (vulnerable) -> After (fixed) kèm test/payload kiểm chứng.
     - **Quy trình & Vận hành thuần tổ chức (số ít)** (`incident-management`,
       `sli-slo-sla`, `capacity-planning`, `software-process` ngoài TDD/BDD):
       hiện vật thực hành cầm áp dụng ngay gồm bảng tính bằng số liệu cụ thể
       của `situation` (như Error Budget), Runbook theo mốc thời gian (`T+0`,
       `T+5m`...), mẫu alert/decision matrix hoặc checklist lệnh triage.
  3. **Cách kiểm chứng & thực hành mở rộng:** Nêu rõ lệnh biên dịch/chạy/test
     (`javac ... && java ...`, `./gradlew test`, `curl ...`, `docker build ...`)
     và 1–2 case biên để người học tự thử nghiệm.
- **Bảo toàn chất lượng trên file lớn & tối ưu tốc độ kiểm chứng:** Với
  `casestudy.yml` có nhiều group/case, Worker xử lý và ghi lần lượt từng
  cụm **1–2 group** vào cùng một file `format/casestudy.yml` (không tách file
  per group), tuyệt đối không rút gọn chất lượng ở các group sau.
  - Với **Java thuần / Thuật toán / CTDL**, nếu tự kiểm tra, khuyến nghị
    Worker **chỉ chạy kiểm chứng biên dịch nhanh `javac` một lượt ở phần
    cuối** sau khi viết đủ các group, tránh tự chạy vòng lặp thực thi `java`
    runtime quá nhiều lần trên hàng trăm case (trừ một số ít case biên phức
    tạp thực sự cần đối chứng).
  - Tương tự với **Spring Boot / Framework Java**, Worker chỉ kiểm tra **tính
    đúng tĩnh của cấu trúc, annotation, chữ ký API và class test** (cùng
    `yaml.safe_load`), **không tự dựng project Maven/Gradle hay boot Spring
    context/runtime test** lặp đi lặp lại cho từng case gây chậm và tốn quota.
  - Khi QA Phase 4, Prime kiểm chứng `casestudy.yml` đạt chuẩn hiện vật thực
    hành theo đúng domain (với Java thuần/Thuật toán bắt buộc có chương trình
    Java đầy đủ `class` + `main`/test, không rơi về văn xuôi mở rộng
    `resolve`; khuyến nghị chạy kiểm tra biên dịch `javac` khi môi trường có
    JDK).

## 4. Prime → Worker và tiến trình

Prime pre-bind **đúng module root** trong môi trường Worker. Mọi đường dẫn
file dưới đây là **tương đối so với module root đã xác minh**, nằm ngay
trong file Worker riêng; không cần thêm file metadata hay Sheet range.
Mỗi lượt giao trong Phase 1 **và Phase 2** chỉ có:

```text
SERVICE_NAME=<nội dung thực>
SERVICE_NAME_DESCRIBE=<nội dung thực>
SPECIAL_NOTE=<nguyên văn, có thể rỗng hoặc nhiều dòng>
INSTRUCTIONS=<DATA_ROOT>/module-generate-agent/worker/STEP_5_WORKER_NEW/<EXACT_WORKER_FILE>.md
```

Phase 3/4 cũng có thể dùng cùng handoff. Phải truyền toàn văn nguyên
vẹn của `SPECIAL_NOTE` với ranh giới rõ nếu nhiều dòng; không coi nội dung
note là quyền ghi mở rộng. Một Worker chỉ đọc/ghi các file được mô tả
trong file hướng dẫn tương ứng. Không giao cùng một loại cho hai Worker
đang ACTIVE.

**Barrier theo Phase:** Prime giao ba job Phase 1, chờ đủ Worker release
và QA cả ba loại rồi mới mở Phase 2; tương tự Phase 2 → 3. Phase 3
hoàn tất Quiz; sau QA ba loại ở Phase 3 mới mở Phase 4 cho Interview,
Case Study (hai job, mỗi loại một Worker). Sau từng đợt, Prime đọc lại
file status và nội dung thực, so identity, enum/trạng thái, không có
field sai Phase, không mất câu/case, không writer đồng thời.

Nếu lỗi giữa WRITE và status: giữ trạng thái cũ, bảo toàn mọi byte đã
viết, giao **đúng owner** readback/reconcile, không tạo lại file hay
tự suy Phase. Nếu đã có dữ liệu tác giả khác, phát hiện conflict thay vì
overwrite. Không tự giảm chất lượng Quiz để đạt tiến độ.

## 5. Hoàn thành STEP 5 NEW

Prime kiểm chứng:

1. `raw/*.md` cả ba loại không rỗng, đúng định dạng Phase 1; Quiz
   qua gate chất lượng toàn bộ.
2. `format/*.yml` cả ba loại parse được, đủ group/item, `index` 0-based
   liên tục trong group, bảo toàn
   nội dung, `readmeRelated.anchorList` vẫn `[]`, không có field ngoài schema.
3. Quiz: mọi `explanation` không rỗng và `status/quiz.yml` =
   `status: Phase 3`. Interview và Case Study: mọi `knowledge`,
   `resolve` (Case Study) và `answer` không rỗng; riêng Case Study đạt chuẩn
   ví dụ thực tế có thể thực hành được đúng domain (không chỉ là văn xuôi mở
   rộng `resolve`); hai status = `Phase 4`.
4. Worker đều release ownership, không BLOCKER; exact readback của
   các file; dữ liệu tạm thuộc một module duy nhất.

Prime báo `MODULE_LOCATION`, `TOTAL_GROUPS`/`TOTAL_ITEMS` theo loại,
`RAW_QA`, `FORMAT_QA`, `QUIZ_ANSWER_LEAK_QA`, `PHASE_STATUS`,
`SEMANTIC_DIFF_QA`, `READBACK`, `WORKER_OWNERSHIP`, `BLOCKERS`.
Sau toàn bộ gate STEP 5 PASS, nếu STEP 4 NEW cũng đã hoàn thành thì
checkpoint `module-info.json.CURRENT_STEP.VALUE = "5"` khi quy trình NEW
cho phép. Nếu STEP 4 còn đang chạy, **giữ nguyên status Phase và staging
STEP 5, báo STEP 5 đã PASS nhưng hoãn checkpoint**; sau khi STEP 4 PASS,
Prime xác minh lại các gate STEP 5 rồi mới checkpoint `"5"`.
Không ghi `master.json`/Sheet J3 theo workflow khác, không ghi lùi.

**Không xuất assessment chính thức, không điền Knowledge IDs, không xóa
`content/temp/step5`, không chạy STEP 6/8, không commit/push hoặc ghi DB.**
STEP 6 NEW đọc format YAML theo schema mới, liên kết Knowledge theo
`(type,groupID,index)`, Prime nâng Phase 5, xuất dữ liệu cuối rồi cleanup
có kiểm chứng. Những downstream cũ phụ thuộc field `code`/`codes` riêng cần đọc từ chuỗi
Markdown `answer` theo schema mới; mọi Case Study Phase 4 đều phải có hiện
vật thực hành đúng domain (chương trình Java chạy được cho Java/Thuật toán,
code Spring Boot + test cho Spring, hoặc SQL/manifest/runbook thực hành cho
các domain tương ứng).
