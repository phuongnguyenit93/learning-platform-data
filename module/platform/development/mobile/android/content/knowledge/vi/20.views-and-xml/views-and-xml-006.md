# Tạo custom view với quy trình đo, bố trí và vẽ

> **Học phần:** Views và XML  
> **Phạm vi:** Phát triển Android bằng Kotlin và Jetpack Compose. Bài này tập trung vào **View system truyền thống**: tự tạo `View`/`ViewGroup`, đo kích thước, bố trí thành phần, vẽ bằng Canvas, kết nối dữ liệu từ ViewModel/Room và tích hợp với màn hình Compose khi cần. Các ví dụ đặt trong bối cảnh ứng dụng theo dõi tiến độ học tập, có thể lưu dữ liệu bằng Room, đồng bộ ngoại tuyến bằng WorkManager và kiểm thử trên thiết bị.

## 1. Khi nào cần viết custom view?

Một màn hình khóa học cần vòng tròn hiển thị **tiến độ hoàn thành**: cung nền, cung màu biểu diễn 0–100% và con số phần trăm ở giữa. `TextView` không tự vẽ cung; một `ProgressBar` chuẩn có thể đáp ứng nhiều yêu cầu, nhưng đôi khi thiết kế thương hiệu hoặc cấu trúc tương tác cần tùy chỉnh.

**Ưu tiên thành phần có sẵn** trước khi tự vẽ. Chẳng hạn trong Jetpack Compose đã có `CircularProgressIndicator`; trong Views có `ProgressBar` và các thành phần Material phù hợp. Custom view đáng cân nhắc khi giao diện hoặc tương tác không thể thể hiện tốt bằng API chuẩn.

Có hai lớp cần phân biệt:

| Loại | Trách nhiệm chính | Ví dụ |
|---|---|---|
| `View` tự vẽ | **Đo kích thước của chính nó**, rồi vẽ bằng `Canvas`/`Paint`; không quản lý danh sách child View. | Vòng tiến độ, đồ thị nhỏ, đồng hồ vẽ tay. |
| `ViewGroup` tùy chỉnh | **Đo các View con** và **đặt vị trí** cho từng child; có thể tự vẽ nền/đường phân cách. | Container chuyên biệt, bố cục xếp các thẻ ghi chú theo quy tắc riêng. |

Hai loại đều tham gia quy trình của Android View hierarchy. Bài sẽ xây dựng `ProgressRingView : View` hoàn chỉnh, sau đó giải thích cách mở rộng sang `ViewGroup` với `onLayout`.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Mô tả thứ tự **measure → layout → draw** và trách nhiệm của parent/child.
2. Đọc `MeasureSpec.EXACTLY`, `AT_MOST`, `UNSPECIFIED`; xử lý `wrap_content`, `match_parent` và padding.
3. Ghi đè `onMeasure` đúng cách, gọi `setMeasuredDimension`.
4. Phân biệt `View.onDraw` với `ViewGroup.onLayout`, dùng `onSizeChanged` để tính lại hình học.
5. Vẽ hình tròn, cung tiến độ và chữ theo đơn vị pixel thực.
6. Chọn `invalidate()` hay `requestLayout()` khi state thay đổi.
7. Sử dụng view từ XML hoặc `AndroidView` trong Compose, đồng thời hỗ trợ accessibility và kiểm thử.

## 2. Vòng đời bố cục: measure → layout → draw

Khi cây View cần xác định vị trí và hiển thị, Android thực hiện các pha có thể hình dung như sau:

```mermaid
flowchart TD
    A["Parent có constraints"] --> B["measure(widthSpec, heightSpec)"]
    B --> C["View.onMeasure()"]
    C --> D["setMeasuredDimension(measuredW, measuredH)"]
    D --> E["Parent.layout(left, top, right, bottom)"]
    E --> F["View.onLayout() / onSizeChanged() khi phù hợp"]
    F --> G["draw(canvas)"]
    G --> H["onDraw(canvas): nội dung custom"]
    H --> I["Vẽ child / foreground theo quy trình của View framework"]
    J["requestLayout()"] --> B
    K["invalidate()"] --> G
```

Sơ đồ **khái niệm**, không phải cam kết mỗi frame luôn chạy đủ ba pha. Android có thể đo/bố trí nhiều lần vì thay đổi constraints và tối ưu; không phải mọi lần `invalidate()` đều dẫn đến đo lại.

### Measure: kích thước mong muốn được thương lượng

Parent truyền hai `MeasureSpec` cho child. Child phải chọn **measured width/height** trong phạm vi cho phép và gọi `setMeasuredDimension`. Kết quả đo không phải vị trí trên màn hình.

### Layout: kích thước và vị trí cuối cùng

Parent quyết định hình chữ nhật `left, top, right, bottom` cho child bằng `child.layout(...)`. Sau layout, view có `width = right - left` và `height = bottom - top`. Một `View` lá thường **không cần** tự viết `onLayout`; chính parent đặt vị trí cho nó. Ngược lại, `ViewGroup` tùy chỉnh phải bố trí từng child trong `onLayout`.

### Draw: vẽ bằng kích thước đã có

`onDraw(Canvas)` là nơi vẽ nội dung tự chế. Mọi tọa độ trong Canvas của View thường được hiểu **tương đối với góc trên-trái của View**, không phải tọa độ toàn màn hình. Dùng `width`, `height` và padding đã được xác định sau layout.

**Quy tắc quan trọng:** đừng gọi API thay đổi bố cục hay cập nhật state liên tục từ `onDraw`. Vẽ phải nhẹ, dựa trên dữ liệu hiện tại; không truy vấn mạng/Room trong mỗi lần vẽ.

## 3. MeasureSpec: parent đang yêu cầu điều gì?

`MeasureSpec` là một số `Int` mã hóa **mode** và **size**:

```kotlin
val mode = View.MeasureSpec.getMode(widthMeasureSpec)
val size = View.MeasureSpec.getSize(widthMeasureSpec)
```

| Mode | Ý nghĩa | Cách child thường phản hồi |
|---|---|---|
| `EXACTLY` | Parent yêu cầu kích thước cụ thể. | Chấp nhận kích thước theo spec, dù nhỏ hơn mong muốn. |
| `AT_MOST` | Child không được vượt quá giới hạn đã cho. | Chọn kích thước đủ nội dung nhưng không vượt giới hạn. |
| `UNSPECIFIED` | Không áp giới hạn chiều đó trong lượt đo. | Chọn kích thước mong muốn dựa trên nội dung. |

Ví dụ giả định:

- `EXACTLY 180 px`: measured width cần khớp 180 px theo yêu cầu parent.
- `AT_MOST 180 px`: content muốn 120 px thì có thể chọn 120 px; muốn 220 px thì phải xử lý giới hạn 180 px.
- `UNSPECIFIED`: content có thể đề xuất chiều rộng tự nhiên, nhưng vẫn phải tránh trả giá trị vô lý hoặc tràn `Int`.

