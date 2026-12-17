# Chia dữ liệu theo người nói hoặc phiên thu để tránh rò rỉ

> **Chương:** Biểu diễn âm thanh  
> **Mô-đun:** AI_DEEP_LEARNING

Trong bài toán âm thanh, một bản ghi thường được cắt thành nhiều đoạn ngắn (audio segments) để tạo batch huấn luyện. Các đoạn này có thể cùng đến từ một người nói, cùng một phiên thu, cùng một micro hoặc thậm chí chồng lấn thời gian trên cùng file gốc. Nếu chia ngẫu nhiên từng đoạn vào train, validation và test, những dấu hiệu đặc trưng của người nói hoặc môi trường thu có thể xuất hiện ở cả ba tập. Mô hình khi đó đạt điểm cao nhờ nhận ra nguồn ghi âm đã gặp, thay vì học đặc trưng cần tổng quát hóa.

Đây là **data leakage (rò rỉ dữ liệu)** do cách chia tập. Trong học máy âm thanh, đơn vị cần được giữ cùng một split thường không phải là đoạn âm thanh riêng lẻ, mà là **người nói (speaker), phiên thu (session), bản ghi gốc (recording), hoặc một nhóm nguồn liên quan**. Chọn nhóm nào phụ thuộc vào câu hỏi triển khai: mô hình sẽ gặp người nói mới, phiên thu mới, thiết bị mới hay chỉ gặp utterance mới của những người đã biết?

Bài học này trình bày cách xác định đơn vị split, phân biệt speaker-independent và session-independent evaluation, dùng group-aware splitting, kiểm tra trùng lặp và đo chất lượng theo nhóm. Ta cũng xem các trường hợp đặc biệt như speaker recognition, hội thoại nhiều người nói, augmentation và dữ liệu có nhiều phiên thu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao random split ở cấp segment có thể làm kết quả đánh giá lạc quan.
2. Phân biệt leakage theo speaker, session, recording, utterance và thiết bị thu.
3. Chọn cách chia dữ liệu phù hợp với mục tiêu deployment.
4. Dùng GroupKFold, GroupShuffleSplit hoặc StratifiedGroupKFold để giữ các nhóm tách biệt.
5. Kiểm tra speaker/session/recording overlap sau khi split.
6. Xử lý dữ liệu nhiều người nói, nhiều corpus và các segment được tạo từ cùng file gốc.
7. Tránh leakage trong preprocessing, augmentation, feature normalization và checkpoint selection.
8. Báo cáo metric và confidence interval ở cấp speaker/session khi phù hợp.

## 1. Rò rỉ dữ liệu trong bài toán âm thanh

### 1.1. Vì sao các segment không độc lập?

Một file ghi âm dài có thể được chia thành các cửa sổ 2–10 giây. Các cửa sổ từ cùng file thường chia sẻ:
- Giọng nói, cao độ, âm sắc và cách phát âm của cùng người nói.
- Micro, sound card, codec, gain và khoảng cách tới micro.
- Tiếng ồn nền, tiếng vang và đặc điểm căn phòng.
- Điều kiện phiên thu như thời gian, vị trí, người phỏng vấn hoặc kịch bản đọc.
- Nội dung câu nói, nếu các cửa sổ chồng lấn hoặc nằm gần nhau.

Nếu một phần cửa sổ vào train và phần còn lại vào test, mô hình có thể tận dụng các dấu hiệu này. Chẳng hạn, mô hình nhận diện cảm xúc có thể học tiếng quạt nền tương ứng với một nhãn trong một phiên thu; mô hình nhận diện người nói có thể ghi nhớ âm sắc hoặc kênh thu của chính người đó.

### 1.2. Ví dụ leakage do chia segment ngẫu nhiên

Giả sử một người nói có một file dài 10 phút, được cắt thành 100 segment:

| Nguồn | Số segment | Train | Validation | Test |
| --- | ---: | ---: | ---: | ---: |
| Speaker A, Session 1 | 100 | 70 | 15 | 15 |

Một random split 70/15/15 có thể đặt các segment của cùng người nói và cùng phiên thu vào cả ba tập. Điểm test lúc này trả lời câu hỏi “mô hình làm tốt đến đâu trên các đoạn khác của nguồn ghi âm đã xuất hiện?”, chứ chưa trả lời “mô hình có tổng quát hóa sang người nói hoặc phiên thu mới không?”.

Nếu 100 segment đến từ cùng file, ngay cả khi không chồng lấn, chúng vẫn chia sẻ nhiều đặc điểm thu âm. Nếu segment chồng lấn, train và test thậm chí có thể chứa những mẫu waveform gần như giống nhau.

### 1.3. Leakage có thể làm sai kết luận như thế nào?

- Validation loss thấp bất thường vì validation chứa nguồn thu đã thấy trong train.
- Test accuracy cao nhưng giảm mạnh khi triển khai ở phòng thu, micro hoặc người nói mới.
- Mô hình phân biệt nhãn bằng speaker identity hoặc recording channel thay vì đặc trưng âm thanh mục tiêu.
- Hyperparameter được chọn dựa trên validation đã bị nhiễm, khiến cả quá trình lựa chọn mô hình lệch.
- Confidence interval quá hẹp nếu xem hàng nghìn segment tương quan như hàng nghìn quan sát độc lập.