### Quan hệ với wrap_content và match_parent

- `wrap_content` thể hiện mong muốn lấy kích thước vừa nội dung, nhưng parent vẫn có thể truyền `AT_MOST` hoặc constraint khác tùy container.
- `match_parent` hướng tới kích thước mà parent cung cấp theo quy tắc layout; thường có `EXACTLY` khi vùng parent đã được xác định, nhưng không nên suy luận mode chỉ từ chuỗi XML.
- `android:layout_width` và `android:layout_height` được **parent giải thích** để tạo MeasureSpec; View con không tự đọc chuỗi `wrap_content` rồi bỏ qua spec.

Để xử lý các mode đúng và báo cho parent khi kích thước bị giới hạn, có thể dùng `resolveSizeAndState(desired, measureSpec, childMeasuredState)`. Đối với một View lá không có child, truyền state `0`.

## 4. Đơn vị đo: dp/sp phải đổi ra pixel trước khi vẽ

XML thường dùng `dp` cho kích thước View, `sp` cho chữ. Nhưng `Canvas` vẽ theo **pixel trong hệ tọa độ của View**. Cần chuyển đổi đơn vị đúng:

```kotlin
import android.content.res.Resources
import android.util.TypedValue

fun dpToPx(dp: Float, resources: Resources): Float =
    dp * resources.displayMetrics.density

fun spToPx(sp: Float, resources: Resources): Float =
    TypedValue.applyDimension(
        TypedValue.COMPLEX_UNIT_SP,
        sp,
        resources.displayMetrics
    )
```

**Không giả định 1 dp = 1 px.** Trên thiết bị có mật độ cao, vòng 120 dp chiếm nhiều pixel hơn. Với chữ, hệ thống có thể áp dụng lựa chọn cỡ chữ của người dùng; các phiên bản Android mới còn có font scaling phi tuyến. Tránh tự chia/multipy hệ số font từ `sp` bằng công thức đoán.

Với custom view chứa chữ quan trọng:

- Dùng kích thước chữ chuyển từ `sp`.
- Đo lại kích thước với `Paint.measureText` và `Paint.fontMetrics`.
- Khi font/layout direction hoặc cấu hình thay đổi, cho hệ thống tạo lại view hoặc cập nhật phép đo phù hợp; không khóa chiều cao ở một giá trị không đủ chữ lớn.

## 5. Chuẩn bị custom View: constructor và trạng thái

Ví dụ một vòng tiến độ tên `ProgressRingView`. Nó là **View lá**: tự vẽ một cung và nhãn phần trăm, không giữ các child View riêng. Sẽ có thuộc tính `progressPercent` từ 0 tới 100.

Trong Android, XML inflation thường cần constructor nhận `Context` và `AttributeSet`. Mẫu Kotlin thông dụng:

```kotlin
class ProgressRingView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {
    // Paint, geometry, state và các override được đặt ở đây.
}
```

`@JvmOverloads` tạo các overload thuận tiện cho mã Java và inflation khi signature phù hợp. Không đưa `Activity` hay `ViewModel` vào trường được giữ lâu trong View vì dễ buộc UI vào vòng đời không phù hợp.

**Trạng thái nào thuộc View?**

- Thuộc tính thuần hiển thị như màu cung, độ dày nét, phần trăm đang vẽ có thể là thuộc tính được truyền vào View.
- Dữ liệu nghiệp vụ đã lưu (tiến độ học) thuộc repository/Room; ViewModel phát nó cho UI.
- Thao tác đồng bộ WorkManager không được khởi động từ `onDraw` hay `onMeasure`.

## 6. Ví dụ hoàn chỉnh: ProgressRingView đo và vẽ

Mã sau có thể đặt trong một tệp Kotlin thuộc package ứng dụng và được tích hợp bằng XML hoặc `AndroidView`. Các phần chính gồm: `Paint` được tạo **một lần**, `onMeasure` đề xuất kích thước tự nhiên, `onSizeChanged` tính cung theo kích thước thực và `onDraw` vẽ.

```kotlin
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.util.TypedValue
import android.view.View
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min

class ProgressRingView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private fun dp(value: Float): Float =
        value * resources.displayMetrics.density

    private fun sp(value: Float): Float =
        TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_SP,
            value,
            resources.displayMetrics
        )

    private val strokeWidthPx = dp(8f)
    private val minimumDiameterPx = dp(112f)

    private val trackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.LTGRAY
        style = Paint.Style.STROKE
        strokeWidth = strokeWidthPx
        strokeCap = Paint.Cap.ROUND
    }

    private val progressPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(0, 120, 160)
        style = Paint.Style.STROKE
        strokeWidth = strokeWidthPx
        strokeCap = Paint.Cap.ROUND
    }

    private val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.BLACK
        style = Paint.Style.FILL
        textAlign = Paint.Align.CENTER
        textSize = sp(18f)
        isFakeBoldText = true
    }

    private val arcBounds = RectF()

    var progressPercent: Int = 0
        set(value) {
            val normalized = value.coerceIn(0, 100)
            if (field == normalized) return
            field = normalized
            contentDescription = "Đã hoàn thành $normalized phần trăm"

            // Nội dung chữ đổi có thể cần kích thước mới.
            requestLayout()
            invalidate()
        }

    init {
        contentDescription = "Đã hoàn thành 0 phần trăm"
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_YES
    }

    override fun onMeasure(
        widthMeasureSpec: Int,
        heightMeasureSpec: Int
    ) {
        val label = "$progressPercent%"
        val textWidth = labelPaint.measureText(label)
        val metrics = labelPaint.fontMetrics
        val textHeight = metrics.descent - metrics.ascent

        // Kích thước nội dung đề xuất: vòng, chữ và khoảng thở.
        val desiredCircle = max(
            minimumDiameterPx,
            max(textWidth, textHeight) + dp(32f)
        )

        // Nét vẽ nằm quanh đường cung nên chừa thêm strokeWidth.
        val desiredContent = ceil(
            desiredCircle + strokeWidthPx
        ).toInt()

        val desiredWidth = max(
            suggestedMinimumWidth,
            desiredContent + paddingLeft + paddingRight
        )
        val desiredHeight = max(
            suggestedMinimumHeight,
            desiredContent + paddingTop + paddingBottom
        )

        setMeasuredDimension(
            resolveSizeAndState(desiredWidth, widthMeasureSpec, 0),
            resolveSizeAndState(desiredHeight, heightMeasureSpec, 0)
        )
    }

    override fun onSizeChanged(
        w: Int,
        h: Int,
        oldw: Int,
        oldh: Int
    ) {
        super.onSizeChanged(w, h, oldw, oldh)

        val contentWidth = (
            w - paddingLeft - paddingRight
        ).coerceAtLeast(0).toFloat()
        val contentHeight = (
            h - paddingTop - paddingBottom
        ).coerceAtLeast(0).toFloat()

        val centerX = paddingLeft + contentWidth / 2f
        val centerY = paddingTop + contentHeight / 2f

        // Trừ bề rộng nét để mép stroke không vượt khỏi content.
        val diameter = (
            min(contentWidth, contentHeight) - strokeWidthPx
        ).coerceAtLeast(0f)
        val radius = diameter / 2f

        arcBounds.set(
            centerX - radius,
            centerY - radius,
            centerX + radius,
            centerY + radius
        )
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (arcBounds.isEmpty) return

        // 360 độ: cung nền. -90 độ là vị trí 12 giờ.
        canvas.drawArc(
            arcBounds, 0f, 360f, false, trackPaint
        )

        val sweep = progressPercent * 3.6f
        if (sweep > 0f) {
            canvas.drawArc(
                arcBounds, -90f, sweep, false, progressPaint
            )
        }

        val metrics = labelPaint.fontMetrics
        val centerY = arcBounds.centerY()
        // Baseline để chữ nằm giữa theo ascent/descent.
        val baseline = centerY -
            (metrics.ascent + metrics.descent) / 2f

        canvas.drawText(
            "$progressPercent%",
            arcBounds.centerX(),
            baseline,
            labelPaint
        )
    }
}
```

### Diễn giải quy trình trong code

1. **Tạo Paint:** `trackPaint`, `progressPaint` và `labelPaint` được khởi tạo một lần; không phân bổ Paint mới cho mỗi frame.
2. **Đo kích thước tự nhiên:** `onMeasure` xét đường kính vòng, kích thước chữ, padding và suggested minimum.
3. **Tôn trọng parent:** `resolveSizeAndState` xử lý mode `EXACTLY`, `AT_MOST`, `UNSPECIFIED` thay vì ép luôn một số pixel.
4. **Tính hình học sau layout:** `onSizeChanged` nhận kích thước thực sau khi parent đặt View; vòng nằm giữa phần content đã trừ padding.
5. **Vẽ nhẹ:** `onDraw` không gọi DAO/HTTP và không tự sửa layout. Nó chỉ vẽ cung nền, cung tiến độ và phần trăm.
6. **Cập nhật state:** setter `progressPercent` chuẩn hóa dữ liệu, cập nhật mô tả cho công nghệ hỗ trợ, gọi `requestLayout()` vì chữ có thể thay đổi kích thước và `invalidate()` để vẽ lại.

### Giới hạn được cố ý thể hiện

Nếu parent ép View vào ô quá nhỏ, nó không thể bảo đảm mọi chữ vẫn nằm trọn trong vòng. Code tính cung theo kích thước thực và tránh đường kính âm, nhưng ở những ràng buộc cực nhỏ, chữ có thể bị tràn. **Không tự phá MeasureSpec để lấy chỗ**; giải pháp phải là chọn container/constraints có đủ không gian, cho UI chuyển bố cục hoặc cung cấp cách hiển thị số liệu thay thế.

Với font rất lớn, vòng tròn một kích cỡ có thể không phù hợp; nên test và cân nhắc một nhãn chữ nằm **ngoài** vòng hoặc màn hình có khả năng cuộn. `onMeasure` không phải phép màu giải quyết mọi yêu cầu accessibility.

## 7. Phân tích một phép đo cụ thể

Giả sử nội dung vòng muốn đường kính khoảng **128 px** sau khi tính kích cỡ chữ và stroke; padding hai bên là 12 px, vậy `desiredWidth = 152 px`, bỏ qua suggested minimum khác.

| Parent gửi | Kích thước View đề xuất | Kích thước đo cuối cùng |
|---|---:|---:|
| `EXACTLY 200 px` | 152 px | **200 px** |
| `AT_MOST 180 px` | 152 px | **152 px** |
| `AT_MOST 140 px` | 152 px | **140 px** (bị ràng buộc) |
| `UNSPECIFIED` | 152 px | **152 px** |

Số liệu chỉ để minh họa hợp đồng MeasureSpec; trên thiết bị khác, `dp`/`sp` được chuyển sang px theo mật độ/font settings nên con số thực tế khác.

### Sai lầm phổ biến với wrap_content

```kotlin
// Không nên: bất kể parent yêu cầu gì cũng trả một kích cỡ.
override fun onMeasure(wSpec: Int, hSpec: Int) {
    setMeasuredDimension(200, 200)
}
```

Nếu parent cho `EXACTLY 96 px`, code trên vẫn tự trả 200 px, vi phạm hợp đồng đo. Nếu UI dùng nhiều View, sự bất nhất có thể tạo tràn, clip hoặc layout khó đoán. Hãy dùng `resolveSizeAndState` hoặc xử lý ba mode rõ ràng.

**Cũng tránh** gọi `super.onMeasure(...)` rồi gán kích thước tùy ý mà không hiểu nó đo như thế nào. Với View tự vẽ có kích thước nội tại, hãy chủ động tính desired size có xét padding.

## 8. onLayout và onSizeChanged: khi nào thật sự cần override?

Với `ProgressRingView : View`, ta **không cần** tự ghi đè `onLayout` vì View lá không quản lý vị trí các child. Parent chịu trách nhiệm gọi `layout(left, top, right, bottom)`.

- `measuredWidth/measuredHeight`: kết quả pha đo.
- `width/height`: kích thước hiện tại sau layout.
- `left/top/right/bottom`: hình chữ nhật của View **trong tọa độ parent**.
- `paddingLeft/paddingTop/...`: khoảng trống bên trong View.
- `onSizeChanged(...)`: nơi tính lại hình học khi kích thước thực thay đổi.

Một View có thể được đo nhiều lần nhưng chưa được bố trí. Vì vậy, vẽ cung dựa trên `measuredWidth` ngay trong constructor là sai thời điểm. Tính dựa trên kích thước thực sau layout an toàn hơn.

`onSizeChanged` không phải callback cho **mọi lần trạng thái thay đổi**. Progress đổi từ 20% sang 30% mà View giữ cùng kích thước thì `onSizeChanged` không nhất thiết chạy; setter gọi `invalidate()` để `onDraw` đọc giá trị mới.

### ViewGroup thì khác

Nếu lớp kế thừa `ViewGroup` và có child Views, nó phải thực hiện:

1. `onMeasure`: đo từng child rồi xác định kích thước ViewGroup.
2. `onLayout`: gọi `child.layout(left, top, right, bottom)` để đặt từng child.

Việc chỉ vẽ đường viền trong `onDraw` **không** bố trí các nút/ô chữ bên trong ViewGroup.

## 9. Custom ViewGroup: bố trí các View con theo cột

Đây là một container đơn giản để nắm nguyên tắc, **không nhằm thay thế `LinearLayout`**. Nó xếp các child theo chiều dọc, có hỗ trợ margin, padding và bỏ qua child `GONE`.