Điểm đánh giá cao không tự chứng minh có leakage. Cần kiểm tra metadata, thiết kế split và các dấu hiệu shortcut trước khi kết luận.

## 2. Xác định đơn vị cần giữ cùng một split

Dữ liệu âm thanh thường có cấu trúc phân cấp:

```text
Corpus / nguồn dữ liệu
  └── Người nói (speaker)
        └── Phiên thu (session)
              └── Bản ghi (recording)
                    └── Utterance
                          └── Segment / window
```

Không phải dataset nào cũng có đủ các cấp này. Một recording có thể gồm nhiều speaker; một session có thể có nhiều recording; một speaker có thể xuất hiện ở nhiều session.

**Quy tắc:** chọn đơn vị nhóm theo nguồn phụ thuộc mà mô hình cần tổng quát hóa khỏi, rồi giữ mọi mẫu thuộc cùng đơn vị trong một split.

### 2.1. Chọn theo mục tiêu triển khai

| Mục tiêu đánh giá | Nhóm nên giữ cùng split | Có thể trùng giữa train và test? |
| --- | --- | --- |
| Nhận dạng cảm xúc trên người nói chưa gặp | Speaker | Không trùng speaker; session/recording của speaker test cũng phải tách khỏi train |
| Nhận dạng tiếng nói trên người nói mới | Speaker | Không trùng speaker; recording phải thuộc speaker tương ứng |
| ASR trên người nói đã biết nhưng phiên thu mới | Session hoặc recording | Speaker có thể trùng nếu đúng deployment |
| Speaker verification với danh tính chưa gặp | Speaker ở cấp train-vs-evaluation | Enrollment và probe cùng speaker test nhưng dùng recording/session tách biệt |
| Speaker identification closed-set | Recording/session | Speaker phải xuất hiện trong train và test vì lớp danh tính đã biết |
| Phân loại âm thanh môi trường ở địa điểm mới | Site/location hoặc recording session | Không trùng site/session nếu mục tiêu là site mới |
| Phát hiện sự kiện âm thanh trong cùng hệ thống thu | Recording/source file | Không để segment của cùng file đi qua nhiều split |

Cách chia đúng không có nghĩa mọi ID đều phải khác nhau trong mọi bài toán. Điều quan trọng là split mô phỏng đúng tình huống triển khai.

### 2.2. Speaker-independent evaluation

Trong đánh giá **speaker-independent**, speaker ở test không được xuất hiện trong train hoặc validation. Cách này phù hợp khi triển khai cần hoạt động với người nói chưa từng gặp, ví dụ:
- Nhận diện cảm xúc hoặc trạng thái giọng nói trên người dùng mới.
- Nhận dạng từ/câu trong môi trường người nói đa dạng.
- Phân loại accent hoặc đặc trưng giọng nói cần tổng quát hóa sang speaker mới.
- Học embedding giọng nói rồi đánh giá trên danh tính chưa dùng để huấn luyện.

Speaker-independent không đồng nghĩa session-independent một cách tự động. Nếu test speaker chưa từng xuất hiện trong train thì session của speaker đó cũng mới đối với train, nhưng session có thể chứa nhiều người nói và tạo các ràng buộc nhóm bổ sung.

### 2.3. Session-independent evaluation

Trong đánh giá **session-independent**, các phiên thu phải tách biệt, nhưng một speaker có thể xuất hiện ở cả train và test nếu mục tiêu là đánh giá trên phiên mới của người đã biết.

Ví dụ, một speaker ghi âm vào buổi sáng và buổi chiều:
- Train dùng Session 1.
- Validation dùng Session 2.
- Test dùng Session 3.

Mô hình phải chịu được thay đổi về micro, vị trí, tiếng ồn, cảm xúc, trạng thái giọng nói hoặc điều kiện thu giữa các phiên.

Nếu mục tiêu triển khai là người nói mới, session-independent nhưng cho phép speaker overlap chưa đủ nghiêm ngặt.

### 2.4. Speaker recognition là trường hợp cần phân biệt rõ

Với **speaker identification closed-set**, lớp dự đoán là danh tính speaker đã biết. Vì thế cùng speaker phải xuất hiện trong train và test; điều cần tách thường là recording/session để đo khả năng nhận dạng trên mẫu thu mới của danh tính đã biết.

Với **speaker verification hoặc open-set speaker embedding**, mô hình cần đánh giá trên speaker chưa dùng để huấn luyện embedding. Speaker của train và evaluation phải tách nhau; trong evaluation, enrollment và probe có thể thuộc cùng một speaker nhưng phải dùng các recording/session riêng để tránh so sánh các bản sao hoặc đoạn chồng lấn.

Không nên dùng một split duy nhất cho hai mục tiêu này rồi gọi chung là “speaker-independent”. Hãy mô tả rõ protocol, tập speaker và cách tạo cặp enrollment/probe.

## 3. Chọn nhóm ở cấp speaker, session hay recording?

### 3.1. Speaker ID

Dùng `speaker_id` làm group key khi câu hỏi là tổng quát hóa sang speaker mới. Tất cả segment, utterance và recording của một speaker phải ở cùng split.

ID cần được namespace nếu dataset ghép từ nhiều corpus. Ví dụ `speaker_id=001` trong corpus A có thể không phải người `speaker_id=001` trong corpus B. Tạo khóa như `(corpus_id, speaker_id)` thay vì dùng ID thô.