```kotlin
import android.content.Context
import android.util.AttributeSet
import android.view.View
import android.view.ViewGroup
import kotlin.math.max

class SimpleVerticalGroup @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : ViewGroup(context, attrs) {

    override fun generateDefaultLayoutParams(): LayoutParams =
        MarginLayoutParams(
            LayoutParams.MATCH_PARENT,
            LayoutParams.WRAP_CONTENT
        )

    override fun generateLayoutParams(
        attrs: AttributeSet?
    ): LayoutParams = MarginLayoutParams(context, attrs)

    override fun generateLayoutParams(
        p: LayoutParams
    ): LayoutParams = MarginLayoutParams(p)

    override fun checkLayoutParams(p: LayoutParams?): Boolean =
        p is MarginLayoutParams

    override fun onMeasure(
        widthMeasureSpec: Int,
        heightMeasureSpec: Int
    ) {
        var maxChildWidth = 0
        var totalHeight = paddingTop + paddingBottom
        var childState = 0

        for (index in 0 until childCount) {
            val child = getChildAt(index)
            if (child.visibility == View.GONE) continue

            measureChildWithMargins(
                child,
                widthMeasureSpec,
                0,
                heightMeasureSpec,
                0
            )

            val lp = child.layoutParams as MarginLayoutParams
            maxChildWidth = max(
                maxChildWidth,
                child.measuredWidth + lp.leftMargin + lp.rightMargin
            )
            totalHeight += child.measuredHeight +
                lp.topMargin + lp.bottomMargin

            childState = combineMeasuredStates(
                childState, child.measuredState
            )
        }

        val desiredWidth = max(
            suggestedMinimumWidth,
            paddingLeft + paddingRight + maxChildWidth
        )
        val desiredHeight = max(
            suggestedMinimumHeight,
            totalHeight
        )

        setMeasuredDimension(
            resolveSizeAndState(
                desiredWidth, widthMeasureSpec, childState
            ),
            resolveSizeAndState(
                desiredHeight,
                heightMeasureSpec,
                childState shl MEASURED_HEIGHT_STATE_SHIFT
            )
        )
    }

    override fun onLayout(
        changed: Boolean,
        left: Int,
        top: Int,
        right: Int,
        bottom: Int
    ) {
        var y = paddingTop

        for (index in 0 until childCount) {
            val child = getChildAt(index)
            if (child.visibility == View.GONE) continue

            val lp = child.layoutParams as MarginLayoutParams
            y += lp.topMargin

            val childLeft = if (
                layoutDirection == LAYOUT_DIRECTION_RTL
            ) {
                width - paddingRight - lp.rightMargin -
                    child.measuredWidth
            } else {
                paddingLeft + lp.leftMargin
            }

            child.layout(
                childLeft,
                y,
                childLeft + child.measuredWidth,
                y + child.measuredHeight
            )
            y += child.measuredHeight + lp.bottomMargin
        }
    }
}
```

### Những điểm cần đọc từ ví dụ

- `measureChildWithMargins` xét kích thước/margin phù hợp với MeasureSpec của parent, còn ViewGroup cộng các kích thước đã đo.
- `onLayout` dùng **tọa độ tương đối với ViewGroup** và đặt từng child một lần theo vị trí đã tính.
- Child `GONE` không chiếm chỗ theo quy tắc container này.
- `getSuggestedMinimumWidth/Height` và child measured state được tính vào kích thước đo.

**Giới hạn của container minh họa:** nếu nhiều child cần tổng chiều cao lớn hơn `AT_MOST` mà parent cho phép, kết quả đo ViewGroup bị giới hạn nhưng các child vẫn có thể vượt vùng thấy được. Nó không tự cuộn hoặc tự chia lại chiều cao. Với sản phẩm thực tế, dùng `ScrollView`/`RecyclerView`, `LinearLayout`, `ConstraintLayout` hoặc Compose layout có sẵn khi phù hợp; nếu custom ViewGroup cần phân bổ không gian cho child, phải thiết kế thuật toán đo theo constraints cụ thể.

## 10. Dùng custom view trong XML

Giả sử lớp nằm ở package `com.example.learning.ui.ProgressRingView`. Có thể đặt vào layout của Activity hoặc Fragment:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <com.example.learning.ui.ProgressRingView
        android:id="@+id/progressRing"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center_horizontal"
        android:padding="8dp" />

    <TextView
        android:id="@+id/progressCaption"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Tiến độ học tập"
        android:gravity="center" />
</LinearLayout>
```

`wrap_content` cho phép `onMeasure` đề xuất kích thước nội tại. Nếu đặt `android:layout_width="96dp"`, parent thường ép chiều rộng và vòng phải được vẽ theo vùng thực tế — không được bỏ qua constraint đó.

**Cần kiểm tra package:** tên đầy đủ trong XML phải trùng tên lớp thật hoặc dùng cơ chế đặt tên tương ứng. XML inflation chỉ tạo instance; dữ liệu tiến độ từ ViewModel vẫn cần được truyền vào `progressPercent` qua code binding.

### Kết nối từ ViewModel trong Activity hoặc Fragment

Giả sử ViewModel cung cấp `StateFlow<Int>` tên `progress`. Trong Activity sau khi tạo view/binding:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.progress.collect { percent ->
            binding.progressRing.progressPercent = percent
        }
    }
}
```

Đoạn code giả định `binding` đã được tạo đúng với view `progressRing` và ViewModel có `progress: StateFlow<Int>`. `repeatOnLifecycle` thu thập theo vòng đời Activity; trong Fragment nên dùng `viewLifecycleOwner.lifecycleScope` và `viewLifecycleOwner.repeatOnLifecycle` cho **vòng đời View** của Fragment.

**Dòng dữ liệu đúng:** Repository/Room → ViewModel/StateFlow → giao diện → setter View. Không đặt lời gọi `repository.loadProgress()` trong `onDraw`.

## 11. Đọc thuộc tính custom từ XML

Khi một View được dùng ở nhiều màn hình, có thể cung cấp thuộc tính XML như màu nét và bề rộng vòng. Ví dụ nội dung resource `res/values/attrs.xml` (đây là **minh họa**, bài không tự tạo tệp dự án):

```xml
<resources>
    <declare-styleable name="ProgressRingView">
        <attr name="ringTrackColor" format="color" />
        <attr name="ringProgressColor" format="color" />
        <attr name="ringStrokeWidth" format="dimension" />
    </declare-styleable>
</resources>
```

Sau đó layout có thể dùng `app` namespace:

```xml
<com.example.learning.ui.ProgressRingView
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    app:ringTrackColor="#DDDDDD"
    app:ringProgressColor="#007B8A"
    app:ringStrokeWidth="10dp" />
```

Để đọc thuộc tính trong constructor/khối `init` của `ProgressRingView`:

```kotlin
val attributes = context.obtainStyledAttributes(
    attrs,
    R.styleable.ProgressRingView,
    defStyleAttr,
    0
)
try {
    trackPaint.color = attributes.getColor(
        R.styleable.ProgressRingView_ringTrackColor,
        Color.LTGRAY
    )
    progressPaint.color = attributes.getColor(
        R.styleable.ProgressRingView_ringProgressColor,
        Color.rgb(0, 120, 160)
    )
    val stroke = attributes.getDimension(
        R.styleable.ProgressRingView_ringStrokeWidth,
        dp(8f)
    )
    // Muốn stroke thay đổi kích thước đo/vẽ,
    // hãy dùng một thuộc tính strokeWidthPx có thể cập nhật
    // cho cả Paint, onMeasure và onSizeChanged.
} finally {
    attributes.recycle()
}
```

Đây là **đoạn mở rộng thiết kế**, không phải đoạn dán nguyên vào class trước đó: trong class mẫu `strokeWidthPx` là `val` cố định, nên muốn áp dụng thuộc tính `ringStrokeWidth` cần đổi thành giá trị có thể cấu hình và đồng bộ nó với cả hai Paint cùng phép đo hình học. Không chỉ đổi `Paint.strokeWidth` rồi quên dành chỗ cho nét vẽ.

**Luôn `recycle()` `TypedArray`** sau khi đọc. Khi thay đổi thuộc tính động ảnh hưởng kích thước (độ dày, text size), cần gọi `requestLayout()` rồi `invalidate()`; đổi màu thường chỉ cần `invalidate()`.

## 12. requestLayout() khác invalidate() thế nào?

Đây là hai API quan trọng nhất trong lúc cập nhật custom view:

| Thay đổi | Thường cần gọi | Lý do |
|---|---|---|
| Đổi màu cung, không đổi kích thước | `invalidate()` | Nội dung cần vẽ lại. |
| Tiến độ 20% → 30%, kích thước luôn cố định | `invalidate()` | Chỉ góc cung/nhãn đổi. |
| Tiến độ làm nhãn dài hơn và View dùng wrap_content theo text | `requestLayout()` + `invalidate()` | Có thể cần đo lại chiều rộng/chiều cao rồi vẽ. |
| Đổi text size hoặc stroke width | `requestLayout()` + `invalidate()` | Intrinsic size và hình học có thể thay đổi. |
| Thêm hoặc xóa child của ViewGroup | Thường `requestLayout()` / cơ chế layout phù hợp | Cần đo và đặt lại child. |
| Đổi dữ liệu Room nhưng chỉ ảnh hưởng màu biểu tượng | Setter cập nhật paint + `invalidate()` | Không cần bắt đầu lại phép đo nếu kích thước không đổi. |

`invalidate()` báo View cần được vẽ lại ở lượt hiển thị phù hợp. Nó **không** phải lời gọi “chạy `onDraw` ngay lập tức”. `requestLayout()` yêu cầu layout pass phù hợp; nó có thể làm cả parent/child đo lại. Android có thể gộp các yêu cầu trong một frame.

**Anti-pattern:**

```kotlin
override fun onDraw(canvas: Canvas) {
    super.onDraw(canvas)
    // Sai: liên tục tự yêu cầu layout/vẽ ngay trong pha vẽ.
    requestLayout()
    invalidate()
}
```

Làm vậy dễ tạo vòng lặp làm lại layout/draw, gây jank và hao pin. Hãy phát yêu cầu khi **input đổi**, không phải mỗi lần Android gọi `onDraw`.

## 13. Canvas, Paint và tọa độ: tránh lỗi hình bị lệch

Một vài quy ước cần nắm:

- `Canvas.drawArc(rect, startAngle, sweepAngle, useCenter, paint)` dùng độ, góc khởi đầu thường tính từ hướng 3 giờ; `-90f` bắt đầu tại hướng 12 giờ.
- `Paint.Style.STROKE` vẽ đường viền; nét có bề rộng, nên cần chừa khoảng `strokeWidth/2` ở rìa.
- `Paint.ANTI_ALIAS_FLAG` giúp các cạnh cong/chữ mịn hơn.
- `canvas.drawText(text, x, y, paint)` dùng tọa độ **baseline** chứ không dùng tâm hình chữ nhật văn bản.
- `Paint.FontMetrics.ascent` thường âm, `descent` thường dương; baseline giữa theo `centerY - (ascent + descent)/2`.

Nếu vẽ nhiều đối tượng với transform:

```kotlin
val saveCount = canvas.save()
canvas.translate(16f, 0f)
// Vẽ trong tọa độ đã dịch.
canvas.restoreToCount(saveCount)
```

**Luôn cân bằng `save`/`restore`** khi tự thay đổi transform hoặc clip. Nếu quên khôi phục, các phép vẽ sau đó có thể bị lệch. Khi đơn vị vẫn là dp, phải đổi `16.dp` sang pixel phù hợp trước khi gọi Canvas truyền thống.

### Vì sao dùng onSizeChanged để cache RectF?

Tính hình học cung mỗi lần vẽ có thể rẻ, nhưng tạo mới `RectF`, `Paint`, `Path` hoặc chuỗi dài mỗi frame trong một animation có thể gây cấp phát liên tục. Ví dụ giữ `arcBounds` làm field và cập nhật khi kích thước đổi. Phần trăm thay đổi chỉ làm thay góc vẽ, không cần tạo object hình học mới.

Khi kích thước phụ thuộc vào text, `requestLayout` cho phép parent đo lại rồi `onSizeChanged` sẽ chạy **nếu** kích thước thực sự đổi. Nếu parent vẫn ép kích thước cũ, hình học không thay đổi, và nội dung phải thích ứng trong vùng đã cho.

## 14. Hiệu năng: giữ onMeasure/onDraw nhẹ

Mỗi frame trên thiết bị màn hình tần số cao có ngân sách xử lý hạn chế. Một View tự vẽ dùng nhiều lần trong danh sách dài dễ tạo jank nếu phần vẽ tốn CPU hoặc cấp phát nhiều object.

**Thực hành phù hợp:**

- Khởi tạo `Paint`, `RectF` và dữ liệu cấu hình ngoài `onDraw`.
- Cache phép tính hình học phụ thuộc `width/height` trong `onSizeChanged` nếu nó tốn kém.
- Không decode bitmap, đọc file, truy vấn Room, gọi API mạng hoặc làm công việc CPU nặng trong `onMeasure`/`onLayout`/`onDraw`.
- Chỉ gọi `requestLayout` khi kích thước có thể đổi; thuộc tính vẽ thuần túy thường chỉ cần `invalidate`.
- Không dùng `onDraw` để liên tục ghi `MutableStateFlow`; sẽ tạo vòng phản hồi state ↔ redraw.
- Khi animation, dùng công cụ animation có vòng đời rõ; hủy animation/listener khi không còn cần thiết, không tạo thread thủ công cho mỗi lần vẽ.
- Dùng Android Studio **Layout Inspector**, **Profiler**, frame timing/JankStats nếu dự án có, rồi tối ưu theo số đo thay vì đoán.