### 3.2. Session ID

Dùng `session_id` làm group key khi đánh giá khả năng tổng quát hóa sang phiên thu mới. Một session nên đại diện cho một lần thu có điều kiện chung đủ rõ: cùng buổi ghi, setup thiết bị, địa điểm hoặc kịch bản.

Nếu session ID chỉ duy nhất trong từng corpus, tạo khóa `(corpus_id, session_id)`. Nếu ID chỉ duy nhất trong từng speaker, cần tạo một acquisition-event ID thực sự dùng chung cho tất cả speaker cùng phiên; không gộp speaker vào khóa session khi một session có nhiều người nói.

### 3.3. Recording ID hoặc source file ID

Nếu một file gốc được chia thành nhiều utterance/segment, hãy giữ toàn bộ hậu duệ của file đó cùng split. Điều này đặc biệt quan trọng khi:
- Các cửa sổ overlap.
- Một câu được cắt thành nhiều đoạn.
- Có nhiều feature cache được tạo từ cùng waveform.
- Một recording được resample, lọc hoặc augment thành nhiều bản sao.

Ngay cả khi không yêu cầu speaker-independent, việc tách theo recording thường là mức tối thiểu để tránh cùng nguồn waveform xuất hiện ở hai split.

### 3.4. Site, thiết bị và điều kiện thu

Nếu mô hình sẽ được triển khai tại site hoặc thiết bị mới, có thể cần group theo `site_id`, `device_id`, `room_id` hoặc đợt thu. Tuy nhiên, các biến này có thể gắn chặt với speaker và label. Cần xác định rõ biến nào là nuisance factor muốn tổng quát hóa khỏi.

Không nên nhóm theo mọi metadata cùng lúc một cách máy móc. Nếu mỗi speaker chỉ được ghi ở một site, giữ speaker disjoint có thể tự động giữ site disjoint; nếu mỗi site có nhiều speaker và speaker đi qua nhiều site, ràng buộc khác đi.

## 4. Thiết kế split trước khi tạo segment

Một pipeline an toàn nên thực hiện theo thứ tự:

1. Tạo manifest ở cấp nguồn gốc: speaker, session, recording, label và đường dẫn file.
2. Xác định group key theo mục tiêu deployment.
3. Chia manifest nguồn thành train/validation/test.
4. Kiểm tra không có group hoặc source recording giao nhau ngoài chủ đích.
5. Tạo segment/cửa sổ bên trong từng split.
6. Tạo augmentation chỉ từ train; mọi bản augment giữ lại ID của source gốc.
7. Fit preprocessing có tham số trên train; áp dụng đã fit lên validation/test.
8. Chọn checkpoint bằng validation; chỉ đánh giá test sau khi protocol được khóa.

```mermaid
flowchart TD
    A[Raw audio + source metadata] --> B[Manifest: speaker/session/recording]
    B --> C[Choose deployment target and group key]
    C --> D[Group-aware train/validation/test split]
    D --> E[Audit group and source overlap]
    E --> F[Segment audio within each split]
    F --> G[Augment train only]
    G --> H[Fit preprocessing on train]
    H --> I[Train and select checkpoint on validation]
    I --> J[Final evaluation on held-out test groups]
```

Nếu cắt segment trước rồi split ngẫu nhiên, có thể đã tạo leakage ngay ở bước đầu. Segment trước vẫn có thể được tạo để lập manifest, nhưng mỗi segment phải giữ `source_recording_id`, `speaker_id` và `session_id` để split theo nhóm nguồn, không theo hàng dữ liệu độc lập.

## 5. Group-aware splitting trong Python

### 5.1. Chuẩn bị manifest

Một manifest có thể chứa một hàng cho mỗi utterance hoặc recording:

| path | label | corpus_id | speaker_id | session_id | recording_id |
| --- | --- | --- | --- | --- | --- |
| audio/a01.wav | happy | A | spk_01 | s01 | rec_001 |
| audio/a02.wav | neutral | A | spk_01 | s02 | rec_017 |
| audio/b01.wav | sad | A | spk_02 | s01 | rec_002 |
| audio/c01.wav | happy | B | spk_01 | s03 | rec_101 |

Trong ví dụ, `speaker_id=spk_01` ở hai corpus có thể là hai người khác nhau. Vì vậy group key phải bao gồm corpus nếu ID không có tính duy nhất toàn cục. Giả sử `session_id` và `recording_id` là ID duy nhất trong mỗi corpus; với session nhiều người nói, cùng session phải có cùng ID cho mọi speaker tham gia.

```python
import pandas as pd

meta = pd.read_csv("audio_manifest.csv")

required = [
    "path",
    "label",
    "corpus_id",
    "speaker_id",
    "session_id",
    "recording_id",
]

missing_columns = sorted(set(required) - set(meta.columns))
if missing_columns:
    raise ValueError(f"Thiếu cột metadata: {missing_columns}")

id_columns = [
    "corpus_id",
    "speaker_id",
    "session_id",
    "recording_id",
]
if meta[["path", "label"] + id_columns].isna().any().any():
    raise ValueError("Metadata nguồn không được để trống")

# ID được namespace để tránh trùng mã giữa các corpus.
meta["speaker_group"] = (
    meta["corpus_id"].astype(str)
    + "::"
    + meta["speaker_id"].astype(str)
)
# session_id phải đại diện cùng acquisition event cho mọi speaker trong session.
meta["session_group"] = (
    meta["corpus_id"].astype(str)
    + "::"
    + meta["session_id"].astype(str)
)
meta["recording_group"] = (
    meta["corpus_id"].astype(str)
    + "::"
    + meta["recording_id"].astype(str)
)

print(meta.head())
```

Nếu dataset không có session ID đáng tin cậy, hãy ghi rõ session chưa được kiểm soát và ít nhất group theo recording/source file. Không biến giá trị thiếu thành chuỗi `"nan"` rồi coi đó là một nhóm hợp lệ: các mẫu thiếu ID có thể vô tình bị gom chung hoặc rò rỉ mà không được phát hiện.

### 5.2. StratifiedGroupKFold

`StratifiedGroupKFold` cố gắng giữ tỷ lệ lớp gần giống nhau giữa các fold đồng thời không chia một group ra nhiều fold. Đây là lựa chọn hữu ích cho phân loại cảm xúc, sự kiện âm thanh hoặc nhãn khác khi mỗi speaker có thể có nhiều nhãn.

Ví dụ speaker-independent:

```python
from sklearn.model_selection import StratifiedGroupKFold

group_col = "speaker_group"

if meta[group_col].isna().any():
    raise ValueError("Group ID bị thiếu")

splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

train_val_idx, test_idx = next(
    splitter.split(
        meta,
        y=meta["label"],
        groups=meta[group_col],
    )
)

train_val = meta.iloc[train_val_idx].reset_index(drop=True)
test = meta.iloc[test_idx].reset_index(drop=True)

inner_splitter = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=43,
)

train_idx, val_idx = next(
    inner_splitter.split(
        train_val,
        y=train_val["label"],
        groups=train_val[group_col],
    )
)

train = train_val.iloc[train_idx].reset_index(drop=True)
val = train_val.iloc[val_idx].reset_index(drop=True)
```

Với 5 fold, cách lấy một fold test và một fold validation từ phần train còn lại tạo tỷ lệ xấp xỉ 64% train, 16% validation, 20% test. Tỷ lệ thực tế phụ thuộc số group và phân bố nhãn; group-aware split thường không thể bảo đảm tỷ lệ chính xác như random split ở cấp sample.

Đối với session-independent, đổi `group_col` thành `"session_group"`. Cần kiểm tra thêm recording group để chắc chắn một file gốc không bị chia qua các tập.

**Lưu ý quan trọng:** `StratifiedGroupKFold` chỉ cố gắng cân bằng `label`. Nếu label chính là speaker ID và group cũng là speaker ID, mỗi group chỉ có một class; bài toán closed-set và speaker-independent đang mâu thuẫn. Không dùng split này để giả vờ đánh giá closed-set speaker identification trên những speaker hoàn toàn chưa có lớp đầu ra trong train.

### 5.3. Kiểm tra group overlap sau khi split

Không chỉ tin vào splitter; luôn kiểm tra kết quả bằng assertion:

```python
def assert_disjoint_groups(parts, group_col):
    names = list(parts)

    for i, left_name in enumerate(names):
        left_groups = set(parts[left_name][group_col].dropna())

        for right_name in names[i + 1:]:
            right_groups = set(
                parts[right_name][group_col].dropna()
            )
            overlap = left_groups & right_groups

            if overlap:
                raise AssertionError(
                    f"{group_col} overlap giữa {left_name} "
                    f"và {right_name}: {sorted(overlap)[:5]}"
                )


splits = {
    "train": train,
    "validation": val,
    "test": test,
}

assert_disjoint_groups(splits, "speaker_group")
assert_disjoint_groups(splits, "recording_group")
```

Nếu đang dùng speaker-independent, kiểm tra speaker và recording. Nếu session-independent, kiểm tra session và recording; speaker overlap có thể được phép nhưng phải ghi rõ là có chủ đích.

### 5.4. Kiểm tra phân bố lớp và số group

Group split có thể khiến một số lớp thiếu ở validation/test, đặc biệt khi một lớp chỉ xuất hiện ở một vài speaker. Hãy kiểm tra:

```python
def summarize_split(frame, name, group_col):
    print(f"\n{name}")
    print("Samples:", len(frame))
    print("Groups:", frame[group_col].nunique())
    print("Speakers:", frame["speaker_group"].nunique())
    print("Sessions:", frame["session_group"].nunique())
    print("Labels:")
    print(frame["label"].value_counts(normalize=True).sort_index())


for name, frame in splits.items():
    summarize_split(frame, name, group_col)

all_labels = set(meta["label"])
for name, frame in splits.items():
    missing = all_labels - set(frame["label"])
    print(name, "missing labels:", sorted(missing))
```

`StratifiedGroupKFold` cân bằng gần đúng, không bảo đảm mọi lớp có trong mọi fold. Nếu một nhãn chỉ xuất hiện ở một speaker, không thể vừa giữ speaker disjoint vừa có nhãn đó ở cả train và test. Cần thêm dữ liệu từ nhiều group, gộp lớp theo cơ sở chuyên môn hoặc điều chỉnh mục tiêu đánh giá.

## 6. Khi cần tách đồng thời speaker và session

Một số nghiên cứu muốn bảo đảm:
- Speaker trong test không xuất hiện ở train.
- Session trong test không xuất hiện ở train.
- Recording gốc không xuất hiện ở nhiều split.