Với một vòng tiến độ từ Room, dữ liệu có thể chỉ đổi khi hoàn thành bài học; không cần liên tục redraw khi progress không đổi. Setter ở ví dụ đã trả sớm nếu nhận lại cùng một giá trị.

## 15. Tích hợp custom View vào màn hình Jetpack Compose

Một ứng dụng đang chuyển từ Views/XML sang Compose có thể giữ custom view cũ qua `AndroidView`:

```kotlin
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun ProgressRingFromView(
    progress: Int,
    modifier: Modifier = Modifier
) {
    AndroidView(
        modifier = modifier.size(160.dp),
        factory = { context ->
            ProgressRingView(context)
        },
        update = { view ->
            view.progressPercent = progress
        }
    )
}
```

- `factory` tạo View (thường một lần cho instance AndroidView được duy trì trong composition).
- `update` chạy khi trạng thái Compose cần đồng bộ sang View, ví dụ `progress` thay đổi.
- Bản vẽ được cập nhật qua setter `progressPercent`; không tạo `ProgressRingView` mới trong thân composable mỗi lần recompose.
- `Modifier.size(160.dp)` đưa ra constraints rõ cho View, nhưng phải kiểm tra chữ lớn và cửa sổ hẹp. Nếu không cần custom View truyền thống nữa, thành phần Compose thuần có thể thuận tiện hơn.

### Kết nối dữ liệu bằng ViewModel

Giả sử `progress` là trạng thái của màn hình đọc từ ViewModel, còn Room là nguồn dữ liệu:

```kotlin
@Composable
fun LessonProgressScreen(viewModel: LessonProgressViewModel) {
    val progress by viewModel.progress.collectAsStateWithLifecycle()
    ProgressRingFromView(progress = progress)
}
```

Đoạn này giả định có import `getValue` và `collectAsStateWithLifecycle` cùng class ViewModel thích hợp. Khi repository cập nhật Room sau đồng bộ từ WorkManager, StateFlow phát phần trăm mới, Compose gọi `AndroidView.update` và View vẽ lại. Custom View **không biết** WorkManager hay SQL; đó là ranh giới kiến trúc mong muốn.

**Không dùng đồng thời hai nguồn sự thật:** nếu View tự tăng `progressPercent` khi người dùng chạm, còn ViewModel vẫn giữ số cũ, lần `update` kế tiếp có thể ghi đè lại. Hãy chuyển tương tác thành callback/action cho ViewModel, rồi nhận state đã cập nhật.

## 16. Accessibility và tương tác chạm

Một vòng chỉ có nét vẽ không tự trở thành nội dung mà TalkBack hiểu được. Chỉ vẽ `"75%"` lên Canvas không làm nó trở thành `TextView` có semantics hoàn chỉnh.

Ví dụ đã cập nhật:

```kotlin
contentDescription = "Đã hoàn thành $normalized phần trăm"
importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_YES
```

Đây là mức cơ bản để công nghệ hỗ trợ đọc được phần trăm. Với thành phần tiến độ có semantic phong phú, cân nhắc cung cấp thông tin **range/role** qua accessibility API thích hợp, hoặc dùng widget tiến độ chuẩn có semantics sẵn. Không phát announcement liên tục ở mỗi frame animation vì có thể gây ồn cho người dùng trình đọc màn hình.

### Chỉ xử lý touch nếu view thật sự tương tác

Nếu vòng tiến độ chỉ hiển thị số liệu, không cần tự override `onTouchEvent`. Nếu vòng là một nút (ví dụ chạm để mở chi tiết tiến độ), ưu tiên API click chuẩn:

```kotlin
progressRing.isClickable = true
progressRing.setOnClickListener {
    onOpenProgressDetails()
}
```

Nếu phải tự nhận gesture phức tạp trong `onTouchEvent`, cần gọi `performClick()` khi nhận thao tác click hợp lệ và override đúng để tích hợp với accessibility, bàn phím và các dịch vụ hỗ trợ. Tránh chỉ xử lý `ACTION_UP` rồi bỏ qua click semantics.

Ngoài ra, cần:

- Vùng chạm đủ rộng (mốc thiết kế phổ biến khoảng **48 dp** cho mục tiêu chạm).
- Nội dung có độ tương phản phù hợp với nền, không chỉ khác nhau bằng màu.
- Vòng tiến độ vẫn có nhãn bằng chữ hoặc `contentDescription` rõ nghĩa khi người dùng tăng cỡ chữ.
- Nếu có animation, xét thiết lập giảm chuyển động và không dùng animation như cách duy nhất truyền tải kết quả.

## 17. Lưu và khôi phục trạng thái đúng tầng

Giả sử người dùng hoàn tất thêm một bài học, từ 60% lên 70%. Trạng thái thực nên được lưu ở repository/Room; `ProgressRingView` chỉ hiển thị phần trăm.

```mermaid
flowchart TD
    A["Hoàn thành bài học"] --> B["ViewModel/use case"]
    B --> C["Repository ghi Room"]
    C --> D["Room Flow phát tiến độ mới"]
    D --> E["ViewModel StateFlow"]
    E --> F["XML binding hoặc Compose AndroidView"]
    F --> G["ProgressRingView.progressPercent"]
    G --> H["requestLayout / invalidate → onDraw"]
    C --> I["WorkManager đồng bộ khi đủ điều kiện"]
    I --> C
```

Khi xoay màn hình hoặc hệ thống hủy tiến trình:

1. Activity và View cũ có thể bị phá hủy.
2. Activity/View mới được inflate hoặc tạo qua Compose.
3. ViewModel mới (nếu process death) xây lại UI state từ repository/Room.
4. Khi dữ liệu được phát, setter `progressPercent` nhận giá trị mới, View vẽ lại.

Không dựa vào một field `progressPercent` trong View để giữ dữ liệu đã lưu qua process death. Nếu custom view có **trạng thái tương tác cục bộ** thật sự cần tự khôi phục (ví dụ vị trí tay kéo chưa gửi lên ViewModel), có thể triển khai `onSaveInstanceState`/`onRestoreInstanceState` với `BaseSavedState` và ID ổn định, nhưng phải tránh khôi phục trùng/ghi đè state từ repository.

**Room và WorkManager** có trách nhiệm riêng: Room giữ nguồn dữ liệu bền vững, WorkManager lập lịch xử lý nền/offline. Chúng không tham gia trực tiếp vào `Canvas.drawArc`.

## 18. Kiểm thử phép đo, vị trí và hình vẽ