Đây là ràng buộc mạnh hơn việc chỉ chọn một cột group. Nếu một speaker xuất hiện ở nhiều session và mỗi session chứa nhiều speaker, các ràng buộc có thể liên kết nhiều bản ghi thành một mạng nhóm.

### 6.1. Vì sao có thể xuất hiện một nhóm liên thông rất lớn?

Hãy xem mỗi speaker và session là một nút trong đồ thị hai phía. Mỗi recording tạo một cạnh nối speaker với session. Nếu hai recording chia sẻ speaker hoặc session, chúng phải ở cùng split khi yêu cầu cả hai ID không giao nhau.

Nếu đồ thị liên thông thành một thành phần duy nhất, không thể tạo train/test disjoint theo cả speaker lẫn session từ dataset hiện tại. Đây là giới hạn thiết kế dữ liệu, không phải lỗi của thuật toán split.

### 6.2. Tạo connected component làm group

Với manifest mà mỗi hàng gắn một speaker và một session, có thể tạo thành phần liên thông bằng union-find:

```python
def add_component_groups(frame, columns):
    parent = {}

    def find(item):
        parent.setdefault(item, item)
        if parent[item] != item:
            parent[item] = find(parent[item])
        return parent[item]

    def union(left, right):
        root_left = find(left)
        root_right = find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    row_keys = []

    for row in frame[columns].itertuples(index=False, name=None):
        if any(pd.isna(value) for value in row):
            raise ValueError("Không thể tạo component khi ID bị thiếu")

        keys = [
            f"{column}={value}"
            for column, value in zip(columns, row)
        ]

        for key in keys:
            find(key)

        for key in keys[1:]:
            union(keys[0], key)

        row_keys.append(keys[0])

    return [find(key) for key in row_keys]


meta["speaker_session_component"] = add_component_groups(
    meta,
    ["speaker_group", "session_group"],
)
print(
    "Connected components:",
    meta["speaker_session_component"].nunique(),
)
```

Sau đó dùng `speaker_session_component` làm group trong `GroupKFold` hoặc `StratifiedGroupKFold`, đồng thời xác minh speaker/session overlap bằng assertion. Nếu chỉ có một hoặc rất ít component, không thể tạo nhiều split độc lập có ý nghĩa.

Trong thực tế, nếu cần tách cả speaker và session, hãy thiết kế thu thập dữ liệu có nhiều speaker độc lập ở nhiều session, hoặc tổ chức một test collection riêng. Không nên chia nhỏ một component chỉ để đạt tỷ lệ 80/10/10.

## 7. Dữ liệu hội thoại nhiều người nói

Một session hội thoại có thể chứa nhiều speaker. Nếu chỉ group theo speaker, các utterance của speaker A và B trong cùng một session có thể rơi vào hai split khác nhau, làm tiếng ồn phòng, micro hoặc nội dung hội thoại rò rỉ.

Cần xác định mục tiêu:
- Nếu cần speaker mới trong điều kiện phòng thu đã biết, có thể split theo speaker nhưng phải kiểm tra session overlap và thừa nhận điều kiện thu được chia sẻ.
- Nếu cần session mới, giữ toàn bộ session và mọi speaker trong session cùng split.
- Nếu cần cả speaker mới lẫn session mới, dùng ràng buộc liên thông hoặc thiết kế collection độc lập.

Với diarization, các đoạn hội thoại cùng recording thường phải ở cùng split vì các speaker turn, âm học phòng và overlap speech liên quan chặt chẽ. Nếu một recording có nhiều speaker, đừng gán toàn recording cho từng speaker rồi vô tình tạo hai bản sao cùng file ở hai tập.

## 8. Leakage từ augmentation và preprocessing

### 8.1. Augmentation phải theo sau split

Các phép biến đổi thường gặp:
- Additive noise.
- Room impulse response/reverberation.
- Speed perturbation.
- Pitch shift.
- Gain change.
- Codec simulation.
- SpecAugment trên spectrogram.

Hãy chia nguồn gốc trước, sau đó chỉ tạo biến thể augmentation từ train. Nếu tạo nhiều bản augment trước rồi random split, các bản của cùng waveform có thể xuất hiện ở train và test.

Mọi augmented sample phải giữ metadata như:
- `source_recording_id`
- `source_utterance_id`
- `speaker_id`
- `session_id`
- `augmentation_recipe`
- `parent_sample_id`

Validation/test có thể dùng preprocessing xác định giống deployment; không áp dụng augmentation ngẫu nhiên để làm metric khó diễn giải trừ khi đó là protocol robustness được định nghĩa riêng.

### 8.2. Fit thống kê trên train

Các phép preprocessing có tham số học từ tập dữ liệu cần fit trên train:
- Mean/std chuẩn hóa feature toàn corpus.
- Global cepstral mean and variance normalization (CMVN).
- PCA hoặc feature selection.
- Imputation các giá trị thiếu.
- Threshold hoặc calibration được chọn theo dữ liệu.
- Vocabulary/label mapping nếu được học từ corpus.

Sau đó dùng cùng tham số đã fit để transform validation/test. Nếu tính mean/std trên toàn bộ dữ liệu trước split, thống kê test đã ảnh hưởng vào pipeline train dù không dùng nhãn test.