Custom View nên được kiểm thử trên cả **hợp đồng kích thước** lẫn **kết quả hiển thị**.

### 18.1. Kiểm thử onMeasure

Ví dụ ý tưởng test Android instrumented (hoặc Robolectric nếu project đã cấu hình):

```kotlin
import android.content.Context
import android.view.View
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProgressRingMeasurementTest {
    @Test
    fun respectsExactWidthAndAtMostHeight() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val view = ProgressRingView(context)

        val widthSpec = View.MeasureSpec.makeMeasureSpec(
            220, View.MeasureSpec.EXACTLY
        )
        val heightSpec = View.MeasureSpec.makeMeasureSpec(
            600, View.MeasureSpec.AT_MOST
        )

        view.measure(widthSpec, heightSpec)

        assertEquals(220, view.measuredWidth)
        assertTrue(view.measuredHeight in 0..600)

        view.layout(
            0, 0, view.measuredWidth, view.measuredHeight
        )
        assertEquals(220, view.width)
    }
}
```

Test trên kiểm tra hợp đồng cơ bản: khi parent ép chiều rộng 220 px, custom view phải nhận đúng kích thước; chiều cao không vượt giới hạn 600 px. Nó **không** chứng minh chữ không bị clip hoặc cung trông đúng: còn cần kiểm tra hình/khả năng tiếp cận.

### 18.2. Các kịch bản cần thử trên emulator và thiết bị

| Kịch bản | Thao tác | Kết quả mong đợi |
|---|---|---|
| `wrap_content` | Thêm ProgressRingView trong LinearLayout với padding. | View có kích thước tự nhiên, không bằng 0. |
| `EXACTLY` nhỏ | Ép vào vùng nhỏ hơn desired size. | Không crash; có chính sách responsive/nhãn thay thế, không bỏ qua constraints. |
| `AT_MOST` vừa phải | Parent cho giới hạn lớn hơn desired size. | Kích thước đủ nội dung nhưng không tự kéo đầy vùng. |
| Tiến độ 0, 1, 50, 99, 100 | Cập nhật setter. | Cung tương ứng, giá trị bị giới hạn trong 0–100. |
| Đổi màu/độ dày nét | Dùng thuộc tính XML hoặc setter phù hợp. | Vẽ lại chính xác; đo lại nếu ảnh hưởng stroke. |
| Cỡ chữ lớn | Bật font size lớn trong Settings. | Nhãn vẫn đọc được hoặc có phương án hiển thị đầy đủ. |
| Đổi hướng/đa cửa sổ | Xoay máy, thu nhỏ cửa sổ. | Vòng nằm đúng vùng content, không dùng tọa độ screen cũ. |
| Accessibility | Bật TalkBack, focus vào vòng. | Đọc được phần trăm và ngữ nghĩa, không chỉ màu sắc. |
| Hiệu năng | Cập nhật nhiều vòng trong danh sách. | Không tạo nhiều object trong onDraw hay gây jank đáng kể. |
| Offline/restore | Hoàn thành bài khi offline, recreate màn hình. | Room còn dữ liệu, View hiển thị đúng tiến độ mới. |

### 18.3. Chọn công cụ

- **Layout Inspector:** kiểm tra measured size, padding, vị trí và hệ phân cấp View.
- **Android Studio Profiler / System Trace:** tìm onDraw/onMeasure tốn thời gian, GC nhiều hoặc frame bị giật.
- **Screenshot test:** phát hiện vòng bị lệch/cắt, nhưng chú ý khác biệt density, font và phiên bản Android.
- **Accessibility test thủ công và công cụ quét:** kiểm tra nhãn, focus, kích thước vùng chạm.
- **Unit test repository/ViewModel:** đảm bảo dữ liệu tiến độ đúng trước khi truyền xuống View; không buộc kiểm thử logic Room vào `Canvas`.

Đặc biệt, ảnh chụp ở đúng một kích thước không chứng minh `wrap_content` hoặc `AT_MOST` được xử lý đúng. Hãy thử nhiều MeasureSpec và nhiều cấu hình thiết bị.

## 19. Lỗi thường gặp khi tự viết View

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `wrap_content` cho kích thước lạ/0 | Không tính desired size hoặc không xét padding. | Override `onMeasure`, dùng `resolveSizeAndState`, tính intrinsic size. |
| Parent ép 100 px nhưng View vẫn đo 300 px | Bỏ qua MeasureSpec và set cứng. | Xử lý `EXACTLY`/`AT_MOST`/`UNSPECIFIED`. |
| Vòng bị lệch sau xoay/resize | Cache tọa độ từ constructor hoặc kích thước cũ. | Tính lại hình học trong `onSizeChanged`. |
| Chữ ở giữa vòng nhưng nhìn lệch dọc | Dùng y là tâm chữ thay vì baseline. | Tính baseline với `Paint.FontMetrics`. |
| Cung bị cắt ở mép | Không dành chỗ cho `strokeWidth/2`. | Co RectF vào trong vùng vẽ, xét padding. |
| Progress đổi mà UI không cập nhật | Đổi field nhưng không `invalidate()`. | Setter cập nhật state rồi yêu cầu vẽ. |
| Đổi text size nhưng view vẫn giữ chiều cao cũ | Chỉ gọi `invalidate()`, không đo lại. | `requestLayout()` rồi `invalidate()`. |
| CPU cao khi có nhiều item | Khởi tạo Paint/Path/bitmap trong `onDraw`, redraw vô hạn. | Cache object; chỉ redraw khi cần; đo Profiler. |
| ViewGroup hiện child đè lên nhau | Không đo hoặc không gọi `child.layout(...)` cho từng con. | Implement đúng `onMeasure` và `onLayout`. |
| Nét vẽ thấy được nhưng TalkBack không đọc | Chữ vẽ bằng Canvas không cung cấp semantics đầy đủ. | Cập nhật `contentDescription` và accessibility metadata. |
| Quay lại app thì mất tiến độ | Chỉ giữ giá trị trong instance View cũ. | Repository/Room giữ dữ liệu, UI lấy lại qua ViewModel. |
| Từ Compose liên tục tạo View mới | Gọi constructor ngoài `AndroidView.factory` hoặc dùng key sai. | Dùng `factory`/`update` với state ổn định. |
| Gọi mạng trong `onDraw` | Vẽ gắn side effect I/O vào UI frame. | Repository/WorkManager xử lý dữ liệu, View chỉ render. |

## 20. Bài tập thực hành

### Bài 1 — Đọc MeasureSpec

Một custom view muốn chiều rộng tự nhiên 150 px. Parent lần lượt gửi:

1. `EXACTLY 120 px`.
2. `AT_MOST 200 px`.
3. `AT_MOST 100 px`.
4. `UNSPECIFIED`.

Hãy dự đoán `measuredWidth` đúng khi View tôn trọng parent. Với trường hợp bị giới hạn, nội dung cần ứng xử như thế nào?

### Bài 2 — Phát hiện sai trong onMeasure

Đoạn code sau có gì nguy hiểm?

```kotlin
override fun onMeasure(wSpec: Int, hSpec: Int) {
    setMeasuredDimension(240, 240)
}
```

Hãy viết lại bằng `resolveSizeAndState`, giả sử `240` là kích thước mong muốn đã tính cả padding; chỉ cần nêu cách xử lý khi parent ép kích thước nhỏ.

### Bài 3 — invalidate hay requestLayout?

Một ProgressRingView có những thay đổi: (a) màu cung xanh → đỏ, (b) 40% → 50% với nhãn cố định kích thước, (c) chữ tăng từ 14sp lên 22sp, (d) độ dày cung 8dp → 16dp. Với mỗi trường hợp, nên gọi phương thức nào và vì sao?

### Bài 4 — ViewGroup đặt sai child

Một custom `ViewGroup` đo hai `TextView` nhưng chỉ gọi `layout(...)` cho container mà không gọi `child.layout(...)` trong `onLayout`. Hậu quả là gì? Hãy mô tả cách đặt child thứ hai ngay dưới child thứ nhất, có tính padding và margin.

### Bài 5 — Kết nối dữ liệu từ Room tới Canvas

Ứng dụng học tập lưu tiến độ bài học trong Room. `ViewModel` phát `StateFlow<Int>` 0–100. Hãy viết luồng dữ liệu khi người dùng hoàn thành một bài mới lúc offline, và giải thích vì sao `ProgressRingView` không cần biết WorkManager.

### Bài 6 — Chuyển từ XML sang Compose

Một ứng dụng đã có ProgressRingView được dùng trong XML, nay xây màn hình Compose. Hãy dùng `AndroidView` để giữ custom View; nêu vai trò `factory`, `update` và phương pháp kiểm tra accessibility khi chỉ có chữ vẽ bằng Canvas.

### Gợi ý tự đối chiếu

**Bài 1.** Lần lượt **120**, **150**, **100**, **150** px. Với parent giới hạn 100 px, View không được tự “phóng” sang 150 px; cần vẽ thích ứng trong vùng có thật hoặc thay đổi layout/nhãn nếu không đủ chỗ.

**Bài 2.** Số 240 cứng vi phạm khi parent gửi `EXACTLY` khác 240 hoặc `AT_MOST` nhỏ hơn. Có thể sửa theo hướng `setMeasuredDimension(resolveSizeAndState(240, wSpec, 0), resolveSizeAndState(240, hSpec, 0))`. Trong bài thật, phải cộng padding và suggested minimum vào desired size từ đầu.

**Bài 3.** (a) chỉ `invalidate()`; (b) thường chỉ `invalidate()` nếu kích thước text không ảnh hưởng desired size; (c) và (d) gọi `requestLayout()` cùng `invalidate()` vì kích thước nội tại/vùng chừa stroke thay đổi.

**Bài 4.** Child có thể không được bố trí đúng nên không hiển thị hoặc nằm sai vị trí. Đo child trước; trong `onLayout` đặt child đầu ở `paddingTop + topMargin`, tăng y thêm measuredHeight và bottomMargin, rồi đặt child thứ hai theo y mới.

**Bài 5.** Action hoàn thành → repository ghi Room/cờ chờ sync → Flow Room → ViewModel StateFlow → binding XML hoặc Compose `AndroidView.update` → setter progress → `invalidate`/`onDraw`. WorkManager đồng bộ sau đó và cập nhật Room; View chỉ vẽ phần trăm đang được cấp.

**Bài 6.** `AndroidView(factory={ ProgressRingView(it) }, update={ it.progressPercent = progress })`. `factory` tạo instance view, `update` đồng bộ state mới; TalkBack cần thông tin accessible như `contentDescription`/range thích hợp vì nội dung Canvas không tự cung cấp semantics như `TextView`.

## 21. Checklist trước khi hoàn thành

- [ ] Đã xác định cần `View` tự vẽ hay `ViewGroup` quản lý child; không tự tạo lại widget chuẩn khi không cần.
- [ ] `onMeasure` đọc `MeasureSpec` và tôn trọng ràng buộc parent.
- [ ] Desired width/height có xét padding, kích thước chữ và nét vẽ.
- [ ] Gọi `setMeasuredDimension` trong `onMeasure`.
- [ ] ViewGroup gọi `measureChild...` và `child.layout(...)` cho từng child hiển thị.
- [ ] Canvas dùng tọa độ local và giá trị pixel đã chuyển từ dp/sp.
- [ ] Hình học phụ thuộc kích thước được cập nhật khi layout size đổi.
- [ ] `onDraw` không thực hiện I/O, không phân bổ tài nguyên nặng hoặc requestLayout liên tục.
- [ ] Setter gọi đúng `invalidate` hay `requestLayout` dựa trên loại thay đổi.
- [ ] XML custom attrs được recycle; thay đổi stroke/text size ảnh hưởng cả phép đo và vẽ.
- [ ] Nội dung Canvas có nhãn accessible; vùng tương tác có semantics click đúng nếu cần.
- [ ] View không giữ nguồn sự thật dữ liệu học tập; Room/ViewModel cấp giá trị cho nó.
- [ ] Đã thử `wrap_content`, `EXACTLY`, `AT_MOST`, font lớn, resize và RTL nếu liên quan.
- [ ] Đã thử từ XML lẫn `AndroidView` trong Compose khi dự án dùng cả hai.
- [ ] Đã xem lại hiệu năng với Profiler/trace trước khi phát hành lên Google Play.

## 22. Tổng kết

**Custom View** là một thành phần tham gia đúng ba pha: **đo kích thước theo giới hạn parent, được bố trí trong cây View, và vẽ nội dung trong vùng đã nhận**. Với View lá, hãy tập trung vào `onMeasure`, `onSizeChanged` và `onDraw`. Với ViewGroup, phải đo **và bố trí từng child** bằng `onMeasure`/`onLayout`. Hiểu rõ `MeasureSpec`, padding, Canvas, Paint và sự khác biệt giữa `requestLayout()` với `invalidate()` sẽ giúp tránh các lỗi tràn nội dung, không vẽ lại hoặc layout giật liên tục.

Trong ứng dụng Android dùng Kotlin/Jetpack Compose, custom View có thể tiếp tục được sử dụng qua XML hoặc `AndroidView`; **ViewModel/StateFlow** điều phối trạng thái, **Room** giữ dữ liệu đã lưu, còn **WorkManager** xử lý đồng bộ ngoại tuyến. Phân tách quy trình vẽ khỏi dữ liệu và công việc nền giúp thành phần tự vẽ dễ kiểm thử, có khả năng tiếp cận và vận hành ổn định trên nhiều kích thước màn hình.