Chuẩn hóa riêng từng utterance bằng thống kê của chính utterance đó là một phép biến đổi per-sample; nó không tự động là leakage xuyên split. Tuy nhiên, cần xác định đây có đúng cách triển khai thực tế không và không dùng thông tin từ các utterance khác trong test.

### 8.3. Pretrained models và external data

Nếu dùng encoder âm thanh pretrained, cần ghi rõ nguồn checkpoint và dữ liệu pretraining nếu biết. Một speaker hoặc recording trong benchmark có thể đã xuất hiện trong corpus pretraining công khai. Đây là contamination từ pretraining, khác với leakage do split nội bộ nhưng cũng có thể làm đánh giá lạc quan.

Không phải lúc nào cũng có thể xác minh đầy đủ dữ liệu pretraining. Hãy mô tả giới hạn, dùng benchmark/test collection mới khi cần và tránh tuyên bố generalization tuyệt đối nếu chưa kiểm tra contamination.

## 9. Phát hiện duplicate và near-duplicate audio

Ngoài group IDs, nên kiểm tra bản ghi trùng:
- Hash file để phát hiện byte-identical files.
- So sánh waveform sau khi chuẩn hóa sample rate/channel khi nghi ngờ cùng audio được lưu ở định dạng khác.
- Dùng acoustic fingerprint hoặc embedding để tìm near-duplicate.
- Kiểm tra segment overlap theo timestamp/source file.
- Kiểm tra transcript giống nhau nếu cùng câu được đọc nhiều lần; transcript giống nhau không tự chứng minh waveform trùng.

Không nên tự động xóa mọi cặp embedding gần nhau: cùng một câu hoặc cùng người nói có thể tạo embedding gần nhưng là bản ghi hợp lệ khác. Hãy dùng kết quả phát hiện để review metadata/source, rồi quyết định theo protocol.

Ví dụ hash file:

```python
import hashlib


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


meta["audio_sha256"] = meta["path"].map(sha256_file)

duplicate_hashes = (
    meta.groupby("audio_sha256")
    .filter(lambda group: len(group) > 1)
)

print("Rows in exact-duplicate groups:", len(duplicate_hashes))
```

Hash chỉ phát hiện file có bytes giống nhau. Nếu cùng waveform được resample, đổi encoding hoặc cắt thành segment khác, hash không còn giống; cần thêm kiểm tra fingerprint, metadata và timestamp.

## 10. Đánh giá theo nhóm, không chỉ theo segment

### 10.1. Metric phù hợp với tác vụ

| Tác vụ | Metric thường dùng |
| --- | --- |
| Speech recognition | WER, CER, có thể báo theo speaker/session |
| Emotion hoặc paralinguistic classification | UAR, macro-F1, balanced accuracy, per-class recall |
| Speaker verification | EER, minDCF, ROC-AUC hoặc metric theo protocol |
| Speaker identification closed-set | Accuracy, macro-F1, confusion matrix |
| Acoustic event classification | Macro-F1, mAP hoặc event-based F-score |
| Voice activity detection | Frame-level F1, precision/recall, segment-level metric |

Chọn metric theo mục tiêu và phân bố lớp. Accuracy có thể bị chi phối bởi lớp phổ biến; UAR/macro-F1 hữu ích khi số lượng mẫu mỗi lớp không cân bằng.

### 10.2. Segment-level và group-level average

Nếu speaker A có 10.000 segment còn speaker B chỉ có 100 segment, metric gộp trên tất cả segment sẽ bị speaker A chi phối. Có thể báo:
- **Micro/segment-level:** tính trên toàn bộ segment.
- **Macro/group-level:** tính metric riêng cho từng speaker/session rồi lấy trung bình.
- **Per-group distribution:** median, percentile hoặc histogram điểm theo group.

Hai cách trả lời hai câu hỏi khác nhau. Nên báo rõ cách tính, đặc biệt khi số lượng segment/group chênh lệch lớn.

### 10.3. Confidence interval theo group

Các segment trong cùng speaker/session có tương quan. Nếu bootstrap từng segment độc lập, confidence interval thường quá hẹp. Khi mục tiêu là tổng quát hóa sang speaker mới, hãy bootstrap ở cấp speaker; khi mục tiêu là session mới, bootstrap theo session.

Một bootstrap khái niệm:
1. Lấy mẫu speaker có hoàn lại.
2. Lấy toàn bộ mẫu của các speaker được chọn.
3. Tính metric.
4. Lặp nhiều lần và lấy percentile của metric.

Nếu một group được lấy lặp, cần giữ bản sao group trong mẫu bootstrap để phản ánh lấy mẫu có hoàn lại. Với metric phức tạp như EER hoặc WER, cần triển khai đúng protocol ở cấp group thay vì trung bình các con số không tương đương.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Random split đạt điểm rất cao, speaker split giảm mạnh | Mô hình dựa vào speaker cues | Dùng speaker-independent protocol nếu deployment có speaker mới |
| Session split giảm mạnh | Mô hình học noise/channel/room của phiên thu | Tăng đa dạng điều kiện thu, augmentation phù hợp, đánh giá theo session |
| Test gần như hoàn hảo dù dữ liệu khó | Segment overlap hoặc duplicate | Kiểm tra source ID, timestamp, hash và fingerprint |
| Một lớp biến mất khỏi test | Lớp chỉ có ở ít group hoặc group split không cân bằng | Thu thêm group, xem lại class design, báo limitation |
| Metric thay đổi lớn theo seed split | Có ít speaker/session | Dùng group CV, nhiều split/seed và CI theo group |
| Speaker-independent score thấp với speaker ID head | Lớp speaker test chưa có trong train | Dùng open-set/verification protocol hoặc đổi mục tiêu |
| Validation tốt nhưng test site mới kém | Site/device confounding | Group theo site/device hoặc thu test deployment độc lập |
| Augmentation cải thiện bất thường | Bản augment cùng source xuất hiện ở nhiều split | Split theo source trước augmentation |
| Global CMVN làm test score tốt bất thường | Thống kê được fit trên cả test | Fit scaler/CMVN trên train rồi áp dụng cố định |
| Confidence interval quá hẹp | Bootstrap ở cấp segment trong khi segment tương quan | Bootstrap theo speaker/session |
| Kết quả khó tái lập | ID không ổn định hoặc manifest thay đổi | Lưu manifest, split seed, group key và version |

## 12. Thiết kế thí nghiệm so sánh random split và group split

Để minh họa tác động leakage, có thể chạy hai protocol trên cùng corpus:

| Protocol | Cách chia | Câu hỏi được trả lời |
| --- | --- | --- |
| A — Random segment split | Chia ngẫu nhiên các segment | Mô hình dự đoán đoạn mới từ nguồn có thể đã thấy tốt đến đâu? |
| B — Speaker-disjoint | Group theo speaker | Mô hình tổng quát hóa sang người nói chưa gặp tốt đến đâu? |
| C — Session-disjoint | Group theo session | Mô hình chịu được phiên thu mới của speaker đã biết tốt đến đâu? |

Giữ cố định:
- Danh sách nguồn audio và label.
- Feature extraction, kiến trúc và ngân sách training.
- Optimizer, scheduler, augmentation policy.
- Quy tắc chọn checkpoint.
- Metric và cách tính confidence interval.

Mỗi protocol có thể tạo một bài toán tổng quát hóa khác nhau. Không nên kết luận protocol nào “đúng hơn” nếu chưa xác định deployment target. Random split có thể hợp lệ khi deployment thực sự gồm các segment mới từ những nguồn đã biết; nó không hợp lệ để tuyên bố hiệu năng trên speaker/session mới.

Báo cả số speaker, session, recording và segment trong mỗi split. Nếu random split có overlap nguồn còn group split không có, hãy trình bày đây là khác biệt protocol, không chỉ là thay đổi seed.

## 13. Checklist trước khi công bố kết quả

### Thiết kế đánh giá
- [ ] Nêu rõ mô hình sẽ gặp speaker mới, session mới, recording mới hay site/device mới.
- [ ] Chọn group key tương ứng với deployment target.
- [ ] Nêu rõ speaker overlap có được phép hay không và vì sao.
- [ ] Với speaker recognition, phân biệt closed-set identification và open-set verification.

### Manifest và split
- [ ] Mỗi segment giữ source recording, utterance, speaker và session IDs.
- [ ] ID được namespace khi ghép nhiều corpus.
- [ ] Split nguồn trước segmentation/augmentation.
- [ ] Kiểm tra speaker/session/recording overlap bằng code.
- [ ] Kiểm tra duplicate và near-duplicate.
- [ ] Báo số group và phân bố label của mỗi split.

### Preprocessing và huấn luyện
- [ ] Fit global normalization/feature transforms chỉ trên train.
- [ ] Augmentation chỉ tạo từ train và giữ parent IDs.
- [ ] Validation dùng chọn model/hyperparameter; test được giữ độc lập.
- [ ] Ghi rõ pretrained checkpoint và nguy cơ contamination nếu có.

### Báo cáo
- [ ] Báo metric phù hợp với tác vụ và mất cân bằng lớp.
- [ ] Có kết quả theo speaker/session hoặc group khi phù hợp.
- [ ] Confidence interval bootstrap theo group mục tiêu.
- [ ] Lưu manifest, seed, split protocol và version dữ liệu.
- [ ] Không diễn giải random segment score thành speaker-independent performance.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phát hiện leakage

Một dataset có 20 speaker, mỗi speaker có 5 recording và mỗi recording được cắt thành 40 segment. Nhóm nghiên cứu random split tất cả segment theo tỷ lệ 80/10/10. Nêu hai con đường leakage có thể xảy ra và một cách sửa phù hợp nếu deployment cần speaker mới.

### Bài 2 — Chọn group key

Bạn xây dựng hệ thống nhận diện cảm xúc cho người dùng mới. Mỗi người có ba session ở các ngày khác nhau. Nên group theo speaker hay session? Giải thích vì sao lựa chọn còn lại chưa đủ cho mục tiêu này.

### Bài 3 — Session-independent

Một hệ thống ASR triển khai cho nhân viên đã đăng ký, nhưng người dùng có thể ghi âm ở thiết bị/phòng khác nhau mỗi ngày. Hãy đề xuất split phù hợp và nói rõ speaker overlap có được phép không.

### Bài 4 — Speaker identification

Bạn có 10 lớp speaker và muốn đánh giá closed-set speaker identification trên recording mới của chính 10 người này. Có nên tách speaker ID giữa train và test không? Cần giữ yếu tố nào disjoint để tránh mô hình chỉ ghi nhớ file thu?

### Bài 5 — Nhiều người nói trong một session

Một cuộc họp có 4 speaker và 1 recording dài. Nếu split theo speaker, các đoạn của cùng cuộc họp có thể đi vào nhiều tập. Hãy đề xuất cách xử lý nếu mục tiêu là tổng quát hóa sang cuộc họp/session mới.

### Bài 6 — Preprocessing leakage

Bạn tính mean và standard deviation của log-mel features trên toàn bộ dataset trước khi split, sau đó dùng chúng để normalize train/validation/test. Vì sao đây là leakage? Mô tả quy trình thay thế.

### Bài 7 — Đánh giá không cân bằng group

Speaker A có 5.000 segment, speaker B có 100 segment. Accuracy gộp là 92%, nhưng accuracy riêng của A là 97% và B là 67%. Hãy giải thích vì sao metric gộp che khuất vấn đề và nêu hai thống kê bổ sung.

### Bài 8 — Split đồng thời speaker và session

Một speaker xuất hiện trong nhiều session; mỗi session lại có nhiều speaker. Bạn muốn train và test không chia sẻ speaker lẫn session. Dùng connected components có thể giúp gì? Điều gì xảy ra nếu toàn bộ dữ liệu trở thành một component?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Segment từ cùng speaker/recording có thể nằm ở nhiều split; segment chồng lấn còn có thể gần như trùng waveform. Nếu deployment cần speaker mới, split theo speaker ID ở cấp nguồn trước khi cắt segment và xác minh speaker overlap bằng assertion.

**Bài 2:** Group theo speaker. Nếu chỉ group theo session, cùng một người có thể xuất hiện ở train và test, khiến mô hình tận dụng speaker identity trong khi mục tiêu là người dùng mới.

**Bài 3:** Group theo session hoặc recording, giữ session không giao nhau. Speaker overlap được phép nếu đúng deployment là người dùng đã đăng ký; cần ghi rõ điều kiện này và không gọi kết quả là speaker-independent.

**Bài 4:** Không tách speaker ID vì đây là closed-set classification với 10 lớp đã biết. Hãy giữ recording/session disjoint để test là bản thu khác của cùng người, không phải segment khác từ cùng file.

**Bài 5:** Giữ toàn bộ recording/session cuộc họp trong một split. Nếu cần speaker mới đồng thời session mới, phải thiết kế nhóm/collection thỏa cả hai điều kiện; không chia utterance của cùng meeting qua tập.

**Bài 6:** Thống kê toàn corpus chứa thông tin phân phối từ validation/test. Fit mean/std trên tập train, lưu tham số rồi dùng cố định để transform validation/test. Không dùng nhãn test hay cập nhật lại thống kê theo test.

**Bài 7:** Accuracy gộp bị speaker A có nhiều segment chi phối. Báo macro accuracy theo speaker, per-speaker recall/F1, số segment mỗi group và confidence interval bootstrap theo speaker.

**Bài 8:** Connected components gom các speaker/session có liên hệ qua recording vào cùng nhóm, bảo đảm không có speaker hoặc session giao nhau. Nếu thành một component duy nhất, không thể tạo train/test độc lập theo cả hai ràng buộc từ dữ liệu hiện tại; cần thu thêm dữ liệu hoặc nới mục tiêu đánh giá.

</details>

## 15. Tài liệu tham khảo

- [A Survey on Speech Emotion Recognition: Features, Classification Schemes, and Databases](https://arxiv.org/abs/1804.08526): tổng quan biểu diễn, phân loại và dữ liệu cho nhận diện cảm xúc giọng nói.
- [The INTERSPEECH 2010 Paralinguistic Challenge](https://www.isca-archive.org/interspeech_2010/schuller10_interspeech.html): ví dụ về đánh giá paralinguistic và thiết kế corpus.
- [SpeechBrain](https://speechbrain.github.io/): toolkit speech/audio với các pipeline và recipe đánh giá.
- [scikit-learn — GroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html): cross-validation bảo đảm group không xuất hiện ở nhiều fold.
- [scikit-learn — StratifiedGroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html): giữ group tách biệt và cố gắng cân bằng lớp.
- [scikit-learn — GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html): chia ngẫu nhiên theo nhóm.

Các thuật toán split chỉ thực thi ràng buộc đã khai báo. Chúng không tự biết một `speaker_id` bị trùng giữa hai corpus, hai recording là bản sao, hay mục tiêu triển khai cần speaker mới. Chất lượng đánh giá phụ thuộc vào manifest, định nghĩa group và kiểm tra overlap của người thiết kế thí nghiệm.

## Tổng kết

Chia dữ liệu âm thanh phải phản ánh nguồn tổng quát hóa cần đo. Random split ở cấp segment có thể để cùng speaker, session hoặc recording xuất hiện trong train và test, khiến mô hình học dấu vết của nguồn thu thay vì đặc trưng mục tiêu. Speaker-independent, session-independent, recording-disjoint và closed-set speaker identification là những protocol khác nhau, phục vụ các câu hỏi khác nhau.

Hãy xác định deployment target trước, tạo manifest ở cấp nguồn, split theo group trước khi cắt segment hoặc augmentation, fit preprocessing trên train và kiểm tra overlap sau split. Khi báo cáo, trình bày số speaker/session/recording, metric theo group và confidence interval phù hợp. Một split tốt là split trả lời đúng câu hỏi triển khai, không đơn thuần là split tạo ra tỷ lệ train/test đẹp.

